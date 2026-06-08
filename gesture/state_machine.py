import time
from enum import Enum, auto

from config import GESTURE_DEBOUNCE_FRAMES


class GestureState(Enum):
    IDLE = auto()
    ACTIVE = auto()
    FIRED = auto()
    COOLDOWN = auto()


class GestureStateMachine:
    """Per-gesture IDLE -> ACTIVE -> FIRED -> COOLDOWN -> IDLE transitions.

    `step` is pure bookkeeping; it returns True exactly once per fire so the
    caller can trigger the action without the machine knowing about emitters.
    """

    def __init__(self, cooldown_s: float, debounce_frames: int = GESTURE_DEBOUNCE_FRAMES):
        self._cooldown_s = cooldown_s
        self._debounce_frames = debounce_frames
        self._state = GestureState.IDLE
        self._active_count = 0
        self._cooldown_until = 0.0

    @property
    def state(self) -> GestureState:
        return self._state

    def step(self, detected: bool) -> bool:
        """Advance the machine by one frame. Returns True iff the gesture should fire now."""
        now = time.monotonic()

        if self._state == GestureState.COOLDOWN:
            if now >= self._cooldown_until:
                self._state = GestureState.IDLE
            return False

        if self._state == GestureState.IDLE:
            if not detected:
                self._active_count = 0
                return False
            self._active_count += 1
            self._state = GestureState.ACTIVE
            if self._active_count >= self._debounce_frames:
                self._state = GestureState.FIRED
                return True
            return False

        if self._state == GestureState.ACTIVE:
            if not detected:
                self._active_count = 0
                self._state = GestureState.IDLE
                return False
            self._active_count += 1
            if self._active_count >= self._debounce_frames:
                self._state = GestureState.FIRED
                return True
            return False

        if self._state == GestureState.FIRED:
            self._active_count = 0
            self._cooldown_until = now + self._cooldown_s
            self._state = GestureState.COOLDOWN
            return False

        return False
