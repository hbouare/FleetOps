from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, or_, select

from app.core.config import settings
from app.dependencies import CurrentUser, DbDep, require_roles
from app.maintenance_alerts import recalculate_alerts
from app.models import Document, Driver, Expense, FuelRecord, Incident, MileageRecord, RoleName, Vehicle, VehicleStatus

protected = [Depends(require_roles(RoleName.ADMIN, RoleName.MANAGER))]
documents = APIRouter(prefix="/documents", tags=["documents"], dependencies=protected)
fuel = APIRouter(prefix="/fuel-records", tags=["fuel"], dependencies=protected)
incidents = APIRouter(prefix="/incidents", tags=["incidents"], dependencies=protected)
expenses = APIRouter(prefix="/expenses", tags=["expenses"], dependencies=protected)


def failure(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message, "details": {}})


def vehicle(db: DbDep, item_id: int) -> Vehicle:
    item = db.get(Vehicle, item_id)
    if item is None or item.archived_at is not None:
        raise failure(404, "VEHICLE_NOT_FOUND", "Véhicule introuvable.")
    return item


def driver(db: DbDep, item_id: int) -> Driver:
    item = db.get(Driver, item_id)
    if item is None or item.status == "archived":
        raise failure(404, "DRIVER_NOT_FOUND", "Conducteur introuvable.")
    return item


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    document_type: str
    vehicle_id: int | None
    driver_id: int | None
    reference: str | None
    valid_from: date
    expires_at: date | None
    issuer: str | None
    mime_type: str
    status: str
    comment: str | None


class DocumentUpdate(BaseModel):
    document_type: Literal["insurance", "registration", "inspection", "license", "other"]
    vehicle_id: int | None = None
    driver_id: int | None = None
    reference: str | None = Field(default=None, max_length=100)
    valid_from: date
    expires_at: date | None = None
    issuer: str | None = Field(default=None, max_length=150)
    status: Literal["active", "expired"]
    comment: str | None = None

    @model_validator(mode="after")
    def validate_owner_dates(self):
        if (self.vehicle_id is None) == (self.driver_id is None):
            raise ValueError("Un seul propriétaire est requis.")
        if self.expires_at and self.expires_at < self.valid_from:
            raise ValueError("Dates invalides.")
        return self


ALLOWED_FILES = {
    "application/pdf": (".pdf", b"%PDF"),
    "image/jpeg": (".jpg", b"\xff\xd8\xff"),
    "image/png": (".png", b"\x89PNG\r\n\x1a\n"),
}


