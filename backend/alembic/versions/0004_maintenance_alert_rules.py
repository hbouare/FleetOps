"""Add maintenance and alert lifecycle integrity."""

import sqlalchemy as sa

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("uq_active_alert_key", "alerts", type_="unique")
    op.create_check_constraint(
        "ck_maintenance_status", "maintenance_records", "status IN ('planned','in_progress','completed','cancelled')"
    )
    op.create_check_constraint(
        "ck_maintenance_schedule", "maintenance_records", "planned_date IS NOT NULL OR planned_mileage IS NOT NULL"
    )
    op.create_check_constraint(
        "ck_maintenance_dates",
        "maintenance_records",
        "completed_date IS NULL OR planned_date IS NULL OR completed_date >= planned_date",
    )
    op.create_check_constraint("ck_alert_severity", "alerts", "severity IN ('warning','critical')")
    op.create_check_constraint("ck_alert_status", "alerts", "status IN ('new','acknowledged','resolved')")
    op.create_index(
        "uq_active_alert_key",
        "alerts",
        ["deduplication_key"],
        unique=True,
        postgresql_where=sa.text("status IN ('new','acknowledged')"),
    )


def downgrade() -> None:
    op.drop_index("uq_active_alert_key", table_name="alerts")
    for name, table in [
        ("ck_alert_status", "alerts"),
        ("ck_alert_severity", "alerts"),
        ("ck_maintenance_dates", "maintenance_records"),
        ("ck_maintenance_schedule", "maintenance_records"),
        ("ck_maintenance_status", "maintenance_records"),
    ]:
        op.drop_constraint(name, table, type_="check")
    op.create_unique_constraint("uq_active_alert_key", "alerts", ["deduplication_key", "status"])
