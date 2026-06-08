"""WebSocket /ws — broadcasts gesture_fired events as JSON.

Phase 2: the Chrome extension connects here (ws://localhost:8765/ws) to receive
gesture events for browser-based presentations (Canva). Live in Phase 1 even
though no external client uses it yet.
"""

import json
import logging
import time

from fastapi import WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Tracks connected WS clients and broadcasts gesture_fired events to them."""

    def __init__(self):
        self._clients: set[WebSocket] = set()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._clients.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self._clients.discard(websocket)

    async def broadcast_fired(self, gesture_name: str) -> None:
        if not self._clients:
            return
        payload = json.dumps({
            "event": "gesture_fired",
            "gesture": gesture_name,
            "timestamp": time.time(),
        })
        stale = []
        for client in self._clients:
            try:
                await client.send_text(payload)
            except Exception:
                stale.append(client)
        for client in stale:
            self._clients.discard(client)


async def websocket_endpoint(websocket: WebSocket, manager: ConnectionManager) -> None:
    await manager.connect(websocket)
    try:
        while True:
            # Inbound schema (reserved for future use): {"command": "trigger", "gesture": "..."}
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket)
