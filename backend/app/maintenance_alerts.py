from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select

from app.dependencies import CurrentUser, DbDep, require_roles
from app.models import (
    Alert,
    Assignment,
    Document,
    Driver,
    MaintenanceRecord,
    MaintenanceType,
    RoleName,
    Vehicle,
    VehicleStatus,
)
from app.schemas import (
    AlertOut,
    AlertPage,
    AlertRecalculationOut,
    AlertResolve,
    MaintenanceCancel,
    MaintenanceComplete,
    MaintenanceCreate,
    MaintenanceOut,
    MaintenancePage,
    MaintenanceTypeOut,
    MaintenanceUpdate,
)

permissions = [Depends(require_roles(RoleName.ADMIN, RoleName.MANAGER))]
maintenances = APIRouter(prefix="/maintenances", tags=["maintenances"], dependencies=permissions)
alerts = APIRouter(prefix="/alerts", tags=["alerts"], dependencies=permissions)


def api_error(status: int, code: str, message: str, **details) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message, "details": details})


def maintenance_or_404(db: DbDep, item_id: int) -> MaintenanceRecord:
    item = db.get(MaintenanceRecord, item_id)
    if item is None:
        raise api_error(404, "MAINTENANCE_NOT_FOUND", "Entretien introuvable.")
    return item


def vehicle_or_404(db: DbDep, item_id: int) -> Vehicle:
    item = db.get(Vehicle, item_id)
    if item is None or item.archived_at is not None:
        raise api_error(404, "VEHICLE_NOT_FOUND", "Véhicule introuvable.")
    return item


@maintenances.get("/types", response_model=list[MaintenanceTypeOut])
def list_types(db: DbDep) -> list[MaintenanceType]:
    return list(db.scalars(select(MaintenanceType).order_by(MaintenanceType.name)))


@maintenances.get("", response_model=MaintenancePage)
def list_maintenances(
    db: DbDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str | None, Query(max_length=100)] = None,
    status: Annotated[Literal["planned", "in_progress", "completed", "cancelled"] | None, Query()] = None,
    vehicle_id: Annotated[int | None, Query(gt=0)] = None,
    maintenance_type_id: Annotated[int | None, Query(gt=0)] = None,
    sort_by: Annotated[Literal["planned_date", "status", "cost", "created_at"], Query()] = "planned_date",
    sort_dir: Annotated[Literal["asc", "desc"], Query()] = "asc",
) -> dict:
    query = select(MaintenanceRecord).join(Vehicle).join(MaintenanceType)
    count = select(func.count(MaintenanceRecord.id)).join(Vehicle).join(MaintenanceType)
    conditions = []
    if search:
        term = f"%{search}%"
        conditions.append(
            or_(
                Vehicle.registration.ilike(term),
                MaintenanceType.name.ilike(term),
                MaintenanceRecord.provider.ilike(term),
                MaintenanceRecord.description.ilike(term),
            )
        )
    if status:
        conditions.append(MaintenanceRecord.status == status)
    if vehicle_id:
        conditions.append(MaintenanceRecord.vehicle_id == vehicle_id)
    if maintenance_type_id:
        conditions.append(MaintenanceRecord.maintenance_type_id == maintenance_type_id)
    for condition in conditions:
        query, count = query.where(condition), count.where(condition)
    columns = {
        "planned_date": MaintenanceRecord.planned_date,
        "status": MaintenanceRecord.status,
        "cost": MaintenanceRecord.cost,
        "created_at": MaintenanceRecord.created_at,
    }
    column = columns[sort_by]
    order = column.desc() if sort_dir == "desc" else column.asc()
    return {
        "items": db.scalars(
            query.order_by(order, MaintenanceRecord.id).offset((page - 1) * page_size).limit(page_size)
        ).all(),
        "total": db.scalar(count) or 0,
        "page": page,
        "page_size": page_size,
    }


@maintenances.post("", response_model=MaintenanceOut, status_code=201)
def create_maintenance(data: MaintenanceCreate, db: DbDep) -> MaintenanceRecord:
    vehicle_or_404(db, data.vehicle_id)
    if db.get(MaintenanceType, data.maintenance_type_id) is None:
        raise api_error(404, "MAINTENANCE_TYPE_NOT_FOUND", "Type d'entretien introuvable.")
    item = MaintenanceRecord(**data.model_dump(), status="planned")
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@maintenances.get("/{item_id}", response_model=MaintenanceOut)
def read_maintenance(item_id: int, db: DbDep) -> MaintenanceRecord:
    return maintenance_or_404(db, item_id)


