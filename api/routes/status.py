from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/health")
async def health():
    return {"status": "ok"}


@router.get("/status")
async def status(request: Request):
    loop = request.app.state.gesture_loop
    try:
        from leap import get_fps, is_connected
        frame_rate = get_fps()
        sensor_connected = is_connected()
    except Exception:
        frame_rate = None
        sensor_connected = None

    return {
        "running": loop.is_running,
        "emitter": type(loop.emitter).__name__,
        "frame_rate_hz": frame_rate,
        "sensor_connected": sensor_connected,
    }
