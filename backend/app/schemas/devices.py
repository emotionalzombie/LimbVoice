from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.models.device import DeviceStatus


Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class DeviceCreate(BaseModel):
    device_id: Identifier
    bus_id: Identifier


class DeviceStatusUpdate(BaseModel):
    status: DeviceStatus


class DeviceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    device_id: str
    bus_id: str
    status: DeviceStatus
    last_seen: datetime | None
    updated_at: datetime


class DeviceList(BaseModel):
    items: list[DeviceRead]


class DeviceStatusEvent(DeviceRead):
    type: Literal["device_status"] = "device_status"
