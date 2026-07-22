import os
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Expense, FuelRecord, Incident, Role, RoleName, User
from app.security import create_token, hash_password


def auth(role_name: RoleName = RoleName.MANAGER) -> dict[str, str]:
    with SessionLocal() as db:
        role = Role(name=role_name)
        user = User(
            email=f"{role_name.value}@phase6.test",
            full_name="Phase Six",
            password_hash=hash_password("FleetOps!2026"),
            role=role,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        token = create_token(str(user.id), "access", timedelta(minutes=5))
    return {"Authorization": f"Bearer {token}"}


def vehicle(client, headers, index=1):
    payload = {
        "registration": f"OR-{index:03}-FR",
        "brand": "Renault",
        "model": "Master",
        "year": 2024,
        "vin": f"VF1OPERAT{index:08}",
        "vehicle_type": "utilitaire",
        "energy": "diesel",
        "current_mileage": 1000,
        "status": "available",
        "site": "Lyon",
    }
    response = client.post("/api/v1/vehicles", headers=headers, json=payload)
    assert response.status_code == 201
    return response.json()


def local_upload_dir() -> Path:
    path = Path(f"test-uploads-{os.getpid()}").resolve()
    path.mkdir(exist_ok=True)
    for item in path.iterdir():
        item.unlink()
    return path


def remove_upload_dir(path: Path) -> None:
    for item in path.iterdir():
        item.unlink()
    path.rmdir()


def test_document_secure_upload_download_update_archive(client):
    headers = auth()
    car = vehicle(client, headers)
    tmp_path = local_upload_dir()
    previous_root = settings.upload_root
    settings.upload_root = str(tmp_path)
    try:
        form = {
            "document_type": "insurance",
            "valid_from": date.today().isoformat(),
            "expires_at": (date.today() + timedelta(days=5)).isoformat(),
            "vehicle_id": str(car["id"]),
        }
        created = client.post(
            "/api/v1/documents",
            headers=headers,
            data=form,
            files={"file": ("../../evil.pdf", b"%PDF-1.4 qa", "application/pdf")},
        )
        assert created.status_code == 201
        item = created.json()
        assert len(list(tmp_path.iterdir())) == 1 and list(tmp_path.iterdir())[0].name != "evil.pdf"
        download = client.get(f"/api/v1/documents/{item['id']}/download", headers=headers)
        assert download.status_code == 200 and download.content.startswith(b"%PDF")
        metadata = {**form, "vehicle_id": car["id"], "status": "active"}
        assert client.put(f"/api/v1/documents/{item['id']}", headers=headers, json=metadata).status_code == 200
        assert client.delete(f"/api/v1/documents/{item['id']}", headers=headers).status_code == 204
        assert client.get(f"/api/v1/documents/{item['id']}", headers=headers).status_code == 404
    finally:
        settings.upload_root = previous_root
        remove_upload_dir(tmp_path)


def test_document_rejects_mime_content_size_and_permissions(client):
    headers = auth()
    car = vehicle(client, headers)
    tmp_path = local_upload_dir()
    previous_root, previous_size = settings.upload_root, settings.upload_max_bytes
    settings.upload_root, settings.upload_max_bytes = str(tmp_path), 8
    form = {"document_type": "insurance", "valid_from": date.today().isoformat(), "vehicle_id": str(car["id"])}
    try:
        assert (
            client.post(
                "/api/v1/documents",
                headers=headers,
                data=form,
                files={"file": ("x.exe", b"MZ", "application/octet-stream")},
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/documents",
                headers=headers,
                data=form,
                files={"file": ("x.pdf", b"not pdf", "application/pdf")},
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/documents",
                headers=headers,
                data=form,
                files={"file": ("x.pdf", b"%PDF-too-large", "application/pdf")},
            ).status_code
            == 422
        )
        assert client.get("/api/v1/documents", headers=auth(RoleName.DRIVER)).status_code == 403
    finally:
        settings.upload_root, settings.upload_max_bytes = previous_root, previous_size
        remove_upload_dir(tmp_path)


def test_operational_attachments_upload_download_replace_delete_and_cleanup(client):
    headers = auth()
    car = vehicle(client, headers, 91)
    fuel_response = client.post(
        "/api/v1/fuel-records",
        headers=headers,
        json={
            "vehicle_id": car["id"],
            "filled_at": datetime.now().isoformat(),
            "mileage": 1200,
            "liters": "20",
            "price_per_liter": "1.8",
            "fuel_type": "diesel",
        },
    )
    incident_response = client.post(
        "/api/v1/incidents",
        headers=headers,
        json={
            "vehicle_id": car["id"],
            "occurred_at": datetime.now().isoformat(),
            "category": "collision",
            "severity": "low",
            "description": "Test attachment",
        },
    )
    expense_response = client.post(
        "/api/v1/expenses",
        headers=headers,
        json={
            "vehicle_id": car["id"],
            "category": "other",
            "expense_date": date.today().isoformat(),
            "amount_excl_tax": "10",
            "tax": "2",
        },
    )
    assert fuel_response.status_code == incident_response.status_code == expense_response.status_code == 201
    resources = [
        ("fuel-records", fuel_response.json()["id"], "receipt", FuelRecord, "receipt_path"),
        ("incidents", incident_response.json()["id"], "attachment", Incident, "attachment_path"),
        ("expenses", expense_response.json()["id"], "attachment", Expense, "attachment_path"),
    ]
    tmp_path = local_upload_dir()
    previous_root = settings.upload_root
    settings.upload_root = str(tmp_path)
    try:
        for resource, item_id, endpoint, model, field in resources:
            url = f"/api/v1/{resource}/{item_id}/{endpoint}"
            uploaded = client.post(
                url,
                headers=headers,
                files={"file": ("../../client-name.pdf", b"%PDF-1.4 first", "application/pdf")},
            )
            assert uploaded.status_code == 204
            assert (
                client.get(f"/api/v1/{resource}/{item_id}", headers=headers).json()[
                    "has_receipt" if resource == "fuel-records" else "has_attachment"
                ]
                is True
            )
            first_file = next(tmp_path.iterdir())
            assert first_file.name != "client-name.pdf"
            assert client.get(url, headers=headers).content == b"%PDF-1.4 first"
            replaced = client.post(
                url,
                headers=headers,
                files={"file": ("replacement.png", b"\x89PNG\r\n\x1a\nsecond", "image/png")},
            )
            assert replaced.status_code == 204
            stored_files = list(tmp_path.iterdir())
            assert len(stored_files) == 1 and stored_files[0] != first_file and not first_file.exists()
            download = client.get(url, headers=headers)
            assert download.status_code == 200 and download.headers["content-type"].startswith("image/png")
            with SessionLocal() as db:
                stored_path = getattr(db.get(model, item_id), field)
                assert Path(stored_path).parent == tmp_path
            assert client.delete(url, headers=headers).status_code == 204
            assert (
                client.get(f"/api/v1/{resource}/{item_id}", headers=headers).json()[
                    "has_receipt" if resource == "fuel-records" else "has_attachment"
                ]
                is False
            )
            assert client.get(url, headers=headers).status_code == 404
            assert not list(tmp_path.iterdir())
            with SessionLocal() as db:
                assert getattr(db.get(model, item_id), field) is None
    finally:
        settings.upload_root = previous_root
        remove_upload_dir(tmp_path)


def test_operational_attachments_reject_invalid_files_size_and_permissions(client):
    headers = auth()
    car = vehicle(client, headers, 92)
    created = client.post(
        "/api/v1/expenses",
        headers=headers,
        json={
            "vehicle_id": car["id"],
            "category": "other",
            "expense_date": date.today().isoformat(),
            "amount_excl_tax": "10",
            "tax": "2",
        },
    )
    url = f"/api/v1/expenses/{created.json()['id']}/attachment"
    tmp_path = local_upload_dir()
    previous_root, previous_size = settings.upload_root, settings.upload_max_bytes
    settings.upload_root, settings.upload_max_bytes = str(tmp_path), 12
    try:
        unsupported = client.post(url, headers=headers, files={"file": ("x.exe", b"MZ", "application/octet-stream")})
        spoofed = client.post(url, headers=headers, files={"file": ("x.pdf", b"not-pdf", "application/pdf")})
        oversized = client.post(url, headers=headers, files={"file": ("x.pdf", b"%PDF-123456789", "application/pdf")})
        assert unsupported.status_code == spoofed.status_code == oversized.status_code == 422
        assert client.post(url, files={"file": ("x.pdf", b"%PDF", "application/pdf")}).status_code == 401
        driver_headers = auth(RoleName.DRIVER)
        assert (
            client.post(url, headers=driver_headers, files={"file": ("x.pdf", b"%PDF", "application/pdf")}).status_code
            == 403
        )
        assert not list(tmp_path.iterdir())
    finally:
        settings.upload_root, settings.upload_max_bytes = previous_root, previous_size
        remove_upload_dir(tmp_path)


def test_fuel_decimal_mileage_vehicle_and_expense_link(client):
    headers = auth()
    car = vehicle(client, headers)
    payload = {
        "vehicle_id": car["id"],
        "filled_at": datetime.now().isoformat(),
        "mileage": 1200,
        "liters": "10.005",
        "price_per_liter": "1.999",
        "fuel_type": "diesel",
        "station": "QA",
    }
    created = client.post("/api/v1/fuel-records", headers=headers, json=payload)
    assert created.status_code == 201 and Decimal(created.json()["total_cost"]) == Decimal("20.00")
    assert client.get(f"/api/v1/vehicles/{car['id']}", headers=headers).json()["current_mileage"] == 1200
    with SessionLocal() as db:
        expense = db.query(Expense).filter(Expense.fuel_record_id == created.json()["id"]).one()
        assert expense.amount_incl_tax == Decimal("20.00")
    payload["mileage"] = 1199
    regression = client.post("/api/v1/fuel-records", headers=headers, json=payload)
    assert regression.status_code == 409 and regression.json()["code"] == "MILEAGE_REGRESSION"
    assert client.get("/api/v1/fuel-records", headers=headers, params={"search": "QA"}).status_code == 200


def test_incident_cycle_immobilization_expense_and_reopen(client):
    headers = auth()
    car = vehicle(client, headers)
    payload = {
        "vehicle_id": car["id"],
        "occurred_at": datetime.now().isoformat(),
        "category": "damage",
        "severity": "critical",
        "description": "Collision",
    }
    created = client.post("/api/v1/incidents", headers=headers, json=payload)
    assert created.status_code == 201
    item = created.json()
    assert client.get(f"/api/v1/vehicles/{car['id']}", headers=headers).json()["status"] == "immobilized"
    assert client.post(f"/api/v1/incidents/{item['id']}/investigate", headers=headers).status_code == 200
    resolved = client.post(
        f"/api/v1/incidents/{item['id']}/resolve", headers=headers, json={"comment": "Réparé", "actual_cost": "250.00"}
    )
    assert resolved.status_code == 200 and resolved.json()["resolved_by_id"] is not None
    with SessionLocal() as db:
        assert db.query(Expense).filter(Expense.incident_id == item["id"]).one().amount_incl_tax == Decimal("250.00")
    assert client.post(f"/api/v1/incidents/{item['id']}/close", headers=headers).status_code == 200
    assert client.post(f"/api/v1/incidents/{item['id']}/reopen", headers=headers).status_code == 200
    assert client.get(f"/api/v1/vehicles/{car['id']}", headers=headers).json()["status"] == "immobilized"


def test_manual_expense_calculation_update_void_and_rbac(client):
    headers = auth()
    car = vehicle(client, headers)
    payload = {
        "vehicle_id": car["id"],
        "category": "toll",
        "expense_date": date.today().isoformat(),
        "amount_excl_tax": "10.005",
        "tax": "2.004",
        "supplier": "QA",
    }
    created = client.post("/api/v1/expenses", headers=headers, json=payload)
    assert created.status_code == 201 and Decimal(created.json()["amount_incl_tax"]) == Decimal("12.01")
    payload["tax"] = "3.00"
    assert Decimal(
        client.put(f"/api/v1/expenses/{created.json()['id']}", headers=headers, json=payload).json()["amount_incl_tax"]
    ) == Decimal("13.01")
    assert client.post(f"/api/v1/expenses/{created.json()['id']}/void", headers=headers).status_code == 200
    assert client.post(f"/api/v1/expenses/{created.json()['id']}/void", headers=headers).status_code == 409
    assert client.get("/api/v1/expenses", headers=auth(RoleName.DRIVER)).status_code == 403
