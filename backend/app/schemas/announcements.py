from typing import Literal

from pydantic import BaseModel, Field, field_validator


class AnnouncementCreate(BaseModel):
    """Dispatcher intent for creating an announcement and preparing its audio."""

    client_request_id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    device_ids: list[str] = Field(min_length=1)

    @field_validator("client_request_id", "text", mode="before")
    @classmethod
    def strip_required_strings(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("device_ids")
    @classmethod
    def validate_device_ids(cls, values: list[str]) -> list[str]:
        normalized = [value.strip() for value in values]
        if any(not value for value in normalized):
            raise ValueError("device_ids must not contain empty IDs")
        return normalized


class AnnouncementAccepted(BaseModel):
    """Minimal acknowledgement returned after the server accepts a request."""

    ann_id: str


class AnnouncementAudioStatus(BaseModel):
    ann_id: str
    audio_state: Literal["preparing", "ready", "failed"]
    audio_url: str | None


class AnnouncementPublishResult(BaseModel):
    device_id: str
    status: Literal["published", "unconfirmed"]


class AnnouncementSendResult(BaseModel):
    ann_id: str
    items: list[AnnouncementPublishResult]


class AnnouncementPlaybackResult(BaseModel):
    device_id: str
    status: Literal["played", "failed"]
