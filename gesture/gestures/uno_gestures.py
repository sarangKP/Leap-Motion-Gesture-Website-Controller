from gesture.definition import GestureDefinition
from gesture.emitter.uno_emitter import UNOEmitter
from gesture.gestures.double_swipe import make_double_swipe_gesture
from gesture.gestures.pinch_hold import make_pinch_hold_gesture
from gesture.gestures.swipe import _make_swipe_detector
from gesture.registry import GestureRegistry
from config import (
    GESTURE_COOLDOWN_FULLSCREEN,
    GESTURE_COOLDOWN_JUMP,
    GESTURE_COOLDOWN_SWIPE,
)


def build_uno_registry(emitter: UNOEmitter) -> GestureRegistry:
    """Phase 1 gestures wired to UNO direct API instead of keystrokes."""

    async def next_slide():
        await emitter.next_slide()

    async def prev_slide():
        await emitter.prev_slide()

    async def fullscreen_toggle():
        await emitter.start_slideshow()

    async def jump_last():
        await emitter.jump_last()

    async def jump_first():
        await emitter.jump_first()

    # Reuse the same detect_fn factories from the keystroke gestures —
    # detection logic is identical, only action_fn changes.
    from gesture.gestures.double_swipe import _make_double_swipe_detector
    from gesture.gestures.pinch_hold import _make_pinch_hold_detector

    return GestureRegistry([
        GestureDefinition(
            name="next_slide",
            detect_fn=_make_swipe_detector("right"),
            action_fn=next_slide,
            cooldown_s=GESTURE_COOLDOWN_SWIPE,
            description="Right-hand swipe right -> next slide (UNO)",
        ),
        GestureDefinition(
            name="prev_slide",
            detect_fn=_make_swipe_detector("left"),
            action_fn=prev_slide,
            cooldown_s=GESTURE_COOLDOWN_SWIPE,
            description="Right-hand swipe left -> previous slide (UNO)",
        ),
        GestureDefinition(
            name="fullscreen_toggle",
            detect_fn=_make_pinch_hold_detector(),
            action_fn=fullscreen_toggle,
            cooldown_s=GESTURE_COOLDOWN_FULLSCREEN,
            description="Pinch held -> start/stop slideshow (UNO)",
        ),
        GestureDefinition(
            name="jump_last_slide",
            detect_fn=_make_double_swipe_detector("right"),
            action_fn=jump_last,
            cooldown_s=GESTURE_COOLDOWN_JUMP,
            description="Double swipe right -> last slide (UNO)",
        ),
        GestureDefinition(
            name="jump_first_slide",
            detect_fn=_make_double_swipe_detector("left"),
            action_fn=jump_first,
            cooldown_s=GESTURE_COOLDOWN_JUMP,
            description="Double swipe left -> first slide (UNO)",
        ),
    ])
