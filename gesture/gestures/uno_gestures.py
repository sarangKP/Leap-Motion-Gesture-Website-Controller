from gesture.definition import GestureDefinition
from gesture.emitter.uno_emitter import UNOEmitter
from gesture.gestures.swipe import _make_swipe_detector
from gesture.registry import GestureRegistry
from config import GESTURE_COOLDOWN_FULLSCREEN, GESTURE_COOLDOWN_SWIPE


def build_uno_registry(emitter: UNOEmitter) -> GestureRegistry:
    """Phase 1 gestures wired to UNO direct API instead of keystrokes."""

    async def next_slide():
        await emitter.next_slide()

    async def prev_slide():
        await emitter.prev_slide()

    async def fullscreen_toggle():
        await emitter.toggle_slideshow()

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
    ])
