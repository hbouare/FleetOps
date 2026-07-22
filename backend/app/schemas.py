from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.models import RoleName, VehicleStatus


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    full_name: str
    role: RoleName

    @field_validator("role", mode="before")
    @classmethod
    def role_name(cls, value):
        return value.name if hasattr(value, "name") else value


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class VehicleBase(BaseModel):
    registration: str = Field(min_length=2, max_length=30)
    brand: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=80)
    year: int = Field(ge=1950, le=2100)
    vin: str = Field(min_length=17, max_length=17)
    vehicle_type: str
    energy: str
    first_registration_date: date | None = None
    current_mileage: int = Field(ge=0)
    status: VehicleStatus = VehicleStatus.AVAILABLE
    acquisition_date: date | None = None
    acquisition_price: Decimal | None = Field(default=None, ge=0)
    site: str
    photo_url: str | None = None
    comment: str | None = None

    @field_validator("registration", "vin")
    @classmethod
    def uppercase(cls, value: str) -> str:
        return value.strip().upper()


class VehicleCreate(VehicleBase):
    pass


class VehicleUpdate(VehicleBase):
    pass


class VehicleOut(VehicleBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime


class Page(BaseModel):
    items: list[VehicleOut]
    total: int
    page: int
    page_size: int


class DashboardOut(BaseModel):
    total_vehicles: int
    available: int
    assigned: int
    maintenance: int
    immobilized: int
    critical_alerts: int
    open_incidents: int
    month_cost: Decimal
    month_fuel_liters: Decimal
    status_distribution: dict[str, int]


class ErrorOut(BaseModel):
    code: str
    message: str
    details: dict[str, object] = {}


class DriverBase(BaseModel):
    first_name: str = Field(min_length=1, max_length=80)
    last_name: str = Field(min_length=1, max_length=80)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=30)
    license_number: str = Field(min_length=1, max_length=80)
    license_category: str = Field(min_length=1, max_length=20)
    license_expiry: date
    status: str = Field(default="active", min_length=1, max_length=30)
    hire_date: date | None = None
    site: str = Field(min_length=1, max_length=100)
    comment: str | None = None

    @field_validator("first_name", "last_name", "license_number", "license_category", "site")
    @classmethod
    def strip_required(cls, value: str) -> str:
        return value.strip()

    @field_validator("license_number")
    @classmethod
    def uppercase_license(cls, value: str) -> str:
        return value.upper()


class DriverCreate(DriverBase):
    pass


class DriverUpdate(DriverBase):
    pass


class DriverOut(DriverBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime


class DriverPage(BaseModel):
    items: list[DriverOut]
    total: int
    page: int
    page_size: int


class AssignmentBase(BaseModel):
    vehicle_id: int = Field(gt=0)
    driver_id: int = Field(gt=0)
    starts_at: datetime
    planned_ends_at: datetime | None = None
    start_mileage: int = Field(ge=0)
    comment: str | None = None

    @model_validator(mode="after")
    def validate_dates(self):
        if self.planned_ends_at is not None and self.planned_ends_at < self.starts_at:
            raise ValueError("La fin planifiée doit être postérieure au début.")
        return self


class AssignmentCreate(AssignmentBase):
    pass


class AssignmentUpdate(AssignmentBase):
    pass


class AssignmentEnd(BaseModel):
    ended_at: datetime
    return_mileage: int = Field(ge=0)
    comment: str | None = None


class AssignmentOut(AssignmentBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    ended_at: datetime | None
    return_mileage: int | None
    status: str
    created_at: datetime
    updated_at: datetime


class AssignmentPage(BaseModel):
    items: list[AssignmentOut]
    total: int
    page: int
    page_size: int


MaintenanceStatus = Literal["planned", "in_progress", "completed", "cancelled"]


class MaintenanceCreate(BaseModel):
    vehicle_id: int = Field(gt=0)
    maintenance_type_id: int = Field(gt=0)
    planned_date: date | None = None
    planned_mileage: int | None = Field(default=None, ge=0)
    provider: str | None = Field(default=None, max_length=150)
    description: str = Field(min_length=1)
    comment: str | None = None

    @model_validator(mode="after")
    def require_schedule(self):
        if self.planned_date is None and self.planned_mileage is None:
            raise ValueError("Une date ou un kilométrage planifié est requis.")
        return self


class MaintenanceUpdate(MaintenanceCreate):
    pass


class MaintenanceComplete(BaseModel):
    completed_date: date
    intervention_mileage: int = Field(ge=0)
    cost: Decimal | None = Field(default=None, ge=0)
    invoice_reference: str | None = Field(default=None, max_length=100)
    comment: str | None = None


class MaintenanceCancel(BaseModel):
    comment: str = Field(min_length=1)


class MaintenanceTypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str


class MaintenanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    vehicle_id: int
    maintenance_type_id: int
    status: MaintenanceStatus
    planned_date: date | None
    completed_date: date | None
    planned_mileage: int | None
    intervention_mileage: int | None
    provider: str | None
    cost: Decimal | None
    invoice_reference: str | None
    description: str
    comment: str | None
    created_at: datetime
    updated_at: datetime


class MaintenancePage(BaseModel):
    items: list[MaintenanceOut]
    total: int
    page: int
    page_size: int


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    alert_type: str
    severity: Literal["warning", "critical"]
    title: str
    description: str
    resource_type: str
    resource_id: int
    detected_at: datetime
    due_at: datetime | None
    status: Literal["new", "acknowledged", "resolved"]
    resolved_by_id: int | None
    resolution_comment: str | None
    deduplication_key: str
    created_at: datetime
    updated_at: datetime


class AlertPage(BaseModel):
    items: list[AlertOut]
    total: int
    page: int
    page_size: int


class AlertResolve(BaseModel):
    comment: str = Field(min_length=1)


class AlertRecalculationOut(BaseModel):
    created: int
    updated: int
    resolved: int
