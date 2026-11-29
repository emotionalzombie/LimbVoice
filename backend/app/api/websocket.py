import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter(tags=["websocket"])

# Подписчики в пределах одного процесса API.
_connections: dict[str, set[WebSocket]] = {}


@router.websocket("/ws/{dispatcher_id}")
async def dispatcher_ws(websocket: WebSocket, dispatcher_id: str):
    await websocket.accept()
    subscribers = _connections.setdefault(dispatcher_id, set())
    subscribers.add(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        subscribers.discard(websocket)
        if not subscribers:
            _connections.pop(dispatcher_id, None)


async def _send_status(websocket: WebSocket, payload: dict) -> None:
    try:
        await asyncio.wait_for(websocket.send_json(payload), timeout=2)
    except (OSError, RuntimeError, WebSocketDisconnect, TimeoutError):
        # При закрытии соединения обработчик удалит подписчика.
        pass


async def push_status(dispatcher_id: str, payload: dict) -> None:
    subscribers = tuple(_connections.get(dispatcher_id, ()))
    await asyncio.gather(*(_send_status(ws, payload) for ws in subscribers))


async def broadcast_status(payload: dict) -> None:
    subscribers = [ws for group in _connections.values() for ws in group]
    await asyncio.gather(*(_send_status(ws, payload) for ws in subscribers))
