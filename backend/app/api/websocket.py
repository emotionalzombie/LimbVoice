from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter(tags=["websocket"])

# Простой in-memory менеджер соединений.
# TODO: заменить на Redis Pub/Sub для горизонтального масштабирования.
_connections: dict[str, WebSocket] = {}


@router.websocket("/ws/{dispatcher_id}")
async def dispatcher_ws(websocket: WebSocket, dispatcher_id: str):
    await websocket.accept()
    _connections[dispatcher_id] = websocket
    try:
        while True:
            # Держим соединение открытым; сервер пушит статусы сам.
            data = await websocket.receive_text()
            # TODO: обрабатывать ping/pong от клиента
    except WebSocketDisconnect:
        _connections.pop(dispatcher_id, None)


async def push_status(dispatcher_id: str, payload: dict) -> None:
    """Отправить JSON-событие конкретному диспетчеру."""
    ws = _connections.get(dispatcher_id)
    if ws:
        await ws.send_json(payload)


async def broadcast_status(payload: dict) -> None:
    """Разослать событие всем подключённым диспетчерам."""
    for ws in list(_connections.values()):
        try:
            await ws.send_json(payload)
        except Exception:
            pass
