from __future__ import annotations

import base64
import json
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, status
import jwt
from jwt import InvalidTokenError as JWTError
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import options_to_json
from webauthn.helpers.structs import (
    AuthenticatorAttachment,
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from app.database import get_db
from app.models import User, WebAuthnChallenge, WebAuthnCredential
from app.services.rate_limit import ensure_login_allowed, record_login_attempt
from app.services.staff_rate_limit import (
    clear_staff_login_failures,
    ensure_staff_login_allowed,
    record_staff_login_failure,
)
from app.services.token_revocation import is_token_revoked, revoke_token
from app.utils.auth_system import (
    ALGORITHM,
    SECRET_KEY,
    WEBAUTHN_CHALLENGE_AUDIENCE,
    create_user_token,
    get_current_user,
    update_last_login,
)


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webauthn", tags=["WebAuthn"])
CHALLENGE_TTL = timedelta(minutes=5)


class RegistrationComplete(BaseModel):
    challenge: str = Field(..., min_length=16, max_length=255)
    credential: dict[str, Any]
    device_label: str | None = Field(default=None, max_length=255)


class LoginBegin(BaseModel):
    temporary_token: str = Field(..., min_length=32, max_length=4096)


class LoginComplete(BaseModel):
    temporary_token: str = Field(..., min_length=32, max_length=4096)
    challenge: str = Field(..., min_length=16, max_length=255)
    credential: dict[str, Any]


class PasswordlessLoginBegin(BaseModel):
    username: str = Field(..., min_length=1, max_length=50)


class PasswordlessLoginComplete(BaseModel):
    username: str = Field(..., min_length=1, max_length=50)
    challenge: str = Field(..., min_length=16, max_length=255)
    credential: dict[str, Any]


def _b64url_encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _b64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def _origin_and_rp_id(request: Request) -> tuple[str, str]:
    configured_origin = os.getenv("WEBAUTHN_ORIGIN")
    origin = (
        configured_origin
        or request.headers.get("origin")
        or str(request.base_url).rstrip("/")
    ).rstrip("/")
    parsed_origin = urlsplit(origin)
    if (
        parsed_origin.scheme not in {"http", "https"}
        or not parsed_origin.hostname
        or parsed_origin.username
        or parsed_origin.password
        or parsed_origin.path
        or parsed_origin.query
        or parsed_origin.fragment
    ):
        raise HTTPException(status_code=400, detail="Invalid WebAuthn origin configuration")

    rp_id = (os.getenv("WEBAUTHN_RP_ID") or parsed_origin.hostname).strip().lower()
    hostname = parsed_origin.hostname.lower()
    if hostname != rp_id and not hostname.endswith(f".{rp_id}"):
        raise HTTPException(status_code=400, detail="WebAuthn origin is outside the configured relying party")
    if parsed_origin.scheme != "https" and hostname not in {"localhost", "127.0.0.1"}:
        raise HTTPException(status_code=400, detail="WebAuthn requires HTTPS")
    return origin, rp_id


def _challenge_row(
    db: Session,
    *,
    challenge: str,
    user_id: int | None,
    purpose: str,
    origin: str,
    rp_id: str,
) -> None:
    db.query(WebAuthnChallenge).filter(
        WebAuthnChallenge.user_id == user_id,
        WebAuthnChallenge.purpose == purpose,
    ).delete(synchronize_session=False)
    db.add(
        WebAuthnChallenge(
            challenge=challenge,
            user_id=user_id,
            purpose=purpose,
            expected_origin=origin,
            expected_rp_id=rp_id,
            expires_at=datetime.utcnow() + CHALLENGE_TTL,
        )
    )
    db.commit()


def _consume_challenge(
    db: Session,
    challenge_value: str,
    *,
    user_id: int | None,
    purpose: str,
) -> dict[str, str]:
    row = (
        db.query(WebAuthnChallenge)
        .filter(
            WebAuthnChallenge.challenge == challenge_value,
            WebAuthnChallenge.user_id == user_id,
            WebAuthnChallenge.purpose == purpose,
        )
        .with_for_update()
        .first()
    )
    if row is None or row.expires_at <= datetime.utcnow():
        if row is not None:
            db.delete(row)
            db.commit()
        raise HTTPException(status_code=400, detail="WebAuthn challenge is invalid or expired")
    consumed = {
        "challenge": row.challenge,
        "expected_origin": row.expected_origin,
        "expected_rp_id": row.expected_rp_id,
    }
    db.delete(row)
    db.commit()
    return consumed


def _active_credentials(db: Session, user_id: int) -> list[WebAuthnCredential]:
    return (
        db.query(WebAuthnCredential)
        .filter(WebAuthnCredential.user_id == user_id, WebAuthnCredential.is_active.is_(True))
        .order_by(WebAuthnCredential.created_at.asc())
        .all()
    )


def _passwordless_user(db: Session, username: str) -> User | None:
    return (
        db.query(User)
        .filter(User.username == username.strip(), User.is_active.is_(True))
        .first()
    )


def _ensure_passwordless_login_allowed(db: Session, user: User | None, identifier: str) -> None:
    if user is not None and getattr(user, "is_staff", False):
        ensure_staff_login_allowed(identifier)
    else:
        ensure_login_allowed(db, identifier)


def _record_passwordless_login_failure(
    db: Session,
    user: User | None,
    identifier: str,
    request: Request,
) -> None:
    if user is not None and getattr(user, "is_staff", False):
        record_staff_login_failure(identifier)
    else:
        record_login_attempt(
            db,
            identifier,
            successful=False,
            ip_address=request.client.host if request.client else None,
        )


def _biometric_challenge_user(db: Session, temporary_token: str) -> User:
    if is_token_revoked(temporary_token):
        raise HTTPException(status_code=401, detail="Biometric challenge has expired")
    try:
        claims = jwt.decode(
            temporary_token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            audience=WEBAUTHN_CHALLENGE_AUDIENCE,
            options={"require": ["exp", "iat"]},
        )
    except JWTError as error:
        raise HTTPException(status_code=401, detail="Biometric challenge is invalid or expired") from error
    if claims.get("type") != "biometric_challenge" or claims.get("scope") != "webauthn:2fa":
        raise HTTPException(status_code=401, detail="A password-verified biometric challenge is required")
    username = claims.get("sub")
    if not isinstance(username, str) or not username:
        raise HTTPException(status_code=401, detail="Biometric challenge is invalid")
    user_id = claims.get("user_id")
    if not isinstance(user_id, int):
        raise HTTPException(status_code=401, detail="Biometric challenge is invalid")
    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    if user is None or user.username != username:
        raise HTTPException(status_code=401, detail="Biometric challenge is invalid")
    issued_at = claims.get("iat")
    if user.password_changed_at and (
        not isinstance(issued_at, (int, float))
        or datetime.fromtimestamp(issued_at, timezone.utc).replace(tzinfo=None) <= user.password_changed_at
    ):
        raise HTTPException(status_code=401, detail="Login credentials changed. Please sign in again.")
    return user


@router.get("/credentials")
def list_webauthn_credentials(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {
        "credentials": [
            {
                "id": credential.id,
                "device_label": credential.device_label or "Security key",
                "created_at": credential.created_at.isoformat() if credential.created_at else None,
                "last_used_at": credential.last_used_at.isoformat() if credential.last_used_at else None,
            }
            for credential in _active_credentials(db, current_user.id)
        ]
    }


@router.delete("/credentials/{credential_id}")
def remove_webauthn_credential(
    credential_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    credential = (
        db.query(WebAuthnCredential)
        .filter(
            WebAuthnCredential.id == credential_id,
            WebAuthnCredential.user_id == current_user.id,
            WebAuthnCredential.is_active.is_(True),
        )
        .first()
    )
    if credential is None:
        raise HTTPException(status_code=404, detail="Biometric credential not found")
    credential.is_active = False
    db.commit()
    return {"removed": True}


@router.post("/register/begin")
def begin_registration(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    origin, rp_id = _origin_and_rp_id(request)
    options = generate_registration_options(
        rp_id=rp_id,
        rp_name="FoodSrijan Group",
        user_name=current_user.username,
        user_id=f"foodsrijan-user-{current_user.id}".encode("utf-8"),
        user_display_name=(
            " ".join(part for part in (current_user.first_name, current_user.last_name) if part).strip()
            or current_user.username
        ),
        authenticator_selection=AuthenticatorSelectionCriteria(
            authenticator_attachment=AuthenticatorAttachment.PLATFORM,
            resident_key=ResidentKeyRequirement.PREFERRED,
            user_verification=UserVerificationRequirement.REQUIRED,
        ),
        exclude_credentials=[
            PublicKeyCredentialDescriptor(id=_b64url_decode(item.credential_id))
            for item in _active_credentials(db, current_user.id)
        ],
    )
    options_json = json.loads(options_to_json(options))
    _challenge_row(
        db,
        challenge=options_json["challenge"],
        user_id=current_user.id,
        purpose="register",
        origin=origin,
        rp_id=rp_id,
    )
    return {"publicKey": options_json}


@router.post("/register/complete")
def complete_registration(
    payload: RegistrationComplete,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    challenge = _consume_challenge(
        db,
        payload.challenge,
        user_id=current_user.id,
        purpose="register",
    )
    try:
        verification = verify_registration_response(
            credential=payload.credential,
            expected_challenge=_b64url_decode(challenge["challenge"]),
            expected_rp_id=challenge["expected_rp_id"],
            expected_origin=challenge["expected_origin"],
            require_user_verification=True,
        )
    except Exception as error:
        logger.info("WebAuthn registration verification rejected (%s)", type(error).__name__)
        raise HTTPException(status_code=400, detail="WebAuthn registration could not be verified") from error

    credential_id = _b64url_encode(verification.credential_id)
    existing = (
        db.query(WebAuthnCredential)
        .filter(WebAuthnCredential.credential_id == credential_id)
        .first()
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="This biometric credential is already registered")

    credential = WebAuthnCredential(
        user_id=current_user.id,
        credential_id=credential_id,
        public_key=_b64url_encode(verification.credential_public_key),
        sign_count=verification.sign_count,
        device_label=(payload.device_label or "").strip()[:255] or None,
        transports=[
            value
            for value in (payload.credential.get("response", {}).get("transports") or [])
            if isinstance(value, str)
        ],
        is_active=True,
    )
    db.add(credential)
    db.commit()
    db.refresh(credential)
    return {
        "registered": True,
        "credential": {
            "id": credential.id,
            "device_label": credential.device_label or "Security key",
            "created_at": credential.created_at.isoformat() if credential.created_at else None,
        },
    }


@router.post("/login/begin")
def begin_login(
    payload: LoginBegin,
    request: Request,
    db: Session = Depends(get_db),
):
    user = _biometric_challenge_user(db, payload.temporary_token)
    ensure_login_allowed(db, user.username)
    credentials = _active_credentials(db, user.id)
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Biometric login is unavailable for this account")

    origin, rp_id = _origin_and_rp_id(request)
    options = generate_authentication_options(
        rp_id=rp_id,
        allow_credentials=[
            PublicKeyCredentialDescriptor(id=_b64url_decode(credential.credential_id))
            for credential in credentials
        ],
        user_verification=UserVerificationRequirement.REQUIRED,
    )
    options_json = json.loads(options_to_json(options))
    _challenge_row(
        db,
        challenge=options_json["challenge"],
        user_id=user.id,
        purpose="login_2fa",
        origin=origin,
        rp_id=rp_id,
    )
    return {"publicKey": options_json}


@router.post("/login/complete")
def complete_login(
    payload: LoginComplete,
    request: Request,
    db: Session = Depends(get_db),
):
    user = _biometric_challenge_user(db, payload.temporary_token)
    identifier = user.username

    challenge = _consume_challenge(
        db,
        payload.challenge,
        user_id=user.id,
        purpose="login_2fa",
    )
    supplied_credential_id = payload.credential.get("id")
    credential = (
        db.query(WebAuthnCredential)
        .filter(
            WebAuthnCredential.user_id == user.id,
            WebAuthnCredential.credential_id == supplied_credential_id,
            WebAuthnCredential.is_active.is_(True),
        )
        .first()
    )
    if credential is None:
        record_login_attempt(
            db,
            identifier,
            successful=False,
            ip_address=request.client.host if request.client else None,
        )
        raise HTTPException(status_code=401, detail="Invalid biometric login")

    try:
        verification = verify_authentication_response(
            credential=payload.credential,
            expected_challenge=_b64url_decode(challenge["challenge"]),
            expected_rp_id=challenge["expected_rp_id"],
            expected_origin=challenge["expected_origin"],
            credential_public_key=_b64url_decode(credential.public_key),
            credential_current_sign_count=credential.sign_count,
            require_user_verification=True,
        )
    except Exception as error:
        logger.info("WebAuthn authentication rejected (%s)", type(error).__name__)
        record_login_attempt(
            db,
            identifier,
            successful=False,
            ip_address=request.client.host if request.client else None,
        )
        raise HTTPException(status_code=401, detail="Invalid biometric login") from error

    credential.sign_count = verification.new_sign_count
    credential.last_used_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    revoke_token(payload.temporary_token)
    record_login_attempt(
        db,
        identifier,
        successful=True,
        ip_address=request.client.host if request.client else None,
    )
    update_last_login(db, user)
    return {
        "access_token": create_user_token(user),
        "token_type": "bearer",
    }


@router.post("/passwordless/begin")
def begin_passwordless_login(
    payload: PasswordlessLoginBegin,
    request: Request,
    db: Session = Depends(get_db),
):
    identifier = payload.username.strip()
    user = _passwordless_user(db, identifier)
    _ensure_passwordless_login_allowed(db, user, identifier)
    if user is None or user.force_password_change:
        raise HTTPException(status_code=401, detail="Biometric login is unavailable")

    credentials = _active_credentials(db, user.id)
    if not credentials:
        raise HTTPException(status_code=401, detail="Biometric login is unavailable")

    origin, rp_id = _origin_and_rp_id(request)
    options = generate_authentication_options(
        rp_id=rp_id,
        allow_credentials=[
            PublicKeyCredentialDescriptor(id=_b64url_decode(credential.credential_id))
            for credential in credentials
        ],
        user_verification=UserVerificationRequirement.REQUIRED,
    )
    options_json = json.loads(options_to_json(options))
    _challenge_row(
        db,
        challenge=options_json["challenge"],
        user_id=user.id,
        purpose="passwordless",
        origin=origin,
        rp_id=rp_id,
    )
    return {"publicKey": options_json}


@router.post("/login-verify")
@router.post("/passwordless/complete")
def complete_passwordless_login(
    payload: PasswordlessLoginComplete,
    request: Request,
    db: Session = Depends(get_db),
):
    identifier = payload.username.strip()
    user = _passwordless_user(db, identifier)
    _ensure_passwordless_login_allowed(db, user, identifier)
    if user is None or user.force_password_change:
        _record_passwordless_login_failure(db, user, identifier, request)
        raise HTTPException(status_code=401, detail="Invalid biometric login")

    challenge = _consume_challenge(
        db,
        payload.challenge,
        user_id=user.id,
        purpose="passwordless",
    )
    credential = (
        db.query(WebAuthnCredential)
        .filter(
            WebAuthnCredential.user_id == user.id,
            WebAuthnCredential.credential_id == payload.credential.get("id"),
            WebAuthnCredential.is_active.is_(True),
        )
        .first()
    )
    if credential is None:
        _record_passwordless_login_failure(db, user, identifier, request)
        raise HTTPException(status_code=401, detail="Invalid biometric login")

    try:
        verification = verify_authentication_response(
            credential=payload.credential,
            expected_challenge=_b64url_decode(challenge["challenge"]),
            expected_rp_id=challenge["expected_rp_id"],
            expected_origin=challenge["expected_origin"],
            credential_public_key=_b64url_decode(credential.public_key),
            credential_current_sign_count=credential.sign_count,
            require_user_verification=True,
        )
    except Exception as error:
        logger.info("WebAuthn passwordless authentication rejected (%s)", type(error).__name__)
        _record_passwordless_login_failure(db, user, identifier, request)
        raise HTTPException(status_code=401, detail="Invalid biometric login") from error

    credential.sign_count = verification.new_sign_count
    credential.last_used_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    if getattr(user, "is_staff", False):
        clear_staff_login_failures(identifier)
    else:
        record_login_attempt(
            db,
            identifier,
            successful=True,
            ip_address=request.client.host if request.client else None,
        )
    update_last_login(db, user)
    return {
        "access_token": create_user_token(user),
        "token_type": "bearer",
    }