@maintenances.put("/{item_id}", response_model=MaintenanceOut)
def update_maintenance(item_id: int, data: MaintenanceUpdate, db: DbDep) -> MaintenanceRecord:
    item = maintenance_or_404(db, item_id)
    if item.status != "planned":
        raise api_error(409, "MAINTENANCE_NOT_EDITABLE", "Seul un entretien planifié peut être modifié.")
    vehicle_or_404(db, data.vehicle_id)
    if db.get(MaintenanceType, data.maintenance_type_id) is None:
        raise api_error(404, "MAINTENANCE_TYPE_NOT_FOUND", "Type d'entretien introuvable.")
    for key, value in data.model_dump().items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@maintenances.post("/{item_id}/start", response_model=MaintenanceOut)
def start_maintenance(item_id: int, db: DbDep) -> MaintenanceRecord:
    item = maintenance_or_404(db, item_id)
    if item.status != "planned":
        raise api_error(409, "INVALID_MAINTENANCE_TRANSITION", "L'entretien ne peut pas être démarré.")
    vehicle = vehicle_or_404(db, item.vehicle_id)
    assigned = db.scalar(
        select(Assignment.id).where(Assignment.vehicle_id == vehicle.id, Assignment.status == "active")
    )
    if assigned is not None or vehicle.status != VehicleStatus.AVAILABLE:
        raise api_error(409, "VEHICLE_UNAVAILABLE", "Le véhicule n'est pas disponible.")
    item.status = "in_progress"
    vehicle.status = VehicleStatus.MAINTENANCE
    db.commit()
    db.refresh(item)
    return item


@maintenances.post("/{item_id}/complete", response_model=MaintenanceOut)
def complete_maintenance(item_id: int, data: MaintenanceComplete, db: DbDep) -> MaintenanceRecord:
    item = maintenance_or_404(db, item_id)
    if item.status != "in_progress":
        raise api_error(409, "INVALID_MAINTENANCE_TRANSITION", "L'entretien n'est pas en cours.")
    vehicle = vehicle_or_404(db, item.vehicle_id)
    if item.planned_date and data.completed_date < item.planned_date:
        raise api_error(409, "INVALID_COMPLETION_DATE", "Date de fin incohérente.")
    if data.intervention_mileage < vehicle.current_mileage:
        raise api_error(409, "INVALID_INTERVENTION_MILEAGE", "Le kilométrage ne peut pas diminuer.")
    for key, value in data.model_dump().items():
        if value is not None:
            setattr(item, key, value)
    item.status = "completed"
    vehicle.current_mileage = data.intervention_mileage
    vehicle.status = VehicleStatus.AVAILABLE
    db.commit()
    db.refresh(item)
    return item


@maintenances.post("/{item_id}/cancel", response_model=MaintenanceOut)
def cancel_maintenance(item_id: int, data: MaintenanceCancel, db: DbDep) -> MaintenanceRecord:
    item = maintenance_or_404(db, item_id)
    if item.status not in {"planned", "in_progress"}:
        raise api_error(409, "INVALID_MAINTENANCE_TRANSITION", "L'entretien ne peut pas être annulé.")
    if item.status == "in_progress":
        vehicle_or_404(db, item.vehicle_id).status = VehicleStatus.AVAILABLE
    item.status, item.comment = "cancelled", data.comment
    db.commit()
    db.refresh(item)
    return item


def alert_or_404(db: DbDep, item_id: int) -> Alert:
    item = db.get(Alert, item_id)
    if item is None:
        raise api_error(404, "ALERT_NOT_FOUND", "Alerte introuvable.")
    return item


@alerts.get("", response_model=AlertPage)
def list_alerts(
    db: DbDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str | None, Query(max_length=100)] = None,
    status: Annotated[Literal["new", "acknowledged", "resolved"] | None, Query()] = None,
    severity: Annotated[Literal["warning", "critical"] | None, Query()] = None,
    alert_type: Annotated[str | None, Query(max_length=60)] = None,
    sort_by: Annotated[Literal["detected_at", "due_at", "severity", "status"], Query()] = "detected_at",
    sort_dir: Annotated[Literal["asc", "desc"], Query()] = "desc",
) -> dict:
    query, count = select(Alert), select(func.count(Alert.id))
    conditions = []
    if search:
        term = f"%{search}%"
        conditions.append(or_(Alert.title.ilike(term), Alert.description.ilike(term)))
    if status:
        conditions.append(Alert.status == status)
    if severity:
        conditions.append(Alert.severity == severity)
    if alert_type:
        conditions.append(Alert.alert_type == alert_type)
    for condition in conditions:
        query, count = query.where(condition), count.where(condition)
    columns = {
        "detected_at": Alert.detected_at,
        "due_at": Alert.due_at,
        "severity": Alert.severity,
        "status": Alert.status,
    }
    column = columns[sort_by]
    order = column.desc() if sort_dir == "desc" else column.asc()
    return {
        "items": db.scalars(query.order_by(order, Alert.id).offset((page - 1) * page_size).limit(page_size)).all(),
        "total": db.scalar(count) or 0,
        "page": page,
        "page_size": page_size,
    }


