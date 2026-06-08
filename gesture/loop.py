import asyncio
import logging
from typing import Awaitable, Callable, Optional

from gesture.detector import GestureDetector
from gesture.emitter.base import AbstractEmitter
from gesture.registry import GestureRegistry

logger = logging.getLogger(__name__)

FrameSource = Callable[[], Optional[dict]]
HandsSource = Callable[[], list]

# Notified (gesture_name) whenever a gesture fires — used by the API/WS layer
# without making the loop depend on FastAPI.
FireListener = Callable[[str], Awaitable[None]]


class GestureLoop:
    """Async main loop: polls the Leap reader, steps the detector, dispatches via the emitter.

    Depends only on AbstractEmitter / GestureRegistry abstractions — never on
    pyautogui, websockets, or the Leap reader directly.
    """

    def __init__(
        self,
        registry: GestureRegistry,
        emitter: AbstractEmitter,
        get_primary_hand: FrameSource,
        get_hands: HandsSource,
        poll_interval_s: float = 1.0 / 60.0,
        on_fire: Optional[FireListener] = None,
    ):
        self._registry = registry
        self._emitter = emitter
        self._get_primary_hand = get_primary_hand
        self._get_hands = get_hands
        self._poll_interval_s = poll_interval_s
        self._on_fire = on_fire
        self._detector = GestureDetector(registry)
        self._running = False

    async def run(self) -> None:
        await self._emitter.connect()
        self._running = True
        logger.info("gesture loop started (poll every %.1f ms)", self._poll_interval_s * 1000)
        try:
            while self._running:
                primary_hand = self._get_primary_hand()
                all_hands = self._get_hands()
                for fired in self._detector.step(primary_hand, all_hands):
                    definition = self._registry.get(fired.name)
                    if definition is None:
                        continue
                    await self._emitter.emit(definition.name, definition.action_fn)
                    await self.notify_fired(definition.name)
                await asyncio.sleep(self._poll_interval_s)
        finally:
            await self._emitter.disconnect()
            logger.info("gesture loop stopped")

    def stop(self) -> None:
        self._running = False

    def set_fire_listener(self, on_fire: Optional[FireListener]) -> None:
        self._on_fire = on_fire

    async def notify_fired(self, gesture_name: str) -> None:
        if self._on_fire is not None:
            await self._on_fire(gesture_name)

    @property
    def registry(self) -> GestureRegistry:
        return self._registry

    @property
    def emitter(self) -> AbstractEmitter:
        return self._emitter

    @property
    def is_running(self) -> bool:
        return self._running
