from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class RoleName(StrEnum):
    ADMIN = "admin"
    MANAGER = "manager"
    DRIVER = "driver"


class VehicleStatus(StrEnum):
    AVAILABLE = "available"
    ASSIGNED = "assigned"
    MAINTENANCE = "maintenance"
    IMMOBILIZED = "immobilized"
    OUT_OF_SERVICE = "out_of_service"
    SOLD = "sold"


class Role(Base):
    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[RoleName] = mapped_column(Enum(RoleName), unique=True)


class User(TimestampMixin, Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), index=True)
    full_name: Mapped[str] = mapped_column(String(150))
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"))
    role: Mapped[Role] = relationship()
    token_version: Mapped[int] = mapped_column(Integer, default=0)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=True)
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class OrganizationSettings(TimestampMixin, Base):
    __tablename__ = "organization_settings"
    __table_args__ = (
        CheckConstraint("id = 1"),
        CheckConstraint("alert_horizon_days BETWEEN 1 AND 365"),
        CheckConstraint("default_tax_rate BETWEEN 0 AND 100"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_name: Mapped[str] = mapped_column(String(150), default="FleetOps")
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    timezone: Mapped[str] = mapped_column(String(80), default="Europe/Paris")
    alert_horizon_days: Mapped[int] = mapped_column(Integer, default=30)
    default_tax_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("20.00"))
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))


