"""WebSocket connection registry for monitoring updates."""

from fastapi import WebSocket, WebSocketDisconnect


class MonitoringConnectionManager:
    """Track monitoring subscribers and broadcast scoped JSON updates."""

    def __init__(self) -> None:
        self._connections: dict[WebSocket, str | None] = {}

    async def connect(self, websocket: WebSocket, session_id: str | None = None) -> None:
        await websocket.accept()
        self._connections[websocket] = session_id

    def disconnect(self, websocket: WebSocket) -> None:
        self._connections.pop(websocket, None)

    async def broadcast(self, message: dict[str, object], session_id: str | None = None) -> None:
        disconnected: list[WebSocket] = []
        for websocket, subscribed_session_id in tuple(self._connections.items()):
            if session_id is not None and subscribed_session_id not in (None, session_id):
                continue
            try:
                await websocket.send_json(message)
            except (OSError, RuntimeError, WebSocketDisconnect):
                disconnected.append(websocket)
        for websocket in disconnected:
            self.disconnect(websocket)