@alerts.post("/recalculate", response_model=AlertRecalculationOut)
def recalculate_alerts(db: DbDep) -> dict[str, int]:
    today, now, threshold = date.today(), datetime.now(UTC), date.today() + timedelta(days=30)
    candidates = {}
    for driver in db.scalars(select(Driver).where(Driver.status == "active", Driver.license_expiry <= threshold)):
        candidates[f"driver_license:{driver.id}"] = (
            "driver_license",
            "Permis à renouveler",
            f"Le permis de {driver.first_name} {driver.last_name} arrive à échéance.",
            "driver",
            driver.id,
            driver.license_expiry,
        )
    for document in db.scalars(
        select(Document).where(
            Document.archived_at.is_(None), Document.expires_at.is_not(None), Document.expires_at <= threshold
        )
    ):
        candidates[f"document_expiry:{document.id}"] = (
            "document_expiry",
            "Document à renouveler",
            "Un document arrive à échéance.",
            "document",
            document.id,
            document.expires_at,
        )
    for maintenance in db.scalars(select(MaintenanceRecord).where(MaintenanceRecord.status == "planned")):
        vehicle = db.get(Vehicle, maintenance.vehicle_id)
        due_date = maintenance.planned_date
        due_mileage = (
            maintenance.planned_mileage is not None
            and vehicle is not None
            and maintenance.planned_mileage <= vehicle.current_mileage + 1000
        )
        if (due_date is None or due_date > threshold) and not due_mileage:
            continue
        candidates[f"maintenance_due:{maintenance.id}"] = (
            "maintenance_due",
            "Entretien à prévoir",
            "Un entretien planifié est proche ou dépassé.",
            "maintenance",
            maintenance.id,
            due_date or today,
        )
    active = {
        item.deduplication_key: item
        for item in db.scalars(select(Alert).where(Alert.status.in_(["new", "acknowledged"])))
    }
    created = updated = resolved = 0
    for key, (kind, title, description, resource_type, resource_id, due_date) in candidates.items():
        due_at = datetime.combine(due_date, time.max, tzinfo=UTC)
        severity = "critical" if due_date < today else "warning"
        item = active.pop(key, None)
        if item is None:
            db.add(
                Alert(
                    alert_type=kind,
                    severity=severity,
                    title=title,
                    description=description,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    detected_at=now,
                    due_at=due_at,
                    status="new",
                    deduplication_key=key,
                )
            )
            created += 1
        else:
            item.severity, item.due_at, updated = severity, due_at, updated + 1
    for item in active.values():
        item.status, item.resolution_comment, resolved = (
            "resolved",
            "Résolue automatiquement lors du recalcul.",
            resolved + 1,
        )
    db.commit()
    return {"created": created, "updated": updated, "resolved": resolved}


@alerts.get("/{item_id}", response_model=AlertOut)
def read_alert(item_id: int, db: DbDep) -> Alert:
    return alert_or_404(db, item_id)


@alerts.post("/{item_id}/acknowledge", response_model=AlertOut)
def acknowledge_alert(item_id: int, db: DbDep) -> Alert:
    item = alert_or_404(db, item_id)
    if item.status != "new":
        raise api_error(409, "INVALID_ALERT_TRANSITION", "Seule une nouvelle alerte peut être acquittée.")
    item.status = "acknowledged"
    db.commit()
    db.refresh(item)
    return item


@alerts.post("/{item_id}/resolve", response_model=AlertOut)
def resolve_alert(item_id: int, data: AlertResolve, db: DbDep, user: CurrentUser) -> Alert:
    item = alert_or_404(db, item_id)
    if item.status not in {"new", "acknowledged"}:
        raise api_error(409, "INVALID_ALERT_TRANSITION", "L'alerte est déjà résolue.")
    item.status, item.resolved_by_id, item.resolution_comment = "resolved", user.id, data.comment
    db.commit()
    db.refresh(item)
    return item