class Vehicle(TimestampMixin, Base):
    __tablename__ = "vehicles"
    __table_args__ = (CheckConstraint("current_mileage >= 0"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    registration: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    brand: Mapped[str] = mapped_column(String(80))
    model: Mapped[str] = mapped_column(String(80))
    year: Mapped[int]
    vin: Mapped[str] = mapped_column(String(17), unique=True, index=True)
    vehicle_type: Mapped[str] = mapped_column(String(50))
    energy: Mapped[str] = mapped_column(String(30))
    first_registration_date: Mapped[date | None] = mapped_column(Date)
    current_mileage: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[VehicleStatus] = mapped_column(Enum(VehicleStatus), default=VehicleStatus.AVAILABLE, index=True)
    acquisition_date: Mapped[date | None] = mapped_column(Date)
    acquisition_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    site: Mapped[str] = mapped_column(String(100))
    photo_url: Mapped[str | None] = mapped_column(String(500))
    comment: Mapped[str | None] = mapped_column(Text)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Driver(TimestampMixin, Base):
    __tablename__ = "drivers"
    id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str] = mapped_column(String(80))
    last_name: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    phone: Mapped[str | None] = mapped_column(String(30))
    license_number: Mapped[str] = mapped_column(String(80), unique=True)
    license_category: Mapped[str] = mapped_column(String(20))
    license_expiry: Mapped[date]
    status: Mapped[str] = mapped_column(String(30), default="active")
    hire_date: Mapped[date | None]
    site: Mapped[str] = mapped_column(String(100))
    comment: Mapped[str | None] = mapped_column(Text)


class Assignment(TimestampMixin, Base):
    __tablename__ = "vehicle_assignments"
    __table_args__ = (
        CheckConstraint("start_mileage >= 0"),
        CheckConstraint("return_mileage IS NULL OR return_mileage >= start_mileage"),
        CheckConstraint("planned_ends_at IS NULL OR planned_ends_at >= starts_at"),
        CheckConstraint("ended_at IS NULL OR ended_at >= starts_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"), index=True)
    starts_at: Mapped[datetime]
    planned_ends_at: Mapped[datetime | None]
    ended_at: Mapped[datetime | None]
    start_mileage: Mapped[int]
    return_mileage: Mapped[int | None]
    status: Mapped[str] = mapped_column(String(30), index=True)
    comment: Mapped[str | None] = mapped_column(Text)


class MileageRecord(TimestampMixin, Base):
    __tablename__ = "mileage_records"
    __table_args__ = (CheckConstraint("mileage >= 0"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    mileage: Mapped[int]
    recorded_at: Mapped[datetime]
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    source: Mapped[str] = mapped_column(String(30))
    comment: Mapped[str | None] = mapped_column(Text)


class MaintenanceType(Base):
    __tablename__ = "maintenance_types"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)


class MaintenanceRecord(TimestampMixin, Base):
    __tablename__ = "maintenance_records"
    __table_args__ = (
        CheckConstraint("status IN ('planned', 'in_progress', 'completed', 'cancelled')"),
        CheckConstraint("planned_mileage IS NULL OR planned_mileage >= 0"),
        CheckConstraint("intervention_mileage IS NULL OR intervention_mileage >= 0"),
        CheckConstraint("cost IS NULL OR cost >= 0"),
        CheckConstraint("planned_date IS NOT NULL OR planned_mileage IS NOT NULL"),
        CheckConstraint("completed_date IS NULL OR planned_date IS NULL OR completed_date >= planned_date"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    maintenance_type_id: Mapped[int] = mapped_column(ForeignKey("maintenance_types.id"))
    status: Mapped[str] = mapped_column(String(30), index=True)
    planned_date: Mapped[date | None]
    completed_date: Mapped[date | None]
    planned_mileage: Mapped[int | None]
    intervention_mileage: Mapped[int | None]
    provider: Mapped[str | None] = mapped_column(String(150))
    cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    invoice_reference: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text)
    comment: Mapped[str | None] = mapped_column(Text)


class Document(TimestampMixin, Base):
    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint("(vehicle_id IS NULL) <> (driver_id IS NULL)"),
        CheckConstraint("expires_at IS NULL OR expires_at >= valid_from"),
        CheckConstraint("status IN ('active', 'expired', 'archived')"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    document_type: Mapped[str] = mapped_column(String(50))
    vehicle_id: Mapped[int | None] = mapped_column(ForeignKey("vehicles.id"))
    driver_id: Mapped[int | None] = mapped_column(ForeignKey("drivers.id"))
    reference: Mapped[str | None] = mapped_column(String(100))
    valid_from: Mapped[date]
    expires_at: Mapped[date | None]
    issuer: Mapped[str | None] = mapped_column(String(150))
    file_path: Mapped[str] = mapped_column(String(500))
    mime_type: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(30))
    comment: Mapped[str | None] = mapped_column(Text)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class FuelRecord(TimestampMixin, Base):
    __tablename__ = "fuel_records"
    __table_args__ = (
        CheckConstraint("mileage >= 0"),
        CheckConstraint("liters > 0"),
        CheckConstraint("price_per_liter >= 0"),
        CheckConstraint("total_cost >= 0"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    driver_id: Mapped[int | None] = mapped_column(ForeignKey("drivers.id"))
    filled_at: Mapped[datetime]
    mileage: Mapped[int]
    liters: Mapped[Decimal] = mapped_column(Numeric(10, 3))
    price_per_liter: Mapped[Decimal] = mapped_column(Numeric(8, 3))
    total_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    fuel_type: Mapped[str] = mapped_column(String(30))
    station: Mapped[str | None] = mapped_column(String(150))
    is_full: Mapped[bool] = mapped_column(Boolean, default=True)
    receipt_path: Mapped[str | None] = mapped_column(String(500))
    comment: Mapped[str | None] = mapped_column(Text)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def has_receipt(self) -> bool:
        return self.receipt_path is not None


class Incident(TimestampMixin, Base):
    __tablename__ = "incidents"
    __table_args__ = (
        CheckConstraint("estimated_cost IS NULL OR estimated_cost >= 0"),
        CheckConstraint("actual_cost IS NULL OR actual_cost >= 0"),
        CheckConstraint("status IN ('reported', 'investigating', 'resolved', 'closed')"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    driver_id: Mapped[int | None] = mapped_column(ForeignKey("drivers.id"))
    occurred_at: Mapped[datetime]
    category: Mapped[str] = mapped_column(String(50))
    severity: Mapped[str] = mapped_column(String(30))
    description: Mapped[str] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(40), index=True)
    estimated_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    actual_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    resolution_comment: Mapped[str | None] = mapped_column(Text)
    resolved_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attachment_path: Mapped[str | None] = mapped_column(String(500))

    @property
    def has_attachment(self) -> bool:
        return self.attachment_path is not None


class Expense(TimestampMixin, Base):
    __tablename__ = "expenses"
    __table_args__ = (
        CheckConstraint("amount_excl_tax >= 0"),
        CheckConstraint("tax >= 0"),
        CheckConstraint("amount_incl_tax >= 0"),
        CheckConstraint("amount_incl_tax = amount_excl_tax + tax"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    category: Mapped[str] = mapped_column(String(50), index=True)
    expense_date: Mapped[date]
    amount_excl_tax: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    tax: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    amount_incl_tax: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    supplier: Mapped[str | None] = mapped_column(String(150))
    reference: Mapped[str | None] = mapped_column(String(100))
    comment: Mapped[str | None] = mapped_column(Text)
    attachment_path: Mapped[str | None] = mapped_column(String(500))
    fuel_record_id: Mapped[int | None] = mapped_column(ForeignKey("fuel_records.id"), unique=True)
    incident_id: Mapped[int | None] = mapped_column(ForeignKey("incidents.id"), unique=True)
    maintenance_record_id: Mapped[int | None] = mapped_column(ForeignKey("maintenance_records.id"), unique=True)
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def has_attachment(self) -> bool:
        return self.attachment_path is not None


class Alert(TimestampMixin, Base):
    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint("severity IN ('warning', 'critical')"),
        CheckConstraint("status IN ('new', 'acknowledged', 'resolved')"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    alert_type: Mapped[str] = mapped_column(String(60))
    severity: Mapped[str] = mapped_column(String(20), index=True)
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text)
    resource_type: Mapped[str] = mapped_column(String(50))
    resource_id: Mapped[int]
    detected_at: Mapped[datetime]
    due_at: Mapped[datetime | None]
    status: Mapped[str] = mapped_column(String(30), index=True)
    resolved_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    resolution_comment: Mapped[str | None] = mapped_column(Text)
    deduplication_key: Mapped[str] = mapped_column(String(180), index=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(50), index=True)
    resource_type: Mapped[str] = mapped_column(String(50))
    resource_id: Mapped[int | None]
    occurred_at: Mapped[datetime]
    changes: Mapped[str | None] = mapped_column(Text)
    ip_address: Mapped[str | None] = mapped_column(String(64))


Index(
    "ix_assignment_active_vehicle",
    Assignment.vehicle_id,
    unique=True,
    postgresql_where=text("status = 'active'"),
    sqlite_where=text("status = 'active'"),
)
Index("uq_users_email_lower", func.lower(User.email), unique=True)
Index(
    "ix_assignment_active_driver",
    Assignment.driver_id,
    unique=True,
    postgresql_where=text("status = 'active'"),
    sqlite_where=text("status = 'active'"),
)
Index(
    "uq_active_alert_key",
    Alert.deduplication_key,
    unique=True,
    postgresql_where=text("status IN ('new', 'acknowledged')"),
    sqlite_where=text("status IN ('new', 'acknowledged')"),
)
