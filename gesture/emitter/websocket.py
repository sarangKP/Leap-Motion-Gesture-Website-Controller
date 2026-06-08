import asyncio
import json
import logging
import time
from typing import Awaitable, Callable

import websockets

from gesture.emitter.base import AbstractEmitter

logger = logging.getLogger(__name__)


class WebSocketEmitter(AbstractEmitter):
    """Phase 2 backend — broadcasts gesture events to connected clients (e.g. Chrome extension).

    Scaffolded only: started alongside the FastAPI app but no GestureDefinition
    routes its action_fn through here yet.
    """

    def __init__(self, host: str, port: int):
        self._host = host
        self._port = port
        self._server = None
        self._clients: set = set()

    async def connect(self) -> None:
        self._server = await websockets.serve(self._handle_client, self._host, self._port)
        logger.info("WebSocketEmitter listening on ws://%s:%d", self._host, self._port)

    async def disconnect(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

    async def _handle_client(self, websocket) -> None:
        self._clients.add(websocket)
        try:
            async for _ in websocket:
                pass
        finally:
            self._clients.discard(websocket)

    def register_client(self, websocket) -> None:
        """Used by api/ws/handler.py to share the FastAPI-managed WS connection."""
        self._clients.add(websocket)

    def unregister_client(self, websocket) -> None:
        self._clients.discard(websocket)

    async def emit(self, gesture_name: str, action_fn: Callable[[], Awaitable[None]]) -> None:
        # TODO Phase 2: route Canva-specific action_fns through here once the
        # Chrome extension is wired up. For now this just broadcasts and runs
        # the action_fn as-is.
        logger.debug("WebSocketEmitter.emit stub called for %s", gesture_name)
        await self.broadcast(gesture_name)
        await action_fn()

    async def broadcast(self, gesture_name: str) -> None:
        if not self._clients:
            return
        payload = json.dumps({
            "event": "gesture_fired",
            "gesture": gesture_name,
            "timestamp": time.time(),
        })
        await asyncio.gather(
            *(client.send(payload) for client in list(self._clients)),
            return_exceptions=True,
        )
