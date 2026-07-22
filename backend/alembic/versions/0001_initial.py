"""Initial fleet schema."""

import sqlalchemy as sa

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

role_name = sa.Enum("ADMIN", "MANAGER", "DRIVER", name="rolename")
vehicle_status = sa.Enum(
    "AVAILABLE", "ASSIGNED", "MAINTENANCE", "IMMOBILIZED", "OUT_OF_SERVICE", "SOLD", name="vehiclestatus"
)


def timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "roles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", role_name, nullable=False),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "maintenance_types",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "users",
        *timestamps(),
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(150), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("role_id", sa.Integer(), sa.ForeignKey("roles.id"), nullable=False),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_table(
        "vehicles",
        *timestamps(),
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("registration", sa.String(30), nullable=False),
        sa.Column("brand", sa.String(80), nullable=False),
        sa.Column("model", sa.String(80), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("vin", sa.String(17), nullable=False),
        sa.Column("vehicle_type", sa.String(50), nullable=False),
        sa.Column("energy", sa.String(30), nullable=False),
        sa.Column("first_registration_date", sa.Date(), nullable=True),
        sa.Column("current_mileage", sa.Integer(), nullable=False),
        sa.Column("status", vehicle_status, nullable=False),
        sa.Column("acquisition_date", sa.Date(), nullable=True),
        sa.Column("acquisition_price", sa.Numeric(12, 2), nullable=True),
        sa.Column("site", sa.String(100), nullable=False),
        sa.Column("photo_url", sa.String(500), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("current_mileage >= 0"),
        sa.UniqueConstraint("registration"),
        sa.UniqueConstraint("vin"),
    )
    op.create_index("ix_vehicles_registration", "vehicles", ["registration"], unique=True)
    op.create_index("ix_vehicles_vin", "vehicles", ["vin"], unique=True)
    op.create_index("ix_vehicles_status", "vehicles", ["status"])
    op.create_table(
        "drivers",
        *timestamps(),
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("first_name", sa.String(80), nullable=False),
        sa.Column("last_name", sa.String(80), nullable=False),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("phone", sa.String(30), nullable=True),
        sa.Column("license_number", sa.String(80), nullable=False, unique=True),
        sa.Column("license_category", sa.String(20), nullable=False),
        sa.Column("license_expiry", sa.Date(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("hire_date", sa.Date(), nullable=True),
        sa.Column("site", sa.String(100), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
    )
    op.create_table(
        "vehicle_assignments",
        *timestamps(),
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("vehicle_id", sa.Integer(), sa.ForeignKey("vehicles.id"), nullable=False),
        sa.Column("driver_id", sa.Integer(), sa.ForeignKey("drivers.id"), nullable=False),
        sa.Column("starts_at", sa.DateTime(), nullable=False),
        sa.Column("planned_ends_at", sa.DateTime(), nullable=True),
        sa.Column("ended_at", sa.DateTime(), nullable=True),
        sa.Column("start_mileage", sa.Integer(), nullable=False),
        sa.Column("return_mileage", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
    )
    op.create_index("ix_vehicle_assignments_vehicle_id", "vehicle_assignments", ["vehicle_id"])
    op.create_index("ix_vehicle_assignments_driver_id", "vehicle_assignments", ["driver_id"])
    op.create_index("ix_vehicle_assignments_status", "vehicle_assignments", ["status"])
    op.create_index("ix_assignment_active_vehicle", "vehicle_assignments", ["vehicle_id", "status"])
    op.create_index("ix_assignment_active_driver", "vehicle_assignments", ["driver_id", "status"])
    op.create_table(
        "mileage_records",
        *timestamps(),
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("vehicle_id", sa.Integer(), sa.ForeignKey("vehicles.id"), nullable=False),
        sa.Column("mileage", sa.Integer(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("source", sa.String(30), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.CheckConstraint("mileage >= 0"),
    )
    op.create_index("ix_mileage_records_vehicle_id", "mileage_records", ["vehicle_id"])
    op.create_table(
        "maintenance_records",
        *timestamps(),
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("vehicle_id", sa.Integer(), sa.ForeignKey("vehicles.id"), nullable=False),
        sa.Column("maintenance_type_id", sa.Integer(), sa.ForeignKey("maintenance_types.id"), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("planned_date", sa.Date(), nullable=True),
        sa.Column("completed_date", sa.Date(), nullable=True),
        sa.Column("planned_mileage", sa.Integer(), nullable=True),
        sa.Column("intervention_mileage", sa.Integer(), nullable=True),
        sa.Column("provider", sa.String(150), nullable=True),
        sa.Column("cost", sa.Numeric(12, 2), nullable=True),
        sa.Column("invoice_reference", sa.String(100), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
    )
    op.create_index("ix_maintenance_records_vehicle_id", "maintenance_records", ["vehicle_id"])
    op.create_index("ix_maintenance_records_status", "maintenance_records", ["status"])
    op.create_table(
        "documents",
        *timestamps(),
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("document_type", sa.String(50), nullable=False),
        sa.Column("vehicle_id", sa.Integer(), sa.ForeignKey("vehicles.id"), nullable=True),
        sa.Column("driver_id", sa.Integer(), sa.ForeignKey("drivers.id"), nullable=True),
        sa.Column("reference", sa.String(100), nullable=True),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("expires_at", sa.Date(), nullable=True),
        sa.Column("issuer", sa.String(150), nullable=True),
        sa.Column("file_path", sa.String(500), nullable=False),
        sa.Column("mime_type", sa.String(100), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "fuel_records",
        *timestamps(),
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("vehicle_id", sa.Integer(), sa.ForeignKey("vehicles.id"), nullable=False),
        sa.Column("driver_id", sa.Integer(), sa.ForeignKey("drivers.id"), nullable=True),
        sa.Column("filled_at", sa.DateTime(), nullable=False),
        sa.Column("mileage", sa.Integer(), nullable=False),
        sa.Column("liters", sa.Numeric(10, 3), nullable=False),
        sa.Column("price_per_liter", sa.Numeric(8, 3), nullable=False),
        sa.Column("total_cost", sa.Numeric(12, 2), nullable=False),
        sa.Column("fuel_type", sa.String(30), nullable=False),
        sa.Column("station", sa.String(150), nullable=True),
        sa.Column("is_full", sa.Boolean(), nullable=False),
        sa.Column("receipt_path", sa.String(500), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.CheckConstraint("liters > 0"),
        sa.CheckConstraint("total_cost >= 0"),
    )
    op.create_index("ix_fuel_records_vehicle_id", "fuel_records", ["vehicle_id"])
    op.create_table(
        "incidents",
        *timestamps(),
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("vehicle_id", sa.Integer(), sa.ForeignKey("vehicles.id"), nullable=False),
        sa.Column("driver_id", sa.Integer(), sa.ForeignKey("drivers.id"), nullable=True),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("severity", sa.String(30), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("location", sa.String(255), nullable=True),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("estimated_cost", sa.Numeric(12, 2), nullable=True),
        sa.Column("actual_cost", sa.Numeric(12, 2), nullable=True),
        sa.Column("resolution_comment", sa.Text(), nullable=True),
    )
    op.create_index("ix_incidents_vehicle_id", "incidents", ["vehicle_id"])
    op.create_index("ix_incidents_status", "incidents", ["status"])
    op.create_table(
        "expenses",
        *timestamps(),
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("vehicle_id", sa.Integer(), sa.ForeignKey("vehicles.id"), nullable=False),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("expense_date", sa.Date(), nullable=False),
        sa.Column("amount_excl_tax", sa.Numeric(12, 2), nullable=False),
        sa.Column("tax", sa.Numeric(12, 2), nullable=False),
        sa.Column("amount_incl_tax", sa.Numeric(12, 2), nullable=False),
        sa.Column("supplier", sa.String(150), nullable=True),
        sa.Column("reference", sa.String(100), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("attachment_path", sa.String(500), nullable=True),
    )
    op.create_index("ix_expenses_vehicle_id", "expenses", ["vehicle_id"])
    op.create_index("ix_expenses_category", "expenses", ["category"])
    op.create_table(
        "alerts",
        *timestamps(),
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("alert_type", sa.String(60), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("resource_type", sa.String(50), nullable=False),
        sa.Column("resource_id", sa.Integer(), nullable=False),
        sa.Column("detected_at", sa.DateTime(), nullable=False),
        sa.Column("due_at", sa.DateTime(), nullable=True),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("resolved_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("resolution_comment", sa.Text(), nullable=True),
        sa.Column("deduplication_key", sa.String(180), nullable=False),
        sa.UniqueConstraint("deduplication_key", "status", name="uq_active_alert_key"),
    )
    op.create_index("ix_alerts_severity", "alerts", ["severity"])
    op.create_index("ix_alerts_status", "alerts", ["status"])
    op.create_index("ix_alerts_deduplication_key", "alerts", ["deduplication_key"])
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("resource_type", sa.String(50), nullable=False),
        sa.Column("resource_id", sa.Integer(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("changes", sa.Text(), nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
    )
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])


def downgrade() -> None:
    for table_name in [
        "audit_logs",
        "alerts",
        "expenses",
        "incidents",
        "fuel_records",
        "documents",
        "maintenance_records",
        "mileage_records",
        "vehicle_assignments",
        "drivers",
        "vehicles",
        "users",
        "maintenance_types",
        "roles",
    ]:
        op.drop_table(table_name)
    vehicle_status.drop(op.get_bind(), checkfirst=True)
    role_name.drop(op.get_bind(), checkfirst=True)
