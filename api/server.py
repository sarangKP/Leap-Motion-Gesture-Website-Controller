from fastapi import FastAPI, WebSocket

from api.routes import gestures, status
from api.ws.handler import ConnectionManager, websocket_endpoint
from config import WS_PATH
from gesture.loop import GestureLoop


def build_app(loop: GestureLoop) -> FastAPI:
    """Wire the FastAPI app to a running GestureLoop — REST endpoints + /ws broadcast."""
    app = FastAPI(title="Gesture Controller API")
    app.state.gesture_loop = loop

    manager = ConnectionManager()
    app.state.ws_manager = manager
    loop.set_fire_listener(manager.broadcast_fired)

    app.include_router(status.router)
    app.include_router(gestures.router)

    @app.websocket(WS_PATH)
    async def ws_route(websocket: WebSocket):
        await websocket_endpoint(websocket, manager)

    return app
