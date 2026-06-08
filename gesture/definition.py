from dataclasses import dataclass, field
from typing import Awaitable, Callable, Optional


@dataclass
class GestureDefinition:
    """Declarative description of one gesture: how to detect it and what to do when fired."""

    name: str
    detect_fn: Callable[[Optional[dict], list], bool]
    action_fn: Callable[[], Awaitable[None]]
    cooldown_s: float
    enabled: bool = True
    description: str = ""
