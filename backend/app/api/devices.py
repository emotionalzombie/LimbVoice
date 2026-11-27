from fastapi import APIRouter, HTTPException, status

router = APIRouter(prefix="/devices", tags=["devices"])


@router.get("")
async def list_devices():
    """
    Список зарегистрированных бортовых модулей.
    TODO: запрос к БД.
    """
    raise HTTPException(status_code=501, detail="Not implemented yet")


@router.post("", status_code=status.HTTP_201_CREATED)
async def register_device(body: dict):
    """
    Зарегистрировать новый бортовой модуль.
    TODO: запись в БД.
    """
    raise HTTPException(status_code=501, detail="Not implemented yet")


@router.get("/{device_id}")
async def get_device(device_id: str):
    raise HTTPException(status_code=501, detail="Not implemented yet")
