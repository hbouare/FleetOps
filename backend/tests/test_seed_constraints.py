from decimal import Decimal

from sqlalchemy import func, select

from app.db.seed import seed
from app.db.session import SessionLocal
from app.models import Alert, Document, Driver, Expense, FuelRecord, Incident, MaintenanceType, Role, User, Vehicle


def counts() -> tuple[int, ...]:
    with SessionLocal() as db:
        return tuple(
            db.scalar(select(func.count(model.id))) or 0
            for model in (Role, User, MaintenanceType, Driver, Vehicle, FuelRecord, Expense, Incident, Alert, Document)
        )


def test_seed_is_idempotent_and_complete():
    seed()
    first_counts = counts()
    seed()

    assert counts() == first_counts
    assert first_counts == (3, 2, 5, 12, 20, 10, 10, 1, 0, 1)


def test_seed_migrates_legacy_driver_email_without_duplicate_license():
    seed()
    with SessionLocal() as db:
        driver = db.scalar(select(Driver).where(Driver.license_number == "PERMIS0001"))
        assert driver is not None
        driver.email = "driver1@fleetops.local"
        db.commit()

    seed()

    with SessionLocal() as db:
        drivers = db.scalars(select(Driver).where(Driver.license_number == "PERMIS0001")).all()
        assert len(drivers) == 1
        assert drivers[0].email == "driver1@fleetops.fr"


def test_seed_adopts_legacy_fuel_record_without_duplicate():
    seed()
    with SessionLocal() as db:
        record = db.scalar(select(FuelRecord).where(FuelRecord.comment == "SEED-FUEL-001"))
        assert record is not None
        record_id = record.id
        record.comment = None
        record.total_cost = Decimal("83.00")
        db.commit()

    seed()

    with SessionLocal() as db:
        records = db.scalars(select(FuelRecord).where(FuelRecord.vehicle_id == 1)).all()
        adopted = next(record for record in records if record.id == record_id)
        assert len(records) == 1
        assert adopted.comment == "SEED-FUEL-001"
        assert adopted.total_cost == Decimal("84.63")
