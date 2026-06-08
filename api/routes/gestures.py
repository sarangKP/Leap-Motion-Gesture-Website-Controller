from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

router = APIRouter()


class GesturePatch(BaseModel):
    enabled: Optional[bool] = None
    cooldown_s: Optional[float] = None


def _serialize(definition):
    return {
        "name": definition.name,
        "enabled": definition.enabled,
        "cooldown_s": definition.cooldown_s,
        "description": definition.description,
    }


@router.get("/gestures")
async def list_gestures(request: Request):
    registry = request.app.state.gesture_loop.registry
    return [_serialize(d) for d in registry.all()]


@router.patch("/gestures/{name}")
async def patch_gesture(name: str, patch: GesturePatch, request: Request):
    registry = request.app.state.gesture_loop.registry
    definition = registry.get(name)
    if definition is None:
        raise HTTPException(status_code=404, detail=f"gesture '{name}' not found")

    if patch.enabled is not None:
        registry.set_enabled(name, patch.enabled)
    if patch.cooldown_s is not None:
        registry.set_cooldown(name, patch.cooldown_s)

    return _serialize(registry.get(name))


@router.post("/gestures/{name}/trigger")
async def trigger_gesture(name: str, request: Request):
    loop = request.app.state.gesture_loop
    definition = loop.registry.get(name)
    if definition is None:
        raise HTTPException(status_code=404, detail=f"gesture '{name}' not found")

    await loop.emitter.emit(definition.name, definition.action_fn)
    await loop.notify_fired(definition.name)

    return {"triggered": name}
