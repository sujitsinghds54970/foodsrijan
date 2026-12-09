from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.main import app
from app.models import WebAuthnChallenge, WebAuthnCredential
from app.routes import auth_webauthn
from app.utils.auth_system import auth_guard
from test_staff_management import _auth, ctx


def test_security_feature_routes_match_frontend_api_paths():
    paths = set(app.openapi()["paths"])

    assert {
        "/api/users/credential-management",
        "/api/users/{user_id}/credentials",
        "/api/auth/webauthn/register/begin",
        "/api/auth/webauthn/register/complete",
        "/api/auth/webauthn/login/begin",
        "/api/auth/webauthn/login/complete",
        "/api/auth/webauthn/passwordless/begin",
        "/api/auth/webauthn/passwordless/complete",
        "/api/auth/webauthn/login-verify",
        "/api/auth/webauthn/credentials/{credential_id}",
        "/api/auth/check-biometrics/{username}",
    } <= paths


def test_biometric_availability_is_false_for_missing_or_password_reset_accounts(ctx):
    unavailable = ctx["client"].get("/api/auth/check-biometrics/staff_a")
    assert unavailable.status_code == 200
    assert unavailable.json() == {"available": False}

    ctx["staff_a"].force_password_change = False
    ctx["db"].add(
        WebAuthnCredential(
            user_id=ctx["staff_a"].id,
            credential_id="available-credential",
            public_key="public-key",
            sign_count=0,
            transports=[],
        )
    )
    ctx["db"].commit()
    available = ctx["client"].get("/api/auth/check-biometrics/staff_a")
    assert available.status_code == 200
    assert available.json() == {"available": True}


def test_biometric_challenge_token_cannot_authenticate_general_api(ctx):
    ctx["staff_a"].force_password_change = False
    ctx["db"].add(
        WebAuthnCredential(
            user_id=ctx["staff_a"].id,
            credential_id="2fa-credential",
            public_key="public-key",
            sign_count=0,
            transports=[],
        )
    )
    ctx["db"].commit()
    login = ctx["client"].post(
        "/api/auth/login",
        json={"username": ctx["staff_a"].username, "password": "StaffPass9!A"},
    )
    assert login.status_code == 200, login.text
    token = login.json()["temporary_token"]
    assert login.json()["requires_biometric"] is True
    assert auth_webauthn._biometric_challenge_user(ctx["db"], token) is ctx["staff_a"]

    response = ctx["client"].get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


def test_webauthn_challenge_requires_its_specific_audience(ctx):
    token = auth_guard.create_access_token(
        {
            "sub": ctx["staff_a"].username,
            "user_id": ctx["staff_a"].id,
            "type": "biometric_challenge",
            "scope": "webauthn:2fa",
            "aud": "foodsrijan:api",
        }
    )

    with pytest.raises(HTTPException) as error:
        auth_webauthn._biometric_challenge_user(ctx["db"], token)

    assert error.value.status_code == 401


