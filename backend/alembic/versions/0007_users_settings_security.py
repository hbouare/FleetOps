"""Add user security state and organization settings."""

from datetime import UTC, datetime

import sqlalchemy as sa

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    duplicates = bind.execute(
        sa.text("SELECT lower(trim(email)), count(*) FROM users GROUP BY lower(trim(email)) HAVING count(*) > 1")
    ).all()
    if duplicates:
        raise RuntimeError("Case-insensitive duplicate user emails must be resolved before migration")
    op.drop_index("ix_users_email", table_name="users")
    bind.execute(sa.text("UPDATE users SET email = lower(trim(email))"))
    op.create_index("uq_users_email_lower", "users", [sa.text("lower(email)")], unique=True)
    op.add_column("users", sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("users", sa.Column("must_change_password", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("users", sa.Column("password_changed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True))
    op.create_table(
        "organization_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_name", sa.String(150), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("timezone", sa.String(80), nullable=False),
        sa.Column("alert_horizon_days", sa.Integer(), nullable=False),
        sa.Column("default_tax_rate", sa.Numeric(5, 2), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("updated_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("id = 1", name="ck_organization_settings_singleton"),
        sa.CheckConstraint("alert_horizon_days BETWEEN 1 AND 365", name="ck_settings_alert_horizon"),
        sa.CheckConstraint("default_tax_rate BETWEEN 0 AND 100", name="ck_settings_tax_rate"),
    )
    now = datetime.now(UTC)
    op.bulk_insert(
        sa.table(
            "organization_settings",
            sa.column("id", sa.Integer),
            sa.column("organization_name", sa.String),
            sa.column("currency", sa.String),
            sa.column("timezone", sa.String),
            sa.column("alert_horizon_days", sa.Integer),
            sa.column("default_tax_rate", sa.Numeric),
            sa.column("version", sa.Integer),
            sa.column("created_at", sa.DateTime(timezone=True)),
            sa.column("updated_at", sa.DateTime(timezone=True)),
        ),
        [
            {
                "id": 1,
                "organization_name": "FleetOps",
                "currency": "EUR",
                "timezone": "Europe/Paris",
                "alert_horizon_days": 30,
                "default_tax_rate": 20,
                "version": 1,
                "created_at": now,
                "updated_at": now,
            }
        ],
    )


def downgrade() -> None:
    op.drop_table("organization_settings")
    for column in ["archived_at", "last_login_at", "password_changed_at", "must_change_password", "token_version"]:
        op.drop_column("users", column)
    op.drop_index("uq_users_email_lower", table_name="users")
    op.create_index("ix_users_email", "users", ["email"], unique=True)
