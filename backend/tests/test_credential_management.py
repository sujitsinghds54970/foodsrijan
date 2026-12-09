from __future__ import annotations

from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Branch, Brand, Company, User
from app.services.token_revocation import is_user_session_revoked, reset_state
from app.utils.auth_system import auth_guard, decode_access_token, get_current_user
from app.routes.user_credentials import _can_manage_credentials


def _user(**updates):
    values = {
        "id": 1,
        "username": "user",
        "role": "staff",
        "is_active": True,
        "is_super_ceo": False,
        "is_super_admin": False,
        "is_company_ceo": False,
        "is_outlet_manager": False,
        "is_staff": False,
        "company_id": 1,
        "current_company_id": 1,
        "branch_id": 1,
        "outlet_id": 1,
    }
    values.update(updates)
    return type("CredentialUser", (), values)()


def test_credential_authorization_enforces_company_and_outlet_scopes():
    db = object()
    super_ceo = _user(role="super_ceo", is_super_ceo=True)
    company_ceo = _user(role="company_ceo", is_company_ceo=True)
    manager = _user(role="outlet_manager", is_outlet_manager=True)
    staff = _user(role="staff", is_staff=True, id=2)

    assert _can_manage_credentials(super_ceo, _user(company_id=99, id=9), db)
    assert _can_manage_credentials(company_ceo, manager, db)
    assert _can_manage_credentials(company_ceo, staff, db)
    assert not _can_manage_credentials(company_ceo, _user(role="company_ceo", is_company_ceo=True, id=3), db)
    assert not _can_manage_credentials(company_ceo, _user(role="staff", is_staff=True, company_id=2, id=4), db)
    assert _can_manage_credentials(manager, staff, db)
    assert not _can_manage_credentials(manager, _user(role="staff", is_staff=True, branch_id=2, outlet_id=2, id=5), db)
    assert not _can_manage_credentials(manager, _user(role="outlet_manager", is_outlet_manager=True, id=6), db)
    assert _can_manage_credentials(staff, staff, db)
    assert not _can_manage_credentials(staff, manager, db)


@pytest.fixture()
def credential_context(monkeypatch):
    reset_state()
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine, tables=[
        Company.__table__,
        Brand.__table__,
        Branch.__table__,
        User.__table__,
    ])
    db = Session(engine, expire_on_commit=False)
    company = Company(name="Credential Foods", slug="credential-foods", is_active=True, is_deleted=False)
    db.add(company)
    db.flush()
    branch = Branch(
        company_id=company.id,
        name="Outlet One",
        location="City",
        address="Street",
        city="City",
        state="State",
        pincode="100000",
        phone="9876543210",
        email="outlet@example.test",
        branch_code="OUTLET1",
    )
    db.add(branch)
    db.flush()
    actor = User(
        username="ceo",
        email="ceo@example.test",
        hashed_password=auth_guard.hash_password("SafePassword9!A"),
        role="company_ceo",
        is_active=True,
        is_company_ceo=True,
        company_id=company.id,
        current_company_id=company.id,
        first_name="Company",
        last_name="CEO",
        phone="9876500001",
    )
    staff = User(
        username="staff",
        email="staff@example.test",
        hashed_password=auth_guard.hash_password("SafePassword9!A"),
        role="staff",
        is_active=True,
        is_staff=True,
        company_id=company.id,
        current_company_id=company.id,
        branch_id=branch.id,
        outlet_id=branch.id,
        first_name="Outlet",
        last_name="Staff",
        phone="9876500002",
    )
    db.add_all([actor, staff])
    db.commit()
    db.refresh(actor)
    db.refresh(staff)

    def override_db():
        yield db

    def override_user():
        return actor

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = override_user
    yield TestClient(app), db, actor, staff
    app.dependency_overrides.clear()
    db.close()
    engine.dispose()
    reset_state()


def test_company_ceo_can_reset_in_company_staff_and_revokes_existing_token(credential_context):
    client, db, _, staff = credential_context
    token = auth_guard.create_access_token({
        "sub": staff.username,
        "user_id": staff.id,
        "role": staff.role,
    })
    issued_at = datetime.utcfromtimestamp(decode_access_token(token)["iat"])

    response = client.put(
        f"/api/users/{staff.id}/credentials",
        json={"password": "NewSecurePassword9!"},
    )

    assert response.status_code == 200
    assert response.json()["sessions_invalidated"] is True
    assert auth_guard.verify_password("NewSecurePassword9!", staff.hashed_password)
    assert is_user_session_revoked(staff.id, issued_at)
    assert client.get("/api/users/credential-management").status_code == 200
    assert [item["id"] for item in client.get("/api/users/credential-management").json()["subordinates"]] == [staff.id]


def test_staff_cannot_update_another_users_credentials(credential_context):
    client, _, _, staff = credential_context
    from app.routes.user_credentials import get_current_user as credentials_current_user

    app.dependency_overrides[credentials_current_user] = lambda: staff
    try:
        response = client.put(
            "/api/users/1/credentials",
            json={"password": "NewSecurePassword9!"},
        )
    finally:
        app.dependency_overrides.pop(credentials_current_user, None)

    assert response.status_code == 403
