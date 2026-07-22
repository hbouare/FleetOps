from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Alert, Assignment, Driver, Expense, FuelRecord, Incident, Vehicle, VehicleStatus
from app.schemas import (
    AssignmentCreate,
    AssignmentEnd,
    AssignmentUpdate,
    DriverCreate,
    DriverUpdate,
    VehicleCreate,
    VehicleUpdate,
)


def create_vehicle(db: Session, data: VehicleCreate) -> Vehicle:
    vehicle = Vehicle(**data.model_dump())
    db.add(vehicle)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail={"code": "VEHICLE_DUPLICATE", "message": "Immatriculation ou VIN déjà utilisé.", "details": {}},
        ) from exc
    db.refresh(vehicle)
    return vehicle


def update_vehicle(db: Session, vehicle: Vehicle, data: VehicleUpdate) -> Vehicle:
    for key, value in data.model_dump().items():
        setattr(vehicle, key, value)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail={"code": "VEHICLE_DUPLICATE", "message": "Immatriculation ou VIN déjà utilisé.", "details": {}},
        ) from exc
    db.refresh(vehicle)
    return vehicle


def archive_vehicle(db: Session, vehicle: Vehicle) -> None:
    vehicle.archived_at = datetime.now(UTC)
    db.commit()


def create_driver(db: Session, data: DriverCreate) -> Driver:
    driver = Driver(**data.model_dump())
    db.add(driver)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail={"code": "DRIVER_DUPLICATE", "message": "E-mail ou numéro de permis déjà utilisé.", "details": {}},
        ) from exc
    db.refresh(driver)
    return driver


def update_driver(db: Session, driver: Driver, data: DriverUpdate) -> Driver:
    for key, value in data.model_dump().items():
        setattr(driver, key, value)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail={"code": "DRIVER_DUPLICATE", "message": "E-mail ou numéro de permis déjà utilisé.", "details": {}},
        ) from exc
    db.refresh(driver)
    return driver


def archive_driver(db: Session, driver: Driver) -> None:
    active_assignment = db.scalar(
        select(Assignment.id).where(Assignment.driver_id == driver.id, Assignment.status == "active")
    )
    if active_assignment is not None:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "DRIVER_ASSIGNED",
                "message": "Le conducteur possède une affectation active.",
                "details": {"driver_id": driver.id},
            },
        )
    driver.status = "archived"
    db.commit()


def _assignment_resources(db: Session, vehicle_id: int, driver_id: int) -> tuple[Vehicle, Driver]:
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None or vehicle.archived_at is not None:
        raise HTTPException(
            status_code=404,
            detail={"code": "VEHICLE_NOT_FOUND", "message": "Véhicule introuvable.", "details": {}},
        )
    driver = db.get(Driver, driver_id)
    if driver is None or driver.status != "active":
        raise HTTPException(
            status_code=404,
            detail={"code": "DRIVER_NOT_ACTIVE", "message": "Conducteur actif introuvable.", "details": {}},
        )
    return vehicle, driver


def _ensure_assignment_available(
    db: Session, vehicle: Vehicle, driver: Driver, *, exclude_assignment_id: int | None = None
) -> None:
    query = select(Assignment).where(
        Assignment.status == "active",
        (Assignment.vehicle_id == vehicle.id) | (Assignment.driver_id == driver.id),
    )
    if exclude_assignment_id is not None:
        query = query.where(Assignment.id != exclude_assignment_id)
    conflict = db.scalar(query)
    if conflict is not None:
        resource = "vehicle" if conflict.vehicle_id == vehicle.id else "driver"
        raise HTTPException(
            status_code=409,
            detail={
                "code": "ASSIGNMENT_CONFLICT",
                "message": "Le véhicule ou le conducteur possède déjà une affectation active.",
                "details": {"resource": resource, "assignment_id": conflict.id},
            },
        )


def create_assignment(db: Session, data: AssignmentCreate) -> Assignment:
    vehicle, driver = _assignment_resources(db, data.vehicle_id, data.driver_id)
    _ensure_assignment_available(db, vehicle, driver)
    if vehicle.status != VehicleStatus.AVAILABLE:
        raise HTTPException(
            status_code=409,
            detail={"code": "VEHICLE_UNAVAILABLE", "message": "Le véhicule n'est pas disponible.", "details": {}},
        )
    if data.start_mileage < vehicle.current_mileage:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "INVALID_START_MILEAGE",
                "message": "Le kilométrage de départ ne peut pas diminuer.",
                "details": {"current_mileage": vehicle.current_mileage},
            },
        )
    assignment = Assignment(**data.model_dump(), status="active")
    vehicle.status = VehicleStatus.ASSIGNED
    vehicle.current_mileage = data.start_mileage
    db.add(assignment)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail={
                "code": "ASSIGNMENT_CONFLICT",
                "message": "Le véhicule ou le conducteur possède déjà une affectation active.",
                "details": {},
            },
        ) from exc
    db.refresh(assignment)
    return assignment


