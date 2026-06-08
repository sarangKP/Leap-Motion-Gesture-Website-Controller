import time
from typing import Optional

from gesture.definition import GestureDefinition
from gesture.emitter.local import LocalEmitter
from config import (
    GESTURE_COOLDOWN_JUMP,
    GESTURE_DEBOUNCE_FRAMES,
    GESTURE_DOUBLE_SWIPE_WIN,
    GESTURE_SWIPE_VELOCITY,
)


def _make_double_swipe_detector(direction: str):
    sign = 1.0 if direction == "right" else -1.0
    raw_run = 0          # consecutive frames the raw velocity has crossed threshold
    confirmed_swipe = False  # this run already counted as one discrete swipe
    first_swipe_at: Optional[float] = None

    def detect(primary_hand: Optional[dict], all_hands: list) -> bool:
        nonlocal raw_run, confirmed_swipe, first_swipe_at
        raw_swiping = (
            primary_hand is not None
            and primary_hand.get("type") == "Right"
            and sign * primary_hand.get("vx", 0.0) > GESTURE_SWIPE_VELOCITY
        )
        now = time.monotonic()
        fired = False

        if raw_swiping:
            raw_run += 1
        else:
            raw_run = 0
            confirmed_swipe = False

        # Require the velocity to clear threshold for several consecutive frames
        # before treating it as a discrete swipe — guards against single-frame
        # noise spikes producing spurious double-fires.
        if raw_run >= GESTURE_DEBOUNCE_FRAMES and not confirmed_swipe:
            confirmed_swipe = True
            if first_swipe_at is not None and (now - first_swipe_at) <= GESTURE_DOUBLE_SWIPE_WIN:
                fired = True
                first_swipe_at = None
            else:
                first_swipe_at = now

        if first_swipe_at is not None and (now - first_swipe_at) > GESTURE_DOUBLE_SWIPE_WIN:
            first_swipe_at = None

        return fired

    return detect


def make_double_swipe_gesture(
    name: str,
    direction: str,
    keys: tuple[str, ...],
    emitter: LocalEmitter,
    description: str = "",
) -> GestureDefinition:
    """Build a jump-to-first/last gesture: two same-direction swipes within the window -> hotkey."""

    async def action_fn() -> None:
        await emitter.press(*keys)

    return GestureDefinition(
        name=name,
        detect_fn=_make_double_swipe_detector(direction),
        action_fn=action_fn,
        cooldown_s=GESTURE_COOLDOWN_JUMP,
        description=description or f"Double swipe {direction} -> {'+'.join(keys)}",
    )
