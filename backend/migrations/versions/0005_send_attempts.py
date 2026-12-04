"""Store idempotent announcement send attempts."""

import sqlalchemy as sa
from alembic import op

revision = "0005_send_attempts"
down_revision = "0004_announcement_playback"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "announcement_send_attempts",
        sa.Column("attempt_id", sa.Integer(), primary_key=True),
        sa.Column("ann_id", sa.String(), sa.ForeignKey("announcements.ann_id", ondelete="CASCADE"), nullable=False),
        sa.Column("request_key", sa.String(), nullable=False),
        sa.Column("device_ids", sa.JSON(), nullable=False),
        sa.Column("confirmed", sa.JSON()),
        sa.UniqueConstraint("ann_id", "request_key"),
    )
    op.add_column("announcement_playback", sa.Column("attempt_id", sa.Integer()))
    op.create_index("ix_announcement_send_attempts_ann_id", "announcement_send_attempts", ["ann_id"])


def downgrade():
    op.drop_column("announcement_playback", "attempt_id")
    op.drop_table("announcement_send_attempts")
