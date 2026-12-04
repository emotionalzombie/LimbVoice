from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, JSON, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AnnouncementPlayback(Base):
    __tablename__ = "announcement_playback"
    __table_args__ = (
        CheckConstraint("status IN ('played', 'failed')", name="ck_announcement_playback_status"),
    )

    ann_id: Mapped[str] = mapped_column(ForeignKey("announcements.ann_id", ondelete="CASCADE"), primary_key=True)
    device_id: Mapped[str] = mapped_column(String, primary_key=True)
    status: Mapped[str] = mapped_column(String, nullable=False)
    attempt_id: Mapped[int | None]
    reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())


class AnnouncementSendAttempt(Base):
    __tablename__ = "announcement_send_attempts"

    attempt_id: Mapped[int] = mapped_column(primary_key=True)
    ann_id: Mapped[str] = mapped_column(
        ForeignKey("announcements.ann_id", ondelete="CASCADE"), index=True,
    )
    request_key: Mapped[str] = mapped_column(String)
    device_ids: Mapped[list[str]] = mapped_column(JSON)
    confirmed: Mapped[list[str] | None] = mapped_column(JSON(none_as_null=True))

    __table_args__ = (UniqueConstraint("ann_id", "request_key"),)
