from datetime import datetime
from typing import Literal

from sqlalchemy import CheckConstraint, DateTime, JSON, String, Text, false, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Announcement(Base):
    __tablename__ = "announcements"
    __table_args__ = (
        CheckConstraint(
            "audio_state IN ('preparing', 'ready', 'failed')",
            name="ck_announcements_audio_state",
        ),
    )

    ann_id: Mapped[str] = mapped_column(String, primary_key=True)
    client_request_id: Mapped[str] = mapped_column(
        String,
        nullable=False,
        unique=True,
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    device_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False)

    audio_state: Mapped[Literal["preparing", "ready", "failed"]] = mapped_column(
        String,
        nullable=False,
        default="preparing",
        server_default="preparing",
    )
    synthesis_enqueued: Mapped[bool] = mapped_column(server_default=false())
    audio_url: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
