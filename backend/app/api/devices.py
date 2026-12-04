from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.websocket import broadcast_status
from app.database import get_session
from app.models import Device
from app.schemas.devices import (
    DeviceCreate,
    DeviceList,
    DeviceRead,
    DeviceStatusEvent,
    DeviceStatusUpdate,
)


router = APIRouter(prefix="/devices", tags=["devices"])
DatabaseSession = Annotated[AsyncSession, Depends(get_session)]


@router.get("", response_model=DeviceList)
async def list_devices(session: DatabaseSession) -> DeviceList:
    devices = await session.scalars(select(Device).order_by(Device.bus_id, Device.device_id))
    return DeviceList(items=[DeviceRead.model_validate(device) for device in devices])


@router.post("", response_model=DeviceRead, status_code=status.HTTP_201_CREATED)
async def register_device(body: DeviceCreate, session: DatabaseSession) -> DeviceRead:
    statement = (
        insert(Device)
        .values(device_id=body.device_id, bus_id=body.bus_id)
        .on_conflict_do_nothing(index_elements=[Device.device_id])
        .returning(Device)
    )
    device = (await session.scalars(statement)).one_or_none()
    if device is None:
        raise HTTPException(status_code=409, detail="Борт уже зарегистрирован")
    await session.commit()
    return await publish_device_status(device)


@router.get("/{device_id}", response_model=DeviceRead)
async def get_device(device_id: str, session: DatabaseSession) -> DeviceRead:
    device = await session.get(Device, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="Борт не найден")
    return DeviceRead.model_validate(device)


@router.patch("/{device_id}/status", response_model=DeviceRead)
async def update_device_status(
    device_id: str, body: DeviceStatusUpdate, session: DatabaseSession,
) -> DeviceRead:
    statement = (
        update(Device)
        .where(Device.device_id == device_id)
        .values(status=body.status, updated_at=func.clock_timestamp())
    )
    if body.status == "online":
        statement = statement.values(last_seen=func.clock_timestamp())

    device = (await session.scalars(statement.returning(Device))).one_or_none()
    if device is None:
        raise HTTPException(status_code=404, detail="Борт не найден")
    await session.commit()
    return await publish_device_status(device)


@router.delete("/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_device(device_id: str, session: DatabaseSession) -> None:
    removed_at = await session.scalar(
        delete(Device)
        .where(Device.device_id == device_id)
        .returning(func.clock_timestamp())
    )
    if removed_at is None:
        raise HTTPException(status_code=404, detail="Борт не найден")
    await session.commit()
    await broadcast_status({
        "type": "device_deleted",
        "device_id": device_id,
        "updated_at": removed_at.isoformat(),
    })


async def publish_device_status(device: Device) -> DeviceRead:
    snapshot = DeviceRead.model_validate(device)
    event = DeviceStatusEvent(**snapshot.model_dump())
    await broadcast_status(event.model_dump(mode="json"))
    return snapshot
