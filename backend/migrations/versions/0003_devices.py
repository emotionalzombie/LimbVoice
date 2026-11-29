"""Create the device registry."""

from alembic import op
import sqlalchemy as sa

revision = "0003_devices"
down_revision = "0002_synthesis_enqueued"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "devices",
        sa.Column("device_id", sa.String(), primary_key=True),
        sa.Column("bus_id", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False, server_default="offline"),
        sa.Column("last_seen", sa.DateTime(timezone=True)),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.clock_timestamp(),
        ),
        sa.CheckConstraint("status IN ('online', 'offline')", name="ck_devices_status"),
    )


def downgrade():
    op.drop_table("devices")
