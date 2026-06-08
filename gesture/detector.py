import logging
from dataclasses import dataclass
from typing import Optional

from gesture.registry import GestureRegistry
from gesture.state_machine import GestureStateMachine

logger = logging.getLogger(__name__)


@dataclass
class FiredGesture:
    name: str
    description: str


class GestureDetector:
    """Runs every enabled registry entry against the current frame.

    Owns one GestureStateMachine per gesture so machines stay independent —
    a cooldown on one gesture never blocks another.
    """

    def __init__(self, registry: GestureRegistry):
        self._registry = registry
        self._machines: dict[str, GestureStateMachine] = {}

    def _machine_for(self, name: str, cooldown_s: float) -> GestureStateMachine:
        machine = self._machines.get(name)
        if machine is None:
            machine = GestureStateMachine(cooldown_s=cooldown_s)
            self._machines[name] = machine
        return machine

    def step(self, primary_hand: Optional[dict], all_hands: list) -> list[FiredGesture]:
        """Advance every gesture's state machine by one frame.

        Returns the gestures that should fire on this frame, in registration order.
        """
        fired: list[FiredGesture] = []
        for definition in self._registry.all():
            machine = self._machine_for(definition.name, definition.cooldown_s)
            if not definition.enabled:
                continue
            try:
                detected = bool(definition.detect_fn(primary_hand, all_hands))
            except Exception:
                logger.warning("detect_fn raised for gesture '%s'", definition.name, exc_info=True)
                detected = False

            if machine.step(detected):
                fired.append(FiredGesture(name=definition.name, description=definition.description))

        return fired
