"""Auto-detected keystroke-delivery backends.

Goal: a USB-mouse-style "just works" experience regardless of OS or display
server. `select_key_sender()` inspects the running environment once at startup
and picks whichever backend will actually deliver keys to the focused window:

  - Windows / macOS / X11-Linux -> pyautogui (works natively there)
  - Wayland-Linux               -> ydotool or wtype (native Wayland input
                                   injection; pyautogui's Xlib backend talks to
                                   XWayland and compositors often don't route
                                   those synthetic keys to native Wayland
                                   clients — this is the bug we hit with
                                   LibreOffice Impress)
  - Wayland-Linux, neither found -> falls back to pyautogui with a warning,
                                    since *something* is better than nothing.
"""

import asyncio
import logging
import shutil
import sys
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)

# Translates the (key,) / (mod, key) tuples our gestures use into each Wayland
# tool's CLI vocabulary. Only covers the handful of keys/chords this project
# actually emits — not a general-purpose key-name mapper.
_YDOTOOL_KEYCODES = {
    "right": "106", "left": "105", "f5": "63",
    "ctrl": "29", "end": "107", "home": "102",
}
_WTYPE_KEYS = {
    "right": "Right", "left": "Left", "f5": "F5",
    "ctrl": "ctrl", "end": "End", "home": "Home",
}


class AbstractKeySender(ABC):
    """Turns a key or chord into an OS-level keypress. Nothing else — no dry-run,
    no logging policy, no executor wrapping (that's LocalEmitter's job)."""

    @abstractmethod
    async def press(self, *keys: str) -> None: ...

    @abstractmethod
    def is_available(self) -> bool: ...


class PyAutoGuiKeySender(AbstractKeySender):
    """Wraps pyautogui — works on Windows, macOS, and X11-Linux."""

    def __init__(self):
        import pyautogui
        # We never move the mouse — only send keystrokes — so the corner-based
        # fail-safe has no protective value and only causes false aborts (e.g.
        # XWayland pointer warps under Wayland sessions).
        pyautogui.FAILSAFE = False
        self._pyautogui = pyautogui

    def is_available(self) -> bool:
        return True

    async def press(self, *keys: str) -> None:
        loop = asyncio.get_running_loop()
        if len(keys) == 1:
            await loop.run_in_executor(None, self._pyautogui.press, keys[0])
        else:
            await loop.run_in_executor(None, self._pyautogui.hotkey, *keys)


class WaylandToolKeySender(AbstractKeySender):
    """Shells out to a native Wayland input-injection tool (ydotool or wtype)."""

    def __init__(self, tool: str, binary_path: str):
        self._tool = tool
        self._binary_path = binary_path

    def is_available(self) -> bool:
        return shutil.which(self._binary_path) is not None

    async def press(self, *keys: str) -> None:
        argv = self._build_argv(keys)
        proc = await asyncio.create_subprocess_exec(
            *argv,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(
                f"{self._tool} exited {proc.returncode}: {stderr.decode().strip()}"
            )

    def _build_argv(self, keys: tuple[str, ...]) -> list[str]:
        if self._tool == "ydotool":
            codes = [_YDOTOOL_KEYCODES[k] for k in keys]
            # press all down, then release in reverse — required for chords
            args = [f"{c}:1" for c in codes] + [f"{c}:0" for c in reversed(codes)]
            return [self._binary_path, "key", *args]

        # wtype: modifiers via -M (held), final key via -k, releasing with -m
        *mods, key = keys
        argv = [self._binary_path]
        for mod in mods:
            argv += ["-M", _WTYPE_KEYS[mod]]
        argv += ["-k", _WTYPE_KEYS[key]]
        for mod in reversed(mods):
            argv += ["-m", _WTYPE_KEYS[mod]]
        return argv


def _is_wayland() -> bool:
    import os
    return os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland"


def select_key_sender() -> AbstractKeySender:
    """Pick the backend that will actually deliver keys in this environment, log the choice."""
    if sys.platform in ("win32", "darwin") or not _is_wayland():
        sender = PyAutoGuiKeySender()
        logger.info("key sender: pyautogui (platform=%s, wayland=%s)", sys.platform, _is_wayland())
        return sender

    for tool, binary in (("ydotool", "ydotool"), ("wtype", "wtype")):
        candidate = WaylandToolKeySender(tool, binary)
        if candidate.is_available():
            logger.info("key sender: %s (native Wayland input injection)", tool)
            return candidate

    logger.warning(
        "Wayland session detected but neither ydotool nor wtype is installed — "
        "falling back to pyautogui, which may not deliver keys to the focused "
        "window (XWayland routing). Install one for reliable delivery: "
        "`sudo apt install ydotool && sudo usermod -aG input $USER` (relogin "
        "required), or `sudo apt install wtype` on wlroots compositors."
    )
    return PyAutoGuiKeySender()
