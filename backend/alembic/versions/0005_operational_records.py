"""Add operational record lifecycles and traceability."""

import sqlalchemy as sa

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("fuel_records", sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("incidents", sa.Column("resolved_by_id", sa.Integer(), nullable=True))
    op.add_column("incidents", sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True))
    op.create_foreign_key("fk_incident_resolved_by", "incidents", "users", ["resolved_by_id"], ["id"])
    op.add_column("expenses", sa.Column("fuel_record_id", sa.Integer(), nullable=True))
    op.add_column("expenses", sa.Column("incident_id", sa.Integer(), nullable=True))
    op.add_column("expenses", sa.Column("maintenance_record_id", sa.Integer(), nullable=True))
    op.add_column("expenses", sa.Column("voided_at", sa.DateTime(timezone=True), nullable=True))
    op.create_foreign_key("fk_expense_fuel", "expenses", "fuel_records", ["fuel_record_id"], ["id"])
    op.create_foreign_key("fk_expense_incident", "expenses", "incidents", ["incident_id"], ["id"])
    op.create_foreign_key(
        "fk_expense_maintenance", "expenses", "maintenance_records", ["maintenance_record_id"], ["id"]
    )
    op.create_unique_constraint("uq_expense_fuel", "expenses", ["fuel_record_id"])
    op.create_unique_constraint("uq_expense_incident", "expenses", ["incident_id"])
    op.create_unique_constraint("uq_expense_maintenance", "expenses", ["maintenance_record_id"])
    op.create_check_constraint("ck_document_status", "documents", "status IN ('active','expired','archived')")
    op.create_check_constraint(
        "ck_incident_status", "incidents", "status IN ('reported','investigating','resolved','closed')"
    )
    op.create_index("ix_documents_expires_at", "documents", ["expires_at"])
    op.create_index("ix_fuel_records_filled_at", "fuel_records", ["filled_at"])
    op.create_index("ix_incidents_occurred_at", "incidents", ["occurred_at"])
    op.create_index("ix_expenses_expense_date", "expenses", ["expense_date"])


def downgrade() -> None:
    for name, table in [
        ("ix_expenses_expense_date", "expenses"),
        ("ix_incidents_occurred_at", "incidents"),
        ("ix_fuel_records_filled_at", "fuel_records"),
        ("ix_documents_expires_at", "documents"),
    ]:
        op.drop_index(name, table_name=table)
    op.drop_constraint("ck_incident_status", "incidents", type_="check")
    op.drop_constraint("ck_document_status", "documents", type_="check")
    for name in ["uq_expense_maintenance", "uq_expense_incident", "uq_expense_fuel"]:
        op.drop_constraint(name, "expenses", type_="unique")
    for name in ["fk_expense_maintenance", "fk_expense_incident", "fk_expense_fuel"]:
        op.drop_constraint(name, "expenses", type_="foreignkey")
    for column in ["voided_at", "maintenance_record_id", "incident_id", "fuel_record_id"]:
        op.drop_column("expenses", column)
    op.drop_constraint("fk_incident_resolved_by", "incidents", type_="foreignkey")
    op.drop_column("incidents", "resolved_at")
    op.drop_column("incidents", "resolved_by_id")
    op.drop_column("fuel_records", "archived_at")
