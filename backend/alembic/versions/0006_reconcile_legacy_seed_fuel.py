"""Remove only legacy demo fuel rows paired with immutable seed records."""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        DELETE FROM fuel_records AS legacy
        WHERE legacy.comment IS NULL
          AND legacy.station = 'TotalEnergies'
          AND EXISTS (
              SELECT 1
              FROM fuel_records AS seeded
              WHERE seeded.comment LIKE 'SEED-FUEL-%'
                AND seeded.vehicle_id = legacy.vehicle_id
                AND seeded.mileage = legacy.mileage
                AND seeded.liters = legacy.liters
                AND seeded.price_per_liter = legacy.price_per_liter
                AND seeded.station = legacy.station
          )
        """
    )


def downgrade() -> None:
    # Removed rows were obsolete duplicates from the legacy demonstration seed;
    # recreating them would deliberately corrupt aggregate totals again.
    pass
