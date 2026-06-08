from typing import Awaitable, Callable, Optional

from gesture.definition import GestureDefinition
from gesture.emitter.local import LocalEmitter
from config import GESTURE_COOLDOWN_SWIPE, GESTURE_SWIPE_VELOCITY


def _make_swipe_detector(direction: str):
    sign = 1.0 if direction == "right" else -1.0

    def detect(primary_hand: Optional[dict], all_hands: list) -> bool:
        if primary_hand is None or primary_hand.get("type") != "Right":
            return False
        return sign * primary_hand.get("vx", 0.0) > GESTURE_SWIPE_VELOCITY

    return detect


def make_swipe_gesture(
    name: str,
    direction: str,
    key: str,
    emitter: LocalEmitter,
    description: str = "",
) -> GestureDefinition:
    """Build a next/prev slide gesture: right-hand swipe in `direction` -> press `key`."""

    async def action_fn() -> None:
        await emitter.press(key)

    return GestureDefinition(
        name=name,
        detect_fn=_make_swipe_detector(direction),
        action_fn=action_fn,
        cooldown_s=GESTURE_COOLDOWN_SWIPE,
        description=description or f"Right-hand swipe {direction} -> {key}",
    )
