from fastapi import APIRouter, HTTPException, status

router = APIRouter(prefix="/routes", tags=["routes"])


@router.get("")
async def list_routes():
    """
    Список маршрутов с остановками.
    TODO: запрос к БД.
    """
    raise HTTPException(status_code=501, detail="Not implemented yet")


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_route(body: dict):
    raise HTTPException(status_code=501, detail="Not implemented yet")


@router.get("/{route_id}/devices")
async def get_route_devices(route_id: str):
    """
    Борта, сейчас назначенные на маршрут.
    TODO: запрос к БД.
    """
    raise HTTPException(status_code=501, detail="Not implemented yet")
