"""Store playback results per announcement and device."""

import sqlalchemy as sa
from alembic import op

revision = "0004_announcement_playback"
down_revision = "0003_devices"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "announcement_playback",
        sa.Column("ann_id", sa.String(), sa.ForeignKey("announcements.ann_id", ondelete="CASCADE"), primary_key=True),
        sa.Column("device_id", sa.String(), primary_key=True),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("reported_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.clock_timestamp()),
        sa.CheckConstraint("status IN ('played', 'failed')", name="ck_announcement_playback_status"),
    )


def downgrade():
    op.drop_table("announcement_playback")
