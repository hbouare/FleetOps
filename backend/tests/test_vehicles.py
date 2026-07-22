from datetime import timedelta

from app.db.session import SessionLocal
from app.models import Role, RoleName, User
from app.security import create_token, hash_password


def auth_headers(role_name: RoleName = RoleName.MANAGER) -> dict[str, str]:
    with SessionLocal() as db:
        role = Role(name=role_name)
        user = User(
            email=f"{role_name.value}@test.fr",
            full_name="Vehicle Tester",
            password_hash=hash_password("FleetOps!2026"),
            role=role,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        token = create_token(str(user.id), "access", timedelta(minutes=5))
    return {"Authorization": f"Bearer {token}"}


def vehicle_payload(index: int, **changes) -> dict:
    payload = {
        "registration": f"QA-{index:03}-FR",
        "brand": "Renault",
        "model": f"Model {index}",
        "year": 2020 + index,
        "vin": f"VF1QATEST{index:08}",
        "vehicle_type": "utilitaire",
        "energy": "diesel",
        "current_mileage": index * 1000,
        "status": "available",
        "site": "Lyon",
    }
    payload.update(changes)
    return payload


def create_vehicle(client, headers: dict[str, str], index: int, **changes) -> dict:
    response = client.post("/api/v1/vehicles", headers=headers, json=vehicle_payload(index, **changes))
    assert response.status_code == 201
    return response.json()


def test_vehicle_list_supports_pagination_search_filters_and_sort(client):
    headers = auth_headers()
    create_vehicle(client, headers, 1, brand="Peugeot", site="Lyon", status="available", current_mileage=3000)
    create_vehicle(client, headers, 2, brand="Renault", site="Paris", status="maintenance", current_mileage=1000)
    create_vehicle(client, headers, 3, brand="Renault", site="Lyon", status="available", current_mileage=2000)

    sorted_response = client.get(
        "/api/v1/vehicles",
        headers=headers,
        params={"sort_by": "current_mileage", "sort_dir": "desc"},
    )
    assert [item["current_mileage"] for item in sorted_response.json()["items"]] == [3000, 2000, 1000]

    second_page = client.get("/api/v1/vehicles", headers=headers, params={"page": 2, "page_size": 2}).json()
    assert second_page["total"] == 3
    assert len(second_page["items"]) == 1

    response = client.get(
        "/api/v1/vehicles",
        headers=headers,
        params={
            "search": "Renault",
            "site": "lyon",
            "status": "available",
            "sort_by": "current_mileage",
            "sort_dir": "desc",
            "page": 1,
            "page_size": 1,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["page"] == 1
    assert body["page_size"] == 1
    assert [item["registration"] for item in body["items"]] == ["QA-003-FR"]


def test_vehicle_sort_parameters_are_allowlisted(client):
    response = client.get("/api/v1/vehicles", headers=auth_headers(), params={"sort_by": "password_hash"})

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_vehicle_crud_and_archive(client):
    headers = auth_headers()
    created = create_vehicle(client, headers, 10)

    read = client.get(f"/api/v1/vehicles/{created['id']}", headers=headers)
    assert read.status_code == 200
    assert read.json()["registration"] == "QA-010-FR"

    updated_payload = vehicle_payload(10, brand="Citroen", current_mileage=12500)
    updated = client.put(f"/api/v1/vehicles/{created['id']}", headers=headers, json=updated_payload)
    assert updated.status_code == 200
    assert updated.json()["brand"] == "Citroen"
    assert updated.json()["current_mileage"] == 12500

    archived = client.delete(f"/api/v1/vehicles/{created['id']}", headers=headers)
    assert archived.status_code == 204
    assert client.get(f"/api/v1/vehicles/{created['id']}", headers=headers).status_code == 404
    assert client.get("/api/v1/vehicles", headers=headers).json()["total"] == 0


def test_vehicle_duplicate_returns_conflict(client):
    headers = auth_headers()
    create_vehicle(client, headers, 20)

    response = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json=vehicle_payload(21, registration="QA-020-FR"),
    )

    assert response.status_code == 409
    assert response.json()["code"] == "VEHICLE_DUPLICATE"


def test_driver_cannot_access_vehicle_endpoints(client):
    response = client.get("/api/v1/vehicles", headers=auth_headers(RoleName.DRIVER))

    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
