"""Create the announcements table."""
from alembic import op
import sqlalchemy as sa

revision = "0001_announcements"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "announcements",
        sa.Column("ann_id", sa.String(), primary_key=True),
        sa.Column("client_request_id", sa.String(), nullable=False, unique=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("device_ids", sa.JSON(), nullable=False),
        sa.Column("audio_state", sa.String(), nullable=False, server_default="preparing"),
        sa.Column("audio_url", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("audio_state IN ('preparing', 'ready', 'failed')", name="ck_announcements_audio_state"),
    )


def downgrade():
    op.drop_table("announcements")
