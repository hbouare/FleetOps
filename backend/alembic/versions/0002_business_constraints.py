"""Add fleet business integrity constraints."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

CONSTRAINTS = {
    "vehicle_assignments": [
        ("ck_assignment_start_mileage", "start_mileage >= 0"),
        ("ck_assignment_return_mileage", "return_mileage IS NULL OR return_mileage >= start_mileage"),
        ("ck_assignment_planned_end", "planned_ends_at IS NULL OR planned_ends_at >= starts_at"),
        ("ck_assignment_actual_end", "ended_at IS NULL OR ended_at >= starts_at"),
    ],
    "maintenance_records": [
        ("ck_maintenance_planned_mileage", "planned_mileage IS NULL OR planned_mileage >= 0"),
        ("ck_maintenance_intervention_mileage", "intervention_mileage IS NULL OR intervention_mileage >= 0"),
        ("ck_maintenance_cost", "cost IS NULL OR cost >= 0"),
    ],
    "documents": [
        ("ck_document_single_owner", "(vehicle_id IS NULL) <> (driver_id IS NULL)"),
        ("ck_document_dates", "expires_at IS NULL OR expires_at >= valid_from"),
    ],
    "fuel_records": [
        ("ck_fuel_mileage", "mileage >= 0"),
        ("ck_fuel_price", "price_per_liter >= 0"),
    ],
    "incidents": [
        ("ck_incident_estimated_cost", "estimated_cost IS NULL OR estimated_cost >= 0"),
        ("ck_incident_actual_cost", "actual_cost IS NULL OR actual_cost >= 0"),
    ],
    "expenses": [
        ("ck_expense_excl_tax", "amount_excl_tax >= 0"),
        ("ck_expense_tax", "tax >= 0"),
        ("ck_expense_incl_tax", "amount_incl_tax >= 0"),
        ("ck_expense_total", "amount_incl_tax = amount_excl_tax + tax"),
    ],
}


def upgrade() -> None:
    for table_name, constraints in CONSTRAINTS.items():
        for constraint_name, condition in constraints:
            op.create_check_constraint(constraint_name, table_name, condition)


def downgrade() -> None:
    for table_name, constraints in reversed(CONSTRAINTS.items()):
        for constraint_name, _ in reversed(constraints):
            op.drop_constraint(constraint_name, table_name, type_="check")
