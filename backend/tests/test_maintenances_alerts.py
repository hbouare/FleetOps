from datetime import date, timedelta

from app.db.session import SessionLocal
from app.models import Document, Driver, MaintenanceType, Role, RoleName, User
from app.security import create_token, hash_password


def auth(role_name: RoleName = RoleName.MANAGER) -> dict[str, str]:
    with SessionLocal() as db:
        role = Role(name=role_name)
        user = User(
            email=f"{role_name.value}@phase5.test",
            full_name="Phase Five",
            password_hash=hash_password("FleetOps!2026"),
            role=role,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        token = create_token(str(user.id), "access", timedelta(minutes=5))
    return {"Authorization": f"Bearer {token}"}


def vehicle(client, headers: dict[str, str], index: int = 1) -> dict:
    payload = {
        "registration": f"MT-{index:03}-FR",
        "brand": "Renault",
        "model": "Master",
        "year": 2024,
        "vin": f"VF1MAINTN{index:08}",
        "vehicle_type": "utilitaire",
        "energy": "diesel",
        "current_mileage": 1000,
        "status": "available",
        "site": "Lyon",
    }
    response = client.post("/api/v1/vehicles", headers=headers, json=payload)
    assert response.status_code == 201
    return response.json()


def maintenance_type() -> int:
    with SessionLocal() as db:
        item = MaintenanceType(name="Révision test")
        db.add(item)
        db.commit()
        db.refresh(item)
        return item.id


def maintenance_payload(vehicle_id: int, type_id: int, **changes) -> dict:
    payload = {
        "vehicle_id": vehicle_id,
        "maintenance_type_id": type_id,
        "planned_date": (date.today() + timedelta(days=5)).isoformat(),
        "planned_mileage": 1500,
        "provider": "Garage QA",
        "description": "Révision annuelle",
    }
    payload.update(changes)
    return payload


def test_maintenance_crud_listing_and_lifecycle(client):
    headers = auth()
    item_vehicle = vehicle(client, headers)
    type_id = maintenance_type()
    assert client.get("/api/v1/maintenances/types", headers=headers).status_code == 200
    created = client.post(
        "/api/v1/maintenances", headers=headers, json=maintenance_payload(item_vehicle["id"], type_id)
    )
    assert created.status_code == 201
    item = created.json()
    listed = client.get(
        "/api/v1/maintenances",
        headers=headers,
        params={
            "search": "Garage",
            "status": "planned",
            "vehicle_id": item_vehicle["id"],
            "sort_by": "created_at",
            "sort_dir": "desc",
        },
    )
    assert listed.status_code == 200 and listed.json()["total"] == 1
    updated = client.put(
        f"/api/v1/maintenances/{item['id']}",
        headers=headers,
        json=maintenance_payload(item_vehicle["id"], type_id, provider="Garage modifié"),
    )
    assert updated.status_code == 200 and updated.json()["provider"] == "Garage modifié"
    started = client.post(f"/api/v1/maintenances/{item['id']}/start", headers=headers)
    assert started.status_code == 200 and started.json()["status"] == "in_progress"
    assert client.get(f"/api/v1/vehicles/{item_vehicle['id']}", headers=headers).json()["status"] == "maintenance"
    completed = client.post(
        f"/api/v1/maintenances/{item['id']}/complete",
        headers=headers,
        json={
            "completed_date": (date.today() + timedelta(days=6)).isoformat(),
            "intervention_mileage": 1600,
            "cost": "120.50",
        },
    )
    assert completed.status_code == 200 and completed.json()["status"] == "completed"
    after = client.get(f"/api/v1/vehicles/{item_vehicle['id']}", headers=headers).json()
    assert after["status"] == "available" and after["current_mileage"] == 1600
    assert client.post(f"/api/v1/maintenances/{item['id']}/start", headers=headers).status_code == 409


def test_maintenance_validation_conflicts_cancel_and_permissions(client):
    headers = auth()
    item_vehicle = vehicle(client, headers)
    type_id = maintenance_type()
    missing_schedule = maintenance_payload(item_vehicle["id"], type_id, planned_date=None, planned_mileage=None)
    assert client.post("/api/v1/maintenances", headers=headers, json=missing_schedule).status_code == 422
    assert (
        client.post("/api/v1/maintenances", headers=headers, json=maintenance_payload(9999, type_id)).status_code == 404
    )
    created = client.post(
        "/api/v1/maintenances", headers=headers, json=maintenance_payload(item_vehicle["id"], type_id)
    ).json()
    with SessionLocal() as db:
        from app.models import Vehicle, VehicleStatus

        stored = db.get(Vehicle, item_vehicle["id"])
        stored.status = VehicleStatus.ASSIGNED
        db.commit()
    conflict = client.post(f"/api/v1/maintenances/{created['id']}/start", headers=headers)
    assert conflict.status_code == 409 and conflict.json()["code"] == "VEHICLE_UNAVAILABLE"
    cancelled = client.post(
        f"/api/v1/maintenances/{created['id']}/cancel", headers=headers, json={"comment": "Reporté"}
    )
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
    assert client.get("/api/v1/maintenances", headers=auth(RoleName.DRIVER)).status_code == 403


def add_alert_sources(vehicle_id: int, type_id: int) -> None:
    with SessionLocal() as db:
        driver = Driver(
            first_name="Jean",
            last_name="Test",
            email="alert-driver@test.fr",
            license_number="ALERT001",
            license_category="B",
            license_expiry=date.today() - timedelta(days=1),
            status="active",
            site="Lyon",
        )
        document = Document(
            document_type="insurance",
            vehicle_id=vehicle_id,
            reference="ALERT-DOC",
            valid_from=date.today() - timedelta(days=300),
            expires_at=date.today() + timedelta(days=5),
            issuer="QA",
            file_path="/qa.pdf",
            mime_type="application/pdf",
            status="active",
        )
        db.add_all([driver, document])
        db.commit()


def test_alert_recalculation_idempotent_listing_and_transitions(client):
    headers = auth()
    item_vehicle = vehicle(client, headers)
    type_id = maintenance_type()
    client.post(
        "/api/v1/maintenances",
        headers=headers,
        json=maintenance_payload(
            item_vehicle["id"], type_id, planned_date=(date.today() - timedelta(days=1)).isoformat()
        ),
    )
    add_alert_sources(item_vehicle["id"], type_id)
    first = client.post("/api/v1/alerts/recalculate", headers=headers)
    assert first.status_code == 200 and first.json()["created"] == 3
    second = client.post("/api/v1/alerts/recalculate", headers=headers)
    assert second.status_code == 200 and second.json()["created"] == 0 and second.json()["updated"] == 3
    listed = client.get(
        "/api/v1/alerts", headers=headers, params={"status": "new", "search": "renouveler", "sort_by": "due_at"}
    )
    assert listed.status_code == 200 and listed.json()["total"] == 2
    alert = listed.json()["items"][0]
    acknowledged = client.post(f"/api/v1/alerts/{alert['id']}/acknowledge", headers=headers)
    assert acknowledged.status_code == 200 and acknowledged.json()["status"] == "acknowledged"
    resolved = client.post(f"/api/v1/alerts/{alert['id']}/resolve", headers=headers, json={"comment": "Traité"})
    assert resolved.status_code == 200 and resolved.json()["resolved_by_id"] is not None
    assert (
        client.post(f"/api/v1/alerts/{alert['id']}/resolve", headers=headers, json={"comment": "Encore"}).status_code
        == 409
    )


def test_alert_permissions_and_validation(client):
    assert client.get("/api/v1/alerts", headers=auth(RoleName.DRIVER)).status_code == 403
    assert client.get("/api/v1/alerts", headers=auth(), params={"severity": "invalid"}).status_code == 422
