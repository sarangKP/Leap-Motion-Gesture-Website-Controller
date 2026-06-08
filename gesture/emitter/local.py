import asyncio
import logging
from typing import Awaitable, Callable

import pyautogui

from gesture.emitter.base import AbstractEmitter

logger = logging.getLogger(__name__)


class LocalEmitter(AbstractEmitter):
    """Sends OS-level keystrokes via pyautogui, off the event loop thread."""

    def __init__(self, dry_run: bool = False):
        self._dry_run = dry_run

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
        loop = asyncio.get_running_loop()
        try:
            if len(keys) == 1:
                await loop.run_in_executor(None, pyautogui.press, keys[0])
            else:
                await loop.run_in_executor(None, pyautogui.hotkey, *keys)
        except Exception:
            logger.exception("keystroke failed: %s", "+".join(keys))
