from __future__ import annotations

import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Branch, User
from app.services.token_revocation import revoke_user_sessions
from app.utils.auth_system import auth_guard, get_current_user, is_super_ceo_user
from app.utils.authority_resolver import normalize_role_name
from app.utils.validators import validate_password_strength


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/users", tags=["User Credentials"])


class CredentialUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str | None = Field(default=None, min_length=3, max_length=50)
    current_password: str | None = Field(default=None, min_length=1, max_length=72)
    password: str | None = Field(default=None, min_length=12, max_length=72)

    @model_validator(mode="after")
    def require_update(self):
        if self.username is None and self.password is None:
            raise ValueError("Provide a username or password to update.")
        return self


def _role_key(user: User) -> str:
    return normalize_role_name(user.role).replace("_", "")


def _is_company_ceo(user: User) -> bool:
    return bool(user.is_company_ceo or _role_key(user) == "companyceo")


def _is_manager(user: User) -> bool:
    return bool(
        user.is_outlet_manager
        or _role_key(user) in {"manager", "outletmanager", "branchmanager"}
    )


def _is_staff(user: User) -> bool:
    return bool(
        user.is_staff
        or _role_key(user) in {"staff", "staffemployee", "employee", "chef", "cashier"}
    )


def _company_id(user: User, db: Session) -> int | None:
    company_id = user.company_id or user.current_company_id
    if company_id:
        return company_id
    branch_id = user.outlet_id or user.branch_id
    if not branch_id:
        return None
    return db.query(Branch.company_id).filter(Branch.id == branch_id).scalar()


def _branch_id(user: User) -> int | None:
    return user.outlet_id or user.branch_id


def _can_manage_credentials(actor: User, target: User, db: Session) -> bool:
    if actor.id == target.id or is_super_ceo_user(actor):
        return True

    target_is_manager_or_staff = _is_manager(target) or _is_staff(target)
    if _is_company_ceo(actor) and target_is_manager_or_staff:
        actor_company_id = _company_id(actor, db)
        return actor_company_id is not None and _company_id(target, db) == actor_company_id

    actor_branch_id = _branch_id(actor)
    return (
        _is_manager(actor)
        and _is_staff(target)
        and actor_branch_id is not None
        and _branch_id(target) == actor_branch_id
    )


def _subordinates(actor: User, db: Session, limit: int) -> list[User]:
    query = db.query(User).filter(User.id != actor.id, User.is_deleted.is_(False))
    if is_super_ceo_user(actor):
        return query.order_by(User.username.asc()).limit(limit).all()

    if _is_company_ceo(actor):
        company_id = _company_id(actor, db)
        if company_id is None:
            return []
        branch_ids = db.query(Branch.id).filter(Branch.company_id == company_id)
        candidates = query.filter(
            (User.company_id == company_id)
            | (User.current_company_id == company_id)
            | User.branch_id.in_(branch_ids)
            | User.outlet_id.in_(branch_ids)
        ).order_by(User.username.asc()).limit(limit * 4).all()
        return [user for user in candidates if _can_manage_credentials(actor, user, db)][:limit]

    if _is_manager(actor):
        branch_id = _branch_id(actor)
        if branch_id is None:
            return []
        candidates = query.filter(
            (User.branch_id == branch_id) | (User.outlet_id == branch_id)
        ).order_by(User.username.asc()).limit(limit * 4).all()
        return [user for user in candidates if _can_manage_credentials(actor, user, db)][:limit]

    return []


def _credential_subject(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "display_name": (
            " ".join(part for part in (user.first_name, user.last_name) if part).strip()
            or user.display_name
            or user.username
        ),
        "role": user.role,
    }


@router.get("/credential-management")
def get_credential_management(
    limit: int = Query(default=100, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {
        "self": _credential_subject(current_user),
        "can_manage_subordinates": is_super_ceo_user(current_user)
        or _is_company_ceo(current_user)
        or _is_manager(current_user),
        "subordinates": [
            _credential_subject(user) for user in _subordinates(current_user, db, limit)
        ],
    }


@router.put("/{user_id}/credentials")
def update_user_credentials(
    user_id: int,
    payload: CredentialUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id).first()
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if not _can_manage_credentials(current_user, target, db):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to manage these credentials")

    changes: list[str] = []
    if payload.username is not None:
        username = payload.username.strip()
        if not username:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Username cannot be empty")
        existing = db.query(User.id).filter(User.username == username, User.id != target.id).first()
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username is already in use")
        if target.username != username:
            target.username = username
            changes.append("username")

    password_changed = payload.password is not None
    if password_changed:
        if target.id == current_user.id:
            if not payload.current_password or not auth_guard.verify_password(
                payload.current_password, target.hashed_password
            ):
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
        is_valid, errors = validate_password_strength(payload.password or "")
        if not is_valid:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=errors)
        target.hashed_password = auth_guard.hash_password(payload.password or "")
        changes.append("password")

    if payload.current_password is not None and not password_changed:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Current password requires a new password")

    sessions_invalidated = bool(changes)
    if sessions_invalidated:
        target.password_changed_at = datetime.utcnow()
        target.force_password_change = False

    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Credential update conflicts with an existing account") from error

    if sessions_invalidated:
        revoke_user_sessions(target.id, target.password_changed_at)
    logger.info(
        "Credentials updated actor_id=%s target_id=%s fields=%s",
        current_user.id,
        target.id,
        ",".join(changes),
    )
    return {
        "user": _credential_subject(target),
        "updated_fields": changes,
        "sessions_invalidated": sessions_invalidated,
    }
