from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import (
    Document,
    Driver,
    Expense,
    FuelRecord,
    Incident,
    MaintenanceType,
    Role,
    RoleName,
    User,
    Vehicle,
    VehicleStatus,
)
from app.security import hash_password

BRANDS = [
    ("Renault", "Master", "diesel"),
    ("Peugeot", "Expert", "diesel"),
    ("Ford", "Transit", "diesel"),
    ("Volkswagen", "ID. Buzz", "electric"),
    ("Mercedes", "Sprinter", "diesel"),
]
MAINTENANCE_TYPES = ["Vidange", "Révision", "Pneumatiques", "Contrôle technique", "Réparation"]
DEMO_PASSWORD = "FleetOps!2026"


def seed() -> None:
    with SessionLocal() as db:
        roles: dict[RoleName, Role] = {}
        for name in RoleName:
            role = db.scalar(select(Role).where(Role.name == name))
            if role is None:
                role = Role(name=name)
                db.add(role)
                db.flush()
            roles[name] = role

        if settings.app_env == "production":
            db.commit()
            return

        for email, full_name, role_name in [
            ("admin@fleetops.fr", "Sofia Martin", RoleName.ADMIN),
            ("manager@fleetops.fr", "Nicolas Bernard", RoleName.MANAGER),
        ]:
            user = db.scalar(select(User).where(User.email == email))
            legacy_email = email.replace("@fleetops.fr", "@fleetops.local")
            if user is None:
                user = db.scalar(select(User).where(User.email == legacy_email))
                if user is not None:
                    user.email = email
            if user is None:
                db.add(
                    User(
                        email=email,
                        full_name=full_name,
                        password_hash=hash_password(DEMO_PASSWORD),
                        role=roles[role_name],
                    )
                )

        for name in MAINTENANCE_TYPES:
            if db.scalar(select(MaintenanceType).where(MaintenanceType.name == name)) is None:
                db.add(MaintenanceType(name=name))

        drivers: list[Driver] = []
        for index in range(1, 13):
            email = f"driver{index}@fleetops.fr"
            license_number = f"PERMIS{index:04}"
            driver = db.scalar(select(Driver).where(Driver.email == email))
            if driver is None:
                driver = db.scalar(select(Driver).where(Driver.license_number == license_number))
                if driver is not None:
                    driver.email = email
            if driver is None:
                driver = Driver(
                    first_name=f"Prénom{index}",
                    last_name=f"Conducteur{index}",
                    email=email,
                    license_number=license_number,
                    license_category="B",
                    license_expiry=date.today() + timedelta(days=20 + index * 30),
                    status="active",
                    site="Lyon",
                )
                db.add(driver)
            drivers.append(driver)

        vehicles: list[Vehicle] = []
        statuses = list(VehicleStatus)
        for index in range(1, 21):
            registration = f"GF-{100 + index}-OP"
            vehicle = db.scalar(select(Vehicle).where(Vehicle.registration == registration))
            if vehicle is None:
                brand, model, energy = BRANDS[(index - 1) % len(BRANDS)]
                vehicle = Vehicle(
                    registration=registration,
                    brand=brand,
                    model=model,
                    year=2020 + index % 6,
                    vin=f"VF1FLEETOP{index:07}",
                    vehicle_type="utilitaire",
                    energy=energy,
                    current_mileage=18000 + index * 4270,
                    status=statuses[(index - 1) % 4],
                    acquisition_date=date(2021 + index % 4, 1 + (index % 11), 1),
                    acquisition_price=Decimal("32500.00") + index * 450,
                    site="Lyon" if index % 2 else "Grenoble",
                )
                db.add(vehicle)
                db.flush()
            vehicles.append(vehicle)

        now = datetime.now(UTC)
        for index, vehicle in enumerate(vehicles[:10], 1):
            expense_reference = f"SEED-FUEL-{index:03}"
            fuel_record = db.scalar(select(FuelRecord).where(FuelRecord.comment == expense_reference))
            liters, price = Decimal("45.5") + index, Decimal("1.82")
            fuel_total = (liters * price).quantize(Decimal("0.01"))
            if fuel_record is None:
                # Adopt the exact record created by the legacy seed instead of
                # duplicating it merely because the immutable seed key was
                # introduced later.
                fuel_record = db.scalar(
                    select(FuelRecord).where(
                        FuelRecord.vehicle_id == vehicle.id,
                        FuelRecord.mileage == vehicle.current_mileage,
                        FuelRecord.liters == liters,
                        FuelRecord.price_per_liter == price,
                        FuelRecord.station == "TotalEnergies",
                        FuelRecord.comment.is_(None),
                    )
                )
                if fuel_record is None:
                    fuel_record = FuelRecord(
                        vehicle_id=vehicle.id,
                        filled_at=now - timedelta(days=index),
                        mileage=vehicle.current_mileage,
                        liters=liters,
                        total_cost=fuel_total,
                        price_per_liter=price,
                        fuel_type=vehicle.energy,
                        station="TotalEnergies",
                        is_full=True,
                    )
                    db.add(fuel_record)
                    db.flush()
                fuel_record.comment = expense_reference
                fuel_record.total_cost = fuel_total
            expense = db.scalar(select(Expense).where(Expense.reference == expense_reference))
            if expense is None:
                expense = Expense(
                    vehicle_id=vehicle.id,
                    category="fuel",
                    expense_date=date.today() - timedelta(days=index),
                    amount_excl_tax=fuel_total,
                    tax=Decimal("0"),
                    amount_incl_tax=fuel_total,
                    supplier="TotalEnergies",
                    reference=expense_reference,
                )
                db.add(expense)
            expense.fuel_record_id = fuel_record.id

        incident_description = "Rayure latérale constatée au retour."
        if db.scalar(select(Incident.id).where(Incident.description == incident_description)) is None:
            db.add(
                Incident(
                    vehicle_id=vehicles[2].id,
                    occurred_at=now - timedelta(days=2),
                    category="damage",
                    severity="medium",
                    description=incident_description,
                    status="reported",
                )
            )

        document_reference = "SEED-INSURANCE-001"
        if db.scalar(select(Document.id).where(Document.reference == document_reference)) is None:
            db.add(
                Document(
                    document_type="insurance",
                    vehicle_id=vehicles[0].id,
                    reference=document_reference,
                    valid_from=date.today() - timedelta(days=356),
                    expires_at=date.today() + timedelta(days=9),
                    issuer="FleetOps Assurance",
                    file_path="/demo/insurance.pdf",
                    mime_type="application/pdf",
                    status="active",
                )
            )
        db.commit()


if __name__ == "__main__":
    seed()