def test_registration_requests_a_platform_authenticator(ctx):
    WebAuthnChallenge.__table__.create(ctx["db"].bind)
    response = ctx["client"].post(
        "/api/auth/webauthn/register/begin",
        headers={**_auth(ctx["staff_a"]), "Origin": "https://foodsrijan.com"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["publicKey"]["authenticatorSelection"]["authenticatorAttachment"] == "platform"


def test_registration_completes_and_saves_platform_credential(ctx, monkeypatch):
    WebAuthnChallenge.__table__.create(ctx["db"].bind)
    auth_headers = {**_auth(ctx["staff_a"]), "Origin": "https://foodsrijan.com"}
    begin = ctx["client"].post(
        "/api/auth/webauthn/register/begin",
        headers=auth_headers,
    )
    assert begin.status_code == 200, begin.text
    options = begin.json()["publicKey"]

    monkeypatch.setattr(
        auth_webauthn,
        "verify_registration_response",
        lambda **_: SimpleNamespace(
            credential_id=b"registered-id",
            credential_public_key=b"registered-public-key",
            sign_count=0,
        ),
    )
    complete = ctx["client"].post(
        "/api/auth/webauthn/register/complete",
        headers=auth_headers,
        json={
            "challenge": options["challenge"],
            "device_label": "Work laptop",
            "credential": {
                "id": "cmVnaXN0ZXJlZC1pZA",
                "response": {"transports": ["internal"]},
            },
        },
    )

    assert complete.status_code == 200, complete.text
    assert complete.json()["registered"] is True
    assert complete.json()["credential"]["device_label"] == "Work laptop"
    stored = ctx["db"].query(WebAuthnCredential).filter_by(user_id=ctx["staff_a"].id).one()
    assert stored.credential_id == "cmVnaXN0ZXJlZC1pZA"
    assert stored.public_key == "cmVnaXN0ZXJlZC1wdWJsaWMta2V5"
    assert stored.transports == ["internal"]


def test_passwordless_login_issues_token_after_verified_assertion(ctx, monkeypatch):
    WebAuthnChallenge.__table__.create(ctx["db"].bind)
    ctx["staff_a"].force_password_change = False
    credential = WebAuthnCredential(
        user_id=ctx["staff_a"].id,
        credential_id="Y3JlZGVudGlhbA",
        public_key="cHVibGljLWtleQ",
        sign_count=0,
        transports=[],
        device_label="Staff phone",
    )
    ctx["db"].add(credential)
    ctx["db"].commit()

    begin = ctx["client"].post(
        "/api/auth/webauthn/passwordless/begin",
        json={"username": ctx["staff_a"].username},
        headers={"Origin": "https://foodsrijan.com"},
    )
    assert begin.status_code == 200, begin.text
    options = begin.json()["publicKey"]
    assert options["rpId"] == "foodsrijan.com"
    assert len(options["allowCredentials"]) == 1
    challenge = ctx["db"].query(WebAuthnChallenge).filter_by(purpose="passwordless").one()
    assert challenge.expected_origin == "https://foodsrijan.com"
    assert challenge.expected_rp_id == "foodsrijan.com"

    monkeypatch.setattr(
        auth_webauthn,
        "verify_authentication_response",
        lambda **_: SimpleNamespace(new_sign_count=1),
    )
    complete = ctx["client"].post(
        "/api/auth/webauthn/login-verify",
        json={
            "username": ctx["staff_a"].username,
            "challenge": options["challenge"],
            "credential": {"id": credential.credential_id},
        },
        headers={"Origin": "https://foodsrijan.com"},
    )

    assert complete.status_code == 200, complete.text
    assert complete.json()["token_type"] == "bearer"
    assert isinstance(complete.json()["access_token"], str)
    assert credential.sign_count == 1


def test_passwordless_login_is_blocked_when_password_change_is_required(ctx):
    WebAuthnChallenge.__table__.create(ctx["db"].bind)
    response = ctx["client"].post(
        "/api/auth/webauthn/passwordless/begin",
        json={"username": ctx["staff_a"].username},
        headers={"Origin": "https://foodsrijan.com"},
    )

    assert response.status_code == 401


def test_user_can_remove_own_biometric_credential(ctx):
    credential = WebAuthnCredential(
        user_id=ctx["staff_a"].id,
        credential_id="owned-credential",
        public_key="public-key",
        sign_count=0,
        transports=[],
        device_label="Staff phone",
    )
    ctx["db"].add(credential)
    ctx["db"].commit()
    ctx["db"].refresh(credential)

    response = ctx["client"].delete(
        f"/api/auth/webauthn/credentials/{credential.id}",
        headers=_auth(ctx["staff_a"]),
    )

    assert response.status_code == 200
    assert response.json() == {"removed": True}
    assert credential.is_active is False


def test_user_cannot_remove_another_users_biometric_credential(ctx):
    credential = WebAuthnCredential(
        user_id=ctx["staff_b"].id,
        credential_id="other-users-credential",
        public_key="public-key",
        sign_count=0,
        transports=[],
        device_label="Other staff phone",
    )
    ctx["db"].add(credential)
    ctx["db"].commit()
    ctx["db"].refresh(credential)

    response = ctx["client"].delete(
        f"/api/auth/webauthn/credentials/{credential.id}",
        headers=_auth(ctx["staff_a"]),
    )

    assert response.status_code == 404
    assert credential.is_active is True