def upload_root() -> Path:
    root = Path(settings.upload_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def store_upload(upload: UploadFile) -> tuple[str, str]:
    declared = upload.content_type or ""
    if declared not in ALLOWED_FILES:
        raise failure(422, "UNSUPPORTED_FILE_TYPE", "Type de fichier non autorisé.")
    data = upload.file.read(settings.upload_max_bytes + 1)
    if len(data) > settings.upload_max_bytes:
        raise failure(422, "FILE_TOO_LARGE", "Fichier trop volumineux.")
    extension, signature = ALLOWED_FILES[declared]
    if not data.startswith(signature):
        raise failure(422, "INVALID_FILE_CONTENT", "Le contenu du fichier est invalide.")
    path = (upload_root() / f"{uuid4().hex}{extension}").resolve()
    if path.parent != upload_root():
        raise failure(422, "INVALID_FILE_PATH", "Chemin de fichier invalide.")
    path.write_bytes(data)
    return str(path), declared


def confined_upload(path_value: str | None) -> Path | None:
    if not path_value:
        return None
    path = Path(path_value).resolve()
    if path.parent != upload_root():
        raise failure(404, "FILE_NOT_FOUND", "Fichier introuvable.")
    return path


def delete_upload(path_value: str | None) -> None:
    if not path_value:
        return
    path = Path(path_value).resolve()
    if path.parent == upload_root():
        path.unlink(missing_ok=True)


def upload_response(path_value: str | None, item_name: str) -> FileResponse:
    path = confined_upload(path_value)
    if path is None or not path.is_file():
        raise failure(404, "FILE_NOT_FOUND", "Fichier introuvable.")
    mime = next((kind for kind, (suffix, _) in ALLOWED_FILES.items() if suffix == path.suffix.lower()), None)
    if mime is None:
        raise failure(404, "FILE_NOT_FOUND", "Fichier introuvable.")
    return FileResponse(path, media_type=mime, filename=f"{item_name}{path.suffix}")


def replace_upload(db: DbDep, item, field: str, upload: UploadFile) -> None:
    old_path = getattr(item, field)
    new_path, _ = store_upload(upload)
    setattr(item, field, new_path)
    try:
        db.commit()
    except Exception:
        db.rollback()
        delete_upload(new_path)
        raise
    if old_path != new_path:
        delete_upload(old_path)


def clear_upload(db: DbDep, item, field: str) -> None:
    old_path = getattr(item, field)
    if old_path is None:
        raise failure(404, "FILE_NOT_FOUND", "Fichier introuvable.")
    setattr(item, field, None)
    db.commit()
    delete_upload(old_path)


def document_item(db: DbDep, item_id: int) -> Document:
    item = db.get(Document, item_id)
    if item is None or item.archived_at is not None:
        raise failure(404, "DOCUMENT_NOT_FOUND", "Document introuvable.")
    return item


@documents.get("", response_model=Page[DocumentOut])
def list_documents(
    db: DbDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: str | None = None,
    status: str | None = None,
    document_type: str | None = None,
    vehicle_id: int | None = None,
    driver_id: int | None = None,
    sort_by: Literal["expires_at", "valid_from", "created_at"] = "expires_at",
    sort_dir: Literal["asc", "desc"] = "asc",
) -> dict:
    query = select(Document).where(Document.archived_at.is_(None))
    count = select(func.count(Document.id)).where(Document.archived_at.is_(None))
    conditions = []
    if search:
        term = f"%{search}%"
        conditions.append(or_(Document.reference.ilike(term), Document.issuer.ilike(term)))
    if status:
        conditions.append(Document.status == status)
    if document_type:
        conditions.append(Document.document_type == document_type)
    if vehicle_id:
        conditions.append(Document.vehicle_id == vehicle_id)
    if driver_id:
        conditions.append(Document.driver_id == driver_id)
    for condition in conditions:
        query, count = query.where(condition), count.where(condition)
    column = {"expires_at": Document.expires_at, "valid_from": Document.valid_from, "created_at": Document.created_at}[
        sort_by
    ]
    order = column.desc() if sort_dir == "desc" else column.asc()
    return {
        "items": list(db.scalars(query.order_by(order, Document.id).offset((page - 1) * page_size).limit(page_size))),
        "total": db.scalar(count) or 0,
        "page": page,
        "page_size": page_size,
    }


@documents.post("", response_model=DocumentOut, status_code=201)
def create_document(
    db: DbDep,
    file: Annotated[UploadFile, File()],
    document_type: Annotated[str, Form()],
    valid_from: Annotated[date, Form()],
    vehicle_id: Annotated[int | None, Form()] = None,
    driver_id: Annotated[int | None, Form()] = None,
    expires_at: Annotated[date | None, Form()] = None,
    reference: Annotated[str | None, Form()] = None,
    issuer: Annotated[str | None, Form()] = None,
    comment: Annotated[str | None, Form()] = None,
) -> Document:
    metadata = DocumentUpdate(
        document_type=document_type,
        vehicle_id=vehicle_id,
        driver_id=driver_id,
        reference=reference,
        valid_from=valid_from,
        expires_at=expires_at,
        issuer=issuer,
        status="active",
        comment=comment,
    )
    if metadata.vehicle_id:
        vehicle(db, metadata.vehicle_id)
    if metadata.driver_id:
        driver(db, metadata.driver_id)
    path, mime = store_upload(file)
    item = Document(**metadata.model_dump(), file_path=path, mime_type=mime)
    db.add(item)
    try:
        db.commit()
    except Exception:
        db.rollback()
        Path(path).unlink(missing_ok=True)
        raise
    db.refresh(item)
    recalculate_alerts(db)
    return item


@documents.get("/{item_id}", response_model=DocumentOut)
def get_document(item_id: int, db: DbDep) -> Document:
    return document_item(db, item_id)


@documents.get("/{item_id}/download")
def download_document(item_id: int, db: DbDep) -> FileResponse:
    item = document_item(db, item_id)
    path = Path(item.file_path).resolve()
    if path.parent != upload_root() or not path.is_file():
        raise failure(404, "FILE_NOT_FOUND", "Fichier introuvable.")
    return FileResponse(path, media_type=item.mime_type, filename=f"document-{item.id}{path.suffix}")


@documents.put("/{item_id}", response_model=DocumentOut)
def update_document(item_id: int, data: DocumentUpdate, db: DbDep) -> Document:
    item = document_item(db, item_id)
    if data.vehicle_id:
        vehicle(db, data.vehicle_id)
    if data.driver_id:
        driver(db, data.driver_id)
    for key, value in data.model_dump().items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    recalculate_alerts(db)
    return item


@documents.delete("/{item_id}", status_code=204)
def archive_document(item_id: int, db: DbDep) -> None:
    item = document_item(db, item_id)
    item.archived_at = datetime.now(UTC)
    item.status = "archived"
    db.commit()
    recalculate_alerts(db)


class FuelIn(BaseModel):
    vehicle_id: int = Field(gt=0)
    driver_id: int | None = Field(default=None, gt=0)
    filled_at: datetime
    mileage: int = Field(ge=0)
    liters: Decimal = Field(gt=0)
    price_per_liter: Decimal = Field(ge=0)
    fuel_type: str = Field(min_length=1, max_length=30)
    station: str | None = Field(default=None, max_length=150)
    is_full: bool = True
    comment: str | None = None

    @model_validator(mode="after")
    def reject_future_date(self):
        now = datetime.now(UTC) if self.filled_at.tzinfo else datetime.now()
        if self.filled_at > now:
            raise ValueError("La date du plein ne peut pas être future.")
        return self


class FuelOut(FuelIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    total_cost: Decimal
    has_receipt: bool


def total(liters: Decimal, price: Decimal) -> Decimal:
    return (liters * price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def fuel_item(db: DbDep, item_id: int) -> FuelRecord:
    item = db.get(FuelRecord, item_id)
    if item is None or item.archived_at is not None:
        raise failure(404, "FUEL_RECORD_NOT_FOUND", "Plein introuvable.")
    return item


def save_fuel(db: DbDep, data: FuelIn, user: CurrentUser, item: FuelRecord | None = None) -> FuelRecord:
    car = vehicle(db, data.vehicle_id)
    if data.driver_id:
        driver(db, data.driver_id)
    if data.mileage < car.current_mileage:
        raise failure(409, "MILEAGE_REGRESSION", "Le kilométrage ne peut pas diminuer.")
    values = data.model_dump()
    values["total_cost"] = total(data.liters, data.price_per_liter)
    if item is None:
        item = FuelRecord(**values)
        db.add(item)
        db.flush()
    else:
        for key, value in values.items():
            setattr(item, key, value)
    car.current_mileage = data.mileage
    db.add(
        MileageRecord(
            vehicle_id=car.id, mileage=data.mileage, recorded_at=data.filled_at, user_id=user.id, source="fuel"
        )
    )
    expense = db.scalar(select(Expense).where(Expense.fuel_record_id == item.id))
    if expense is None:
        expense = Expense(
            vehicle_id=car.id,
            category="fuel",
            expense_date=data.filled_at.date(),
            amount_excl_tax=values["total_cost"],
            tax=Decimal("0"),
            amount_incl_tax=values["total_cost"],
            fuel_record_id=item.id,
        )
        db.add(expense)
    else:
        expense.vehicle_id, expense.expense_date = car.id, data.filled_at.date()
        expense.amount_excl_tax = expense.amount_incl_tax = values["total_cost"]
    db.commit()
    db.refresh(item)
    return item


@fuel.get("", response_model=Page[FuelOut])
def list_fuel(
    db: DbDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    vehicle_id: int | None = None,
    driver_id: int | None = None,
    search: str | None = None,
    sort_by: Literal["filled_at", "mileage", "total_cost"] = "filled_at",
    sort_dir: Literal["asc", "desc"] = "desc",
) -> dict:
    query = select(FuelRecord).where(FuelRecord.archived_at.is_(None))
    count = select(func.count(FuelRecord.id)).where(FuelRecord.archived_at.is_(None))
    conditions = []
    if vehicle_id:
        conditions.append(FuelRecord.vehicle_id == vehicle_id)
    if driver_id:
        conditions.append(FuelRecord.driver_id == driver_id)
    if search:
        conditions.append(FuelRecord.station.ilike(f"%{search}%"))
    for condition in conditions:
        query, count = query.where(condition), count.where(condition)
    column = {"filled_at": FuelRecord.filled_at, "mileage": FuelRecord.mileage, "total_cost": FuelRecord.total_cost}[
        sort_by
    ]
    order = column.desc() if sort_dir == "desc" else column.asc()
    return {
        "items": list(db.scalars(query.order_by(order, FuelRecord.id).offset((page - 1) * page_size).limit(page_size))),
        "total": db.scalar(count) or 0,
        "page": page,
        "page_size": page_size,
    }


@fuel.post("", response_model=FuelOut, status_code=201)
def create_fuel(data: FuelIn, db: DbDep, user: CurrentUser) -> FuelRecord:
    return save_fuel(db, data, user)


@fuel.get("/{item_id}", response_model=FuelOut)
def get_fuel(item_id: int, db: DbDep) -> FuelRecord:
    return fuel_item(db, item_id)


@fuel.put("/{item_id}", response_model=FuelOut)
def update_fuel(item_id: int, data: FuelIn, db: DbDep, user: CurrentUser) -> FuelRecord:
    return save_fuel(db, data, user, fuel_item(db, item_id))


@fuel.post("/{item_id}/receipt", status_code=204)
def upload_fuel_receipt(item_id: int, db: DbDep, file: Annotated[UploadFile, File()]) -> None:
    replace_upload(db, fuel_item(db, item_id), "receipt_path", file)


@fuel.get("/{item_id}/receipt")
def download_fuel_receipt(item_id: int, db: DbDep) -> FileResponse:
    item = fuel_item(db, item_id)
    return upload_response(item.receipt_path, f"fuel-receipt-{item.id}")


@fuel.delete("/{item_id}/receipt", status_code=204)
def delete_fuel_receipt(item_id: int, db: DbDep) -> None:
    clear_upload(db, fuel_item(db, item_id), "receipt_path")


class IncidentIn(BaseModel):
    vehicle_id: int = Field(gt=0)
    driver_id: int | None = Field(default=None, gt=0)
    occurred_at: datetime
    category: str = Field(min_length=1, max_length=50)
    severity: Literal["low", "medium", "high", "critical"]
    description: str = Field(min_length=1)
    location: str | None = None
    estimated_cost: Decimal | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def reject_future_date(self):
        now = datetime.now(UTC) if self.occurred_at.tzinfo else datetime.now()
        if self.occurred_at > now:
            raise ValueError("La date de l'incident ne peut pas être future.")
        return self


class IncidentOut(IncidentIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: str
    actual_cost: Decimal | None
    resolution_comment: str | None
    resolved_by_id: int | None
    resolved_at: datetime | None
    has_attachment: bool


def incident_item(db: DbDep, item_id: int) -> Incident:
    item = db.get(Incident, item_id)
    if item is None:
        raise failure(404, "INCIDENT_NOT_FOUND", "Incident introuvable.")
    return item


@incidents.get("", response_model=Page[IncidentOut])
def list_incidents(
    db: DbDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    status: str | None = None,
    severity: str | None = None,
    vehicle_id: int | None = None,
    search: Annotated[str | None, Query(max_length=200)] = None,
    sort_by: Literal["occurred_at", "severity", "status"] = "occurred_at",
    sort_dir: Literal["asc", "desc"] = "desc",
) -> dict:
    query, count = select(Incident), select(func.count(Incident.id))
    conditions = []
    if status:
        conditions.append(Incident.status == status)
    if severity:
        conditions.append(Incident.severity == severity)
    if vehicle_id:
        conditions.append(Incident.vehicle_id == vehicle_id)
    if search:
        conditions.append(Incident.description.ilike(f"%{search}%"))
    for condition in conditions:
        query, count = query.where(condition), count.where(condition)
    column = {"occurred_at": Incident.occurred_at, "severity": Incident.severity, "status": Incident.status}[sort_by]
    order = column.desc() if sort_dir == "desc" else column.asc()
    return {
        "items": list(db.scalars(query.order_by(order, Incident.id).offset((page - 1) * page_size).limit(page_size))),
        "total": db.scalar(count) or 0,
        "page": page,
        "page_size": page_size,
    }


@incidents.post("", response_model=IncidentOut, status_code=201)
def create_incident(data: IncidentIn, db: DbDep) -> Incident:
    car = vehicle(db, data.vehicle_id)
    if data.driver_id:
        driver(db, data.driver_id)
    item = Incident(**data.model_dump(), status="reported")
    db.add(item)
    if data.severity == "critical" and car.status == VehicleStatus.AVAILABLE:
        car.status = VehicleStatus.IMMOBILIZED
    db.commit()
    db.refresh(item)
    return item


@incidents.get("/{item_id}", response_model=IncidentOut)
def get_incident(item_id: int, db: DbDep) -> Incident:
    return incident_item(db, item_id)


@incidents.put("/{item_id}", response_model=IncidentOut)
def update_incident(item_id: int, data: IncidentIn, db: DbDep) -> Incident:
    item = incident_item(db, item_id)
    if item.status in {"resolved", "closed"}:
        raise failure(409, "INCIDENT_NOT_EDITABLE", "Incident non modifiable.")
    vehicle(db, data.vehicle_id)
    for key, value in data.model_dump().items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@incidents.post("/{item_id}/investigate", response_model=IncidentOut)
def investigate(item_id: int, db: DbDep) -> Incident:
    item = incident_item(db, item_id)
    if item.status != "reported":
        raise failure(409, "INVALID_INCIDENT_TRANSITION", "Transition invalide.")
    item.status = "investigating"
    db.commit()
    db.refresh(item)
    return item


class IncidentResolution(BaseModel):
    comment: str = Field(min_length=1)
    actual_cost: Decimal | None = Field(default=None, ge=0)


@incidents.post("/{item_id}/resolve", response_model=IncidentOut)
def resolve_incident(item_id: int, data: IncidentResolution, db: DbDep, user: CurrentUser) -> Incident:
    item = incident_item(db, item_id)
    if item.status not in {"reported", "investigating"}:
        raise failure(409, "INVALID_INCIDENT_TRANSITION", "Transition invalide.")
    item.status, item.resolution_comment, item.actual_cost, item.resolved_by_id, item.resolved_at = (
        "resolved",
        data.comment,
        data.actual_cost,
        user.id,
        datetime.now(UTC),
    )
    if data.actual_cost is not None:
        expense = db.scalar(select(Expense).where(Expense.incident_id == item.id))
        if expense is None:
            expense = Expense(
                vehicle_id=item.vehicle_id,
                category="incident",
                expense_date=date.today(),
                amount_excl_tax=data.actual_cost,
                tax=Decimal("0"),
                amount_incl_tax=data.actual_cost,
                incident_id=item.id,
            )
            db.add(expense)
        else:
            expense.vehicle_id = item.vehicle_id
            expense.expense_date = date.today()
            expense.amount_excl_tax = data.actual_cost
            expense.tax = Decimal("0")
            expense.amount_incl_tax = data.actual_cost
            expense.voided_at = None
    car = vehicle(db, item.vehicle_id)
    other = db.scalar(
        select(Incident.id).where(
            Incident.vehicle_id == car.id,
            Incident.id != item.id,
            Incident.severity == "critical",
            Incident.status.in_(["reported", "investigating"]),
        )
    )
    if car.status == VehicleStatus.IMMOBILIZED and other is None:
        car.status = VehicleStatus.AVAILABLE
    db.commit()
    db.refresh(item)
    return item


@incidents.post("/{item_id}/close", response_model=IncidentOut)
def close_incident(item_id: int, db: DbDep) -> Incident:
    item = incident_item(db, item_id)
    if item.status != "resolved":
        raise failure(409, "INVALID_INCIDENT_TRANSITION", "Transition invalide.")
    item.status = "closed"
    db.commit()
    db.refresh(item)
    return item


@incidents.post("/{item_id}/reopen", response_model=IncidentOut)
def reopen_incident(item_id: int, db: DbDep) -> Incident:
    item = incident_item(db, item_id)
    if item.status not in {"resolved", "closed"}:
        raise failure(409, "INVALID_INCIDENT_TRANSITION", "Transition invalide.")
    item.status, item.resolved_at, item.resolved_by_id = "investigating", None, None
    car = vehicle(db, item.vehicle_id)
    if item.severity == "critical" and car.status == VehicleStatus.AVAILABLE:
        car.status = VehicleStatus.IMMOBILIZED
    db.commit()
    db.refresh(item)
    return item


@incidents.post("/{item_id}/attachment", status_code=204)
def upload_incident_attachment(item_id: int, db: DbDep, file: Annotated[UploadFile, File()]) -> None:
    replace_upload(db, incident_item(db, item_id), "attachment_path", file)


@incidents.get("/{item_id}/attachment")
def download_incident_attachment(item_id: int, db: DbDep) -> FileResponse:
    item = incident_item(db, item_id)
    return upload_response(item.attachment_path, f"incident-attachment-{item.id}")


@incidents.delete("/{item_id}/attachment", status_code=204)
def delete_incident_attachment(item_id: int, db: DbDep) -> None:
    clear_upload(db, incident_item(db, item_id), "attachment_path")


class ExpenseIn(BaseModel):
    vehicle_id: int = Field(gt=0)
    category: str = Field(min_length=1, max_length=50)
    expense_date: date
    amount_excl_tax: Decimal = Field(ge=0)
    tax: Decimal = Field(ge=0)
    supplier: str | None = None
    reference: str | None = None
    comment: str | None = None

    @model_validator(mode="after")
    def reject_future_date(self):
        if self.expense_date > date.today():
            raise ValueError("La date de la dépense ne peut pas être future.")
        return self


class ExpenseOut(ExpenseIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    amount_incl_tax: Decimal
    fuel_record_id: int | None
    incident_id: int | None
    maintenance_record_id: int | None
    voided_at: datetime | None
    has_attachment: bool


def expense_item(db: DbDep, item_id: int) -> Expense:
    item = db.get(Expense, item_id)
    if item is None:
        raise failure(404, "EXPENSE_NOT_FOUND", "Dépense introuvable.")
    return item


@expenses.get("", response_model=Page[ExpenseOut])
def list_expenses(
    db: DbDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    category: str | None = None,
    vehicle_id: int | None = None,
    search: Annotated[str | None, Query(max_length=200)] = None,
    include_voided: bool = False,
    sort_by: Literal["expense_date", "amount_incl_tax", "created_at"] = "expense_date",
    sort_dir: Literal["asc", "desc"] = "desc",
) -> dict:
    query, count = select(Expense), select(func.count(Expense.id))
    conditions = []
    if not include_voided:
        conditions.append(Expense.voided_at.is_(None))
    if category:
        conditions.append(Expense.category == category)
    if vehicle_id:
        conditions.append(Expense.vehicle_id == vehicle_id)
    if search:
        conditions.append(or_(Expense.supplier.ilike(f"%{search}%"), Expense.reference.ilike(f"%{search}%")))
    for condition in conditions:
        query, count = query.where(condition), count.where(condition)
    column = {
        "expense_date": Expense.expense_date,
        "amount_incl_tax": Expense.amount_incl_tax,
        "created_at": Expense.created_at,
    }[sort_by]
    order = column.desc() if sort_dir == "desc" else column.asc()
    return {
        "items": list(db.scalars(query.order_by(order, Expense.id).offset((page - 1) * page_size).limit(page_size))),
        "total": db.scalar(count) or 0,
        "page": page,
        "page_size": page_size,
    }


def save_expense(db: DbDep, data: ExpenseIn, item: Expense | None = None) -> Expense:
    vehicle(db, data.vehicle_id)
    values = data.model_dump()
    values["amount_excl_tax"] = data.amount_excl_tax.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    values["tax"] = data.tax.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    values["amount_incl_tax"] = values["amount_excl_tax"] + values["tax"]
    if item is None:
        item = Expense(**values)
        db.add(item)
    else:
        if item.fuel_record_id or item.incident_id or item.maintenance_record_id:
            raise failure(409, "LINKED_EXPENSE", "Dépense liée non modifiable.")
        for key, value in values.items():
            setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@expenses.post("", response_model=ExpenseOut, status_code=201)
def create_expense(data: ExpenseIn, db: DbDep) -> Expense:
    return save_expense(db, data)


@expenses.get("/{item_id}", response_model=ExpenseOut)
def get_expense(item_id: int, db: DbDep) -> Expense:
    return expense_item(db, item_id)


@expenses.put("/{item_id}", response_model=ExpenseOut)
def update_expense(item_id: int, data: ExpenseIn, db: DbDep) -> Expense:
    return save_expense(db, data, expense_item(db, item_id))


@expenses.post("/{item_id}/void", response_model=ExpenseOut)
def void_expense(item_id: int, db: DbDep) -> Expense:
    item = expense_item(db, item_id)
    if item.voided_at is not None:
        raise failure(409, "EXPENSE_ALREADY_VOIDED", "Dépense déjà annulée.")
    item.voided_at = datetime.now(UTC)
    db.commit()
    db.refresh(item)
    return item


@expenses.post("/{item_id}/attachment", status_code=204)
def upload_expense_attachment(item_id: int, db: DbDep, file: Annotated[UploadFile, File()]) -> None:
    replace_upload(db, expense_item(db, item_id), "attachment_path", file)


@expenses.get("/{item_id}/attachment")
def download_expense_attachment(item_id: int, db: DbDep) -> FileResponse:
    item = expense_item(db, item_id)
    return upload_response(item.attachment_path, f"expense-attachment-{item.id}")


@expenses.delete("/{item_id}/attachment", status_code=204)
def delete_expense_attachment(item_id: int, db: DbDep) -> None:
    clear_upload(db, expense_item(db, item_id), "attachment_path")
