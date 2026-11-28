"""Track confirmed synthesis task publication for idempotent POST retries."""

from alembic import op
import sqlalchemy as sa


revision = "0002_synthesis_enqueued"
down_revision = "0001_announcements"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "announcements",
        sa.Column("synthesis_enqueued", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade():
    op.drop_column("announcements", "synthesis_enqueued")
