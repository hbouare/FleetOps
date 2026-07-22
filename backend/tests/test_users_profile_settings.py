from datetime import timedelta

from sqlalchemy import func, select

from app.core.config import settings
from app.db.seed import seed
from app.db.session import SessionLocal
from app.models import AuditLog, Role, RoleName, User
from app.security import create_token, hash_password


def make_user(role_name: RoleName, email: str, password: str = "InitialPass!2026") -> tuple[User, dict[str, str]]:
    with SessionLocal() as db:
        role = db.scalar(select(Role).where(Role.name == role_name))
        if role is None:
            role = Role(name=role_name)
            db.add(role)
            db.flush()
        user = User(
            email=email.lower(),
            full_name="Test User",
            password_hash=hash_password(password),
            role=role,
            is_active=True,
            token_version=0,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        token = create_token(str(user.id), "access", timedelta(minutes=5), user.token_version)
        user_id = user.id
    with SessionLocal() as db:
        return db.get(User, user_id), {"Authorization": f"Bearer {token}"}


def test_users_admin_crud_normalizes_email_and_rejects_case_duplicate(client):
    admin, headers = make_user(RoleName.ADMIN, "admin@users.example")
    with SessionLocal() as db:
        db.add(Role(name=RoleName.MANAGER))
        db.commit()
    payload = {
        "email": "  Qa.Manager@Example.COM ",
        "full_name": "Manager",
        "role": "manager",
        "password": "Temporary!2026",
        "must_change_password": True,
    }
    created = client.post("/api/v1/users", headers=headers, json=payload)
    assert created.status_code == 201, created.text
    assert created.json()["email"] == "qa.manager@example.com"
    assert "password_hash" not in created.json()
    duplicate = client.post("/api/v1/users", headers=headers, json={**payload, "email": "QA.MANAGER@example.com"})
    assert duplicate.status_code == 409 and duplicate.json()["code"] == "USER_DUPLICATE"
    listed = client.get("/api/v1/users", headers=headers, params={"search": "manager", "role_name": "manager"})
    assert listed.status_code == 200 and listed.json()["total"] == 1
    assert client.get("/api/v1/users", headers=make_user(RoleName.MANAGER, "manager@rbac.test")[1]).status_code == 403
    with SessionLocal() as db:
        assert db.scalar(select(func.count(AuditLog.id)).where(AuditLog.action == "user.create")) == 1


def test_user_self_lockout_protections_and_activation(client):
    admin, headers = make_user(RoleName.ADMIN, "self@users.example")
    assert client.post(f"/api/v1/users/{admin.id}/deactivate", headers=headers).json()["code"] == "SELF_DEACTIVATION"
    demote = client.put(
        f"/api/v1/users/{admin.id}",
        headers=headers,
        json={"email": admin.email, "full_name": admin.full_name, "role": "manager"},
    )
    assert demote.status_code == 409 and demote.json()["code"] == "SELF_DEMOTION"
    target, _ = make_user(RoleName.MANAGER, "target@users.test")
    deactivated = client.post(f"/api/v1/users/{target.id}/deactivate", headers=headers)
    assert deactivated.status_code == 200 and deactivated.json()["is_active"] is False
    assert client.post(f"/api/v1/users/{target.id}/activate", headers=headers).json()["is_active"] is True


def test_profile_change_password_revokes_existing_tokens_and_updates_login(client):
    user, headers = make_user(RoleName.MANAGER, "profile@users.example")
    assert (
        client.put("/api/v1/profile", headers=headers, json={"full_name": "Updated Name"}).json()["full_name"]
        == "Updated Name"
    )
    changed = client.post(
        "/api/v1/profile/change-password",
        headers=headers,
        json={
            "current_password": "InitialPass!2026",
            "new_password": "ChangedPass!2026",
            "confirmation": "ChangedPass!2026",
        },
    )
    assert changed.status_code == 204
    assert client.get("/api/v1/profile", headers=headers).status_code == 401
    logged = client.post("/api/v1/auth/login", json={"email": "PROFILE@USERS.EXAMPLE", "password": "ChangedPass!2026"})
    assert logged.status_code == 200
    with SessionLocal() as db:
        stored = db.get(User, user.id)
        assert (
            stored.must_change_password is False
            and stored.password_changed_at is not None
            and stored.last_login_at is not None
        )


def test_settings_read_update_version_conflict_and_rbac(client):
    admin, headers = make_user(RoleName.ADMIN, "settings@users.test")
    initial = client.get("/api/v1/settings", headers=headers)
    assert initial.status_code == 200 and initial.json()["currency"] == "EUR"
    payload = {
        "organization_name": "Fleet QA",
        "currency": "EUR",
        "timezone": "Europe/Paris",
        "alert_horizon_days": 45,
        "default_tax_rate": "20.00",
        "version": initial.json()["version"],
    }
    updated = client.put("/api/v1/settings", headers=headers, json=payload)
    assert updated.status_code == 200 and updated.json()["version"] == initial.json()["version"] + 1
    conflict = client.put("/api/v1/settings", headers=headers, json=payload)
    assert conflict.status_code == 409 and conflict.json()["code"] == "SETTINGS_VERSION_CONFLICT"
    manager_headers = make_user(RoleName.MANAGER, "settings-manager@users.test")[1]
    assert client.get("/api/v1/settings", headers=manager_headers).status_code == 200
    assert (
        client.put(
            "/api/v1/settings", headers=manager_headers, json={**payload, "version": updated.json()["version"]}
        ).status_code
        == 403
    )


def test_production_seed_does_not_create_known_accounts():
    previous = settings.app_env
    settings.app_env = "production"
    try:
        seed()
        with SessionLocal() as db:
            assert db.scalar(select(func.count(User.id))) == 0
            assert db.scalar(select(func.count(Role.id))) == 3
    finally:
        settings.app_env = previous
