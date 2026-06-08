import time
from typing import Optional

from gesture.definition import GestureDefinition
from gesture.emitter.local import LocalEmitter
from config import (
    FULLSCREEN_KEY,
    GESTURE_COOLDOWN_FULLSCREEN,
    GESTURE_PINCH_HOLD_S,
    GESTURE_PINCH_THRESHOLD,
)


def _make_pinch_hold_detector():
    pinch_started_at: Optional[float] = None

    def detect(primary_hand: Optional[dict], all_hands: list) -> bool:
        nonlocal pinch_started_at
        is_pinching = (
            primary_hand is not None
            and primary_hand.get("pinch", 0.0) >= GESTURE_PINCH_THRESHOLD
        )
        now = time.monotonic()
        if not is_pinching:
            pinch_started_at = None
            return False
        if pinch_started_at is None:
            pinch_started_at = now
        return (now - pinch_started_at) >= GESTURE_PINCH_HOLD_S

    return detect


def make_pinch_hold_gesture(
    name: str,
    emitter: LocalEmitter,
    key: str = FULLSCREEN_KEY,
    description: str = "",
) -> GestureDefinition:
    """Build a fullscreen-toggle gesture: pinch held for GESTURE_PINCH_HOLD_S -> press `key`."""

    async def action_fn() -> None:
        await emitter.press(key)

    return GestureDefinition(
        name=name,
        detect_fn=_make_pinch_hold_detector(),
        action_fn=action_fn,
        cooldown_s=GESTURE_COOLDOWN_FULLSCREEN,
        description=description or f"Pinch held {GESTURE_PINCH_HOLD_S}s -> {key}",
    )
