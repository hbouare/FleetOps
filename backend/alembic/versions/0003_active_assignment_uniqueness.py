"""Prevent concurrent active assignment conflicts."""

import sqlalchemy as sa

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index("ix_assignment_active_vehicle", table_name="vehicle_assignments")
    op.drop_index("ix_assignment_active_driver", table_name="vehicle_assignments")
    op.create_index(
        "ix_assignment_active_vehicle",
        "vehicle_assignments",
        ["vehicle_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_index(
        "ix_assignment_active_driver",
        "vehicle_assignments",
        ["driver_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )


def downgrade() -> None:
    op.drop_index("ix_assignment_active_driver", table_name="vehicle_assignments")
    op.drop_index("ix_assignment_active_vehicle", table_name="vehicle_assignments")
    op.create_index("ix_assignment_active_vehicle", "vehicle_assignments", ["vehicle_id", "status"])
    op.create_index("ix_assignment_active_driver", "vehicle_assignments", ["driver_id", "status"])