def update_assignment(db: Session, assignment: Assignment, data: AssignmentUpdate) -> Assignment:
    if assignment.status != "active":
        raise HTTPException(
            status_code=409,
            detail={"code": "ASSIGNMENT_ENDED", "message": "L'affectation est déjà terminée.", "details": {}},
        )
    vehicle, driver = _assignment_resources(db, data.vehicle_id, data.driver_id)
    _ensure_assignment_available(db, vehicle, driver, exclude_assignment_id=assignment.id)
    if data.start_mileage < vehicle.current_mileage:
        raise HTTPException(
            status_code=409,
            detail={"code": "INVALID_START_MILEAGE", "message": "Kilométrage de départ incohérent.", "details": {}},
        )
    old_vehicle = db.get(Vehicle, assignment.vehicle_id)
    if old_vehicle is not None and old_vehicle.id != vehicle.id:
        if vehicle.status != VehicleStatus.AVAILABLE:
            raise HTTPException(
                status_code=409,
                detail={"code": "VEHICLE_UNAVAILABLE", "message": "Le véhicule n'est pas disponible.", "details": {}},
            )
        old_vehicle.status = VehicleStatus.AVAILABLE
        vehicle.status = VehicleStatus.ASSIGNED
    vehicle.current_mileage = data.start_mileage
    for key, value in data.model_dump().items():
        setattr(assignment, key, value)
    db.commit()
    db.refresh(assignment)
    return assignment


def end_assignment(db: Session, assignment: Assignment, data: AssignmentEnd) -> Assignment:
    if assignment.status != "active":
        raise HTTPException(
            status_code=409,
            detail={"code": "ASSIGNMENT_ENDED", "message": "L'affectation est déjà terminée.", "details": {}},
        )
    # PostgreSQL returns ``timestamp without time zone`` values as naive
    # datetimes, whereas the API accepts ISO-8601 values carrying an offset.
    ended_at = data.ended_at
    if ended_at.tzinfo is not None:
        ended_at = ended_at.astimezone(UTC).replace(tzinfo=None)
    starts_at = assignment.starts_at
    if starts_at.tzinfo is not None:
        starts_at = starts_at.astimezone(UTC).replace(tzinfo=None)
    if ended_at < starts_at or data.return_mileage < assignment.start_mileage:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "INVALID_ASSIGNMENT_END",
                "message": "Dates ou kilométrages de retour incohérents.",
                "details": {},
            },
        )
    vehicle = db.get(Vehicle, assignment.vehicle_id)
    assignment.ended_at = ended_at
    assignment.return_mileage = data.return_mileage
    assignment.status = "ended"
    if data.comment is not None:
        assignment.comment = data.comment
    if vehicle is not None:
        vehicle.current_mileage = data.return_mileage
        vehicle.status = VehicleStatus.AVAILABLE
    db.commit()
    db.refresh(assignment)
    return assignment


def dashboard(db: Session) -> dict:
    counts = dict(
        db.execute(
            select(Vehicle.status, func.count()).where(Vehicle.archived_at.is_(None)).group_by(Vehicle.status)
        ).all()
    )
    month_start = datetime.now(UTC).date().replace(day=1)
    return {
        "total_vehicles": sum(counts.values()),
        "available": counts.get(VehicleStatus.AVAILABLE, 0),
        "assigned": counts.get(VehicleStatus.ASSIGNED, 0),
        "maintenance": counts.get(VehicleStatus.MAINTENANCE, 0),
        "immobilized": counts.get(VehicleStatus.IMMOBILIZED, 0),
        "critical_alerts": db.scalar(
            select(func.count(Alert.id)).where(Alert.severity == "critical", Alert.status.in_(["new", "acknowledged"]))
        )
        or 0,
        "open_incidents": db.scalar(
            select(func.count(Incident.id)).where(Incident.status.not_in(["resolved", "closed"]))
        )
        or 0,
        "month_cost": db.scalar(
            select(func.coalesce(func.sum(Expense.amount_incl_tax), 0)).where(Expense.expense_date >= month_start)
        )
        or 0,
        "month_fuel_liters": db.scalar(
            select(func.coalesce(func.sum(FuelRecord.liters), 0)).where(FuelRecord.filled_at >= month_start)
        )
        or 0,
        "status_distribution": {status.value: value for status, value in counts.items()},
    }
