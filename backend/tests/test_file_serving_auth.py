from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models import User
from app.routes import file_serving
from app.utils.auth_system import auth_guard


def test_staff_media_requires_authenticated_header_or_scoped_cookie(tmp_path, monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine, tables=[User.__table__])
    db = Session(engine, expire_on_commit=False)
    user = User(
        username="media_staff",
        email="media-staff@example.test",
        hashed_password=auth_guard.hash_password("SafePassword9!"),
        role="staff",
        is_active=True,
        first_name="Media",
        last_name="Staff",
        phone="+919000000010",
    )
    db.add(user)
    db.commit()

    media_dir = tmp_path / "staff"
    media_dir.mkdir()
    (media_dir / "profile.png").write_bytes(b"synthetic-image")
    monkeypatch.setattr(file_serving, "UPLOADS_DIR", tmp_path)

    test_app = FastAPI()
    test_app.include_router(file_serving.router, prefix="/api")
    test_app.dependency_overrides[get_db] = lambda: db
    token = auth_guard.create_access_token(
        {"sub": user.username, "user_id": user.id, "role": user.role}
    )

    try:
        with TestClient(test_app) as client:
            path = "/api/files/staff/profile.png"
            assert client.get(path).status_code == 401
            assert client.get(path, params={"access_token": token}).status_code == 401
            assert client.get(path, headers={"Authorization": f"Bearer {token}"}).status_code == 200
            assert client.get(path, cookies={"media_access_token": token}).status_code == 200
    finally:
        db.close()
        engine.dispose()
