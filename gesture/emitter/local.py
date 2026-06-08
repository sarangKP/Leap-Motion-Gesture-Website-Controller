import logging
from typing import Awaitable, Callable, Optional

from gesture.emitter.base import AbstractEmitter
from gesture.emitter.keysend import AbstractKeySender, select_key_sender

logger = logging.getLogger(__name__)


class LocalEmitter(AbstractEmitter):
    """Sends OS-level keystrokes via an auto-detected AbstractKeySender backend."""

    def __init__(self, dry_run: bool = False, key_sender: Optional[AbstractKeySender] = None):
        self._dry_run = dry_run
        self._key_sender = key_sender if key_sender is not None else select_key_sender()

    async def connect(self) -> None:
        return None

    async def disconnect(self) -> None:
        return None

    async def emit(self, gesture_name: str, action_fn: Callable[[], Awaitable[None]]) -> None:
        logger.info("gesture fired: %s", gesture_name)
        await action_fn()

    async def press(self, *keys: str) -> None:
        """Press a key combo (single key or chord) without blocking the event loop."""
        if self._dry_run:
            logger.info("dry-run: would press %s", "+".join(keys))
            return
        try:
            await self._key_sender.press(*keys)
        except Exception:
            logger.exception("keystroke failed: %s", "+".join(keys))
