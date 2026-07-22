from datetime import timedelta

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models import Role, RoleName, User
from app.security import create_token, hash_password


def create_user(*, active: bool) -> User:
    with SessionLocal() as db:
        role = Role(name=RoleName.MANAGER)
        user = User(
            email="inactive@fleetops.fr" if not active else "active@fleetops.fr",
            full_name="Test User",
            password_hash=hash_password("FleetOps!2026"),
            is_active=active,
            role=role,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def test_http_error_uses_standard_envelope(client):
    response = client.get("/api/v1/vehicles")

    assert response.status_code == 401
    assert response.json() == {
        "code": "AUTH_REQUIRED",
        "message": "Authentification requise.",
        "details": {},
    }


def test_validation_error_uses_standard_envelope(client):
    response = client.post("/api/v1/auth/login", json={"email": "invalid", "password": "short"})

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["message"] == "Les données envoyées sont invalides."
    assert body["details"]["errors"]


def test_inactive_user_cannot_login(client):
    create_user(active=False)

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "inactive@fleetops.fr", "password": "FleetOps!2026"},
    )

    assert response.status_code == 401
    assert response.json()["code"] == "USER_INACTIVE"


def test_inactive_user_cannot_refresh(client):
    user = create_user(active=False)
    refresh_token = create_token(str(user.id), "refresh", timedelta(days=1))
    client.cookies.set("refresh_token", refresh_token)

    response = client.post("/api/v1/auth/refresh")

    assert response.status_code == 401
    assert response.json()["code"] == "USER_INACTIVE"


def test_unexpected_error_uses_standard_envelope():
    @app.get("/_test/unexpected-error")
    def unexpected_error_route():
        raise RuntimeError("test failure")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/_test/unexpected-error")

    assert response.status_code == 500
    assert response.json() == {
        "code": "INTERNAL_ERROR",
        "message": "Une erreur interne est survenue.",
        "details": {},
    }
