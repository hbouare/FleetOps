from datetime import timedelta

from app.db.session import SessionLocal
from app.models import Role, RoleName, User
from app.security import create_token, hash_password


def headers(role_name: RoleName = RoleName.MANAGER) -> dict[str, str]:
    with SessionLocal() as db:
        role = Role(name=role_name)
        user = User(
            email=f"{role_name.value}@modules.test",
            full_name="Module Tester",
            password_hash=hash_password("FleetOps!2026"),
            role=role,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        token = create_token(str(user.id), "access", timedelta(minutes=5))
    return {"Authorization": f"Bearer {token}"}


def driver_payload(index: int, **changes) -> dict:
    payload = {
        "first_name": f"First{index}",
        "last_name": f"Last{index}",
        "email": f"driver{index}@test.fr",
        "license_number": f"TEST{index:04}",
        "license_category": "B",
        "license_expiry": "2035-01-01",
        "status": "active",
        "site": "Lyon",
    }
    payload.update(changes)
    return payload


def vehicle_payload(index: int) -> dict:
    return {
        "registration": f"AS-{index:03}-FR",
        "brand": "Renault",
        "model": "Master",
        "year": 2024,
        "vin": f"VF1ASSIGN{index:08}",
        "vehicle_type": "utilitaire",
        "energy": "diesel",
        "current_mileage": 1000,
        "status": "available",
        "site": "Lyon",
    }


def create_driver(client, auth: dict[str, str], index: int, **changes) -> dict:
    response = client.post("/api/v1/drivers", headers=auth, json=driver_payload(index, **changes))
    assert response.status_code == 201
    return response.json()


def create_vehicle(client, auth: dict[str, str], index: int) -> dict:
    response = client.post("/api/v1/vehicles", headers=auth, json=vehicle_payload(index))
    assert response.status_code == 201
    return response.json()


def assignment_payload(vehicle_id: int, driver_id: int, **changes) -> dict:
    payload = {
        "vehicle_id": vehicle_id,
        "driver_id": driver_id,
        "starts_at": "2030-01-01T08:00:00",
        "planned_ends_at": "2030-01-02T08:00:00",
        "start_mileage": 1000,
        "comment": "Mission",
    }
    payload.update(changes)
    return payload


def test_driver_crud_list_filters_sort_and_archive(client):
    auth = headers()
    first = create_driver(client, auth, 1, last_name="Zulu", site="Paris")
    create_driver(client, auth, 2, last_name="Alpha", status="inactive")

    listed = client.get(
        "/api/v1/drivers",
        headers=auth,
        params={"search": "Alpha", "status": "inactive", "site": "lyon", "sort_by": "last_name"},
    )
    assert listed.status_code == 200
    assert [item["last_name"] for item in listed.json()["items"]] == ["Alpha"]

    updated_data = driver_payload(1, last_name="Updated", site="Grenoble")
    updated = client.put(f"/api/v1/drivers/{first['id']}", headers=auth, json=updated_data)
    assert updated.status_code == 200
    assert updated.json()["last_name"] == "Updated"

    assert client.delete(f"/api/v1/drivers/{first['id']}", headers=auth).status_code == 204
    assert client.get(f"/api/v1/drivers/{first['id']}", headers=auth).status_code == 404


def test_driver_duplicate_and_permissions(client):
    auth = headers()
    create_driver(client, auth, 1)
    duplicate = client.post("/api/v1/drivers", headers=auth, json=driver_payload(2, email="driver1@test.fr"))
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "DRIVER_DUPLICATE"

    forbidden = client.get("/api/v1/drivers", headers=headers(RoleName.DRIVER))
    assert forbidden.status_code == 403


def test_assignment_lifecycle_updates_vehicle_and_supports_listing(client):
    auth = headers()
    driver = create_driver(client, auth, 1)
    vehicle = create_vehicle(client, auth, 1)

    created = client.post("/api/v1/assignments", headers=auth, json=assignment_payload(vehicle["id"], driver["id"]))
    assert created.status_code == 201
    assignment = created.json()
    assert assignment["status"] == "active"
    assert client.get(f"/api/v1/vehicles/{vehicle['id']}", headers=auth).json()["status"] == "assigned"

    updated_payload = assignment_payload(
        vehicle["id"], driver["id"], planned_ends_at="2030-01-03T08:00:00", comment="Mission prolongée"
    )
    updated = client.put(f"/api/v1/assignments/{assignment['id']}", headers=auth, json=updated_payload)
    assert updated.status_code == 200
    assert updated.json()["comment"] == "Mission prolongée"

    listed = client.get(
        "/api/v1/assignments",
        headers=auth,
        params={"search": vehicle["registration"], "status": "active", "driver_id": driver["id"]},
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    ended = client.post(
        f"/api/v1/assignments/{assignment['id']}/end",
        headers=auth,
        json={"ended_at": "2030-01-02T09:00:00", "return_mileage": 1500},
    )
    assert ended.status_code == 200
    assert ended.json()["status"] == "ended"
    vehicle_after = client.get(f"/api/v1/vehicles/{vehicle['id']}", headers=auth).json()
    assert vehicle_after["status"] == "available"
    assert vehicle_after["current_mileage"] == 1500


def test_end_assignment_accepts_timezone_aware_datetime(client):
    auth = headers()
    driver = create_driver(client, auth, 1)
    vehicle = create_vehicle(client, auth, 1)
    created = client.post(
        "/api/v1/assignments", headers=auth, json=assignment_payload(vehicle["id"], driver["id"])
    ).json()

    ended = client.post(
        f"/api/v1/assignments/{created['id']}/end",
        headers=auth,
        json={"ended_at": "2030-01-02T10:00:00+01:00", "return_mileage": 1500},
    )

    assert ended.status_code == 200
    assert ended.json()["status"] == "ended"


def test_assignment_rejects_double_vehicle_and_driver_and_blocks_driver_archive(client):
    auth = headers()
    driver1, driver2 = create_driver(client, auth, 1), create_driver(client, auth, 2)
    vehicle1, vehicle2 = create_vehicle(client, auth, 1), create_vehicle(client, auth, 2)
    created = client.post("/api/v1/assignments", headers=auth, json=assignment_payload(vehicle1["id"], driver1["id"]))
    assert created.status_code == 201

    same_vehicle = client.post(
        "/api/v1/assignments", headers=auth, json=assignment_payload(vehicle1["id"], driver2["id"])
    )
    same_driver = client.post(
        "/api/v1/assignments", headers=auth, json=assignment_payload(vehicle2["id"], driver1["id"])
    )
    assert same_vehicle.status_code == same_driver.status_code == 409
    assert same_vehicle.json()["code"] == same_driver.json()["code"] == "ASSIGNMENT_CONFLICT"
    assert client.delete(f"/api/v1/drivers/{driver1['id']}", headers=auth).status_code == 409


def test_assignment_validates_resources_dates_mileage_and_state(client):
    auth = headers()
    driver = create_driver(client, auth, 1)
    vehicle = create_vehicle(client, auth, 1)

    invalid_dates = client.post(
        "/api/v1/assignments",
        headers=auth,
        json=assignment_payload(vehicle["id"], driver["id"], planned_ends_at="2029-12-31T08:00:00"),
    )
    assert invalid_dates.status_code == 422

    invalid_mileage = client.post(
        "/api/v1/assignments",
        headers=auth,
        json=assignment_payload(vehicle["id"], driver["id"], start_mileage=999),
    )
    assert invalid_mileage.status_code == 409
    assert invalid_mileage.json()["code"] == "INVALID_START_MILEAGE"

    missing = client.post("/api/v1/assignments", headers=auth, json=assignment_payload(999, driver["id"]))
    assert missing.status_code == 404


def test_assignment_rejects_invalid_or_repeated_end_and_driver_permission(client):
    auth = headers()
    driver = create_driver(client, auth, 1)
    vehicle = create_vehicle(client, auth, 1)
    assignment = client.post(
        "/api/v1/assignments", headers=auth, json=assignment_payload(vehicle["id"], driver["id"])
    ).json()

    invalid = client.post(
        f"/api/v1/assignments/{assignment['id']}/end",
        headers=auth,
        json={"ended_at": "2029-12-01T08:00:00", "return_mileage": 900},
    )
    assert invalid.status_code == 409

    valid_payload = {"ended_at": "2030-01-02T08:00:00", "return_mileage": 1200}
    assert (
        client.post(f"/api/v1/assignments/{assignment['id']}/end", headers=auth, json=valid_payload).status_code == 200
    )
    repeated = client.post(f"/api/v1/assignments/{assignment['id']}/end", headers=auth, json=valid_payload)
    assert repeated.status_code == 409
    assert repeated.json()["code"] == "ASSIGNMENT_ENDED"

    assert client.get("/api/v1/assignments", headers=headers(RoleName.DRIVER)).status_code == 403
