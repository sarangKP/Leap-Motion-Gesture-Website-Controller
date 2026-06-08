from gesture.emitter.local import LocalEmitter
from gesture.gestures.double_swipe import make_double_swipe_gesture
from gesture.gestures.pinch_hold import make_pinch_hold_gesture
from gesture.gestures.swipe import make_swipe_gesture
from gesture.registry import GestureRegistry


def build_default_registry(emitter: LocalEmitter) -> GestureRegistry:
    """Phase 1 gesture set, all driven through the local pyautogui emitter."""
    return GestureRegistry([
        make_swipe_gesture("next_slide", "right", "right", emitter,
                           description="Right-hand swipe right -> next slide"),
        make_swipe_gesture("prev_slide", "left", "left", emitter,
                           description="Right-hand swipe left -> previous slide"),
        make_pinch_hold_gesture("fullscreen_toggle", emitter,
                                description="Pinch held -> toggle fullscreen"),
        make_double_swipe_gesture("jump_last_slide", "right", ("ctrl", "end"), emitter,
                                  description="Double swipe right -> jump to last slide"),
        make_double_swipe_gesture("jump_first_slide", "left", ("ctrl", "home"), emitter,
                                  description="Double swipe left -> jump to first slide"),
    ])
