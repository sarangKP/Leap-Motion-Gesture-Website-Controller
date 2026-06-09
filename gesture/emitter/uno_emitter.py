"""UNO-based emitter for LibreOffice Impress — direct programmatic control.

Connects to a running LibreOffice instance via socket (no keystrokes, no
window-focus dependency, no X11/Wayland concerns). LibreOffice must be started
with the UNO socket listener enabled:

    soffice --impress myfile.pptx \
        --accept="socket,host=localhost,port=2002;urp;StarOffice.ServiceManager"

Or use the helper command added to gesture_main.py:
    uv run python3 gesture_main.py --uno-launch myfile.pptx

Navigation uses UNO dispatch commands which work in both edit view and live
slideshow (F5) mode — equivalent to clicking toolbar buttons or menu items.
"""

import asyncio
import logging
from typing import Awaitable, Callable

from gesture.emitter.base import AbstractEmitter

logger = logging.getLogger(__name__)

# UNO dispatch commands for Impress navigation
_CMD_NEXT      = ".uno:NextPage"
_CMD_PREV      = ".uno:PreviousPage"
_CMD_FIRST     = ".uno:FirstPage"
_CMD_LAST      = ".uno:LastPage"
_CMD_SLIDESHOW = ".uno:Presentation"  # start slideshow (F5)
_CMD_STOP      = ".uno:PresentationEnd"


class UNOEmitter(AbstractEmitter):
    """Controls LibreOffice Impress directly via the UNO API over a socket."""

    def __init__(self, host: str = "localhost", port: int = 2002):
        self._host = host
        self._port = port
        self._ctx = None
        self._desktop = None

    async def connect(self) -> None:
        loop = asyncio.get_running_loop()
        self._ctx, self._desktop = await loop.run_in_executor(None, self._do_connect)
        logger.info("UNO connected to LibreOffice at %s:%d", self._host, self._port)

    def _do_connect(self):
        import uno
        from com.sun.star.connection import NoConnectException

        local_ctx = uno.getComponentContext()
        resolver = local_ctx.ServiceManager.createInstanceWithContext(
            "com.sun.star.bridge.UnoUrlResolver", local_ctx)
        try:
            ctx = resolver.resolve(
                f"uno:socket,host={self._host},port={self._port};"
                f"urp;StarOffice.ComponentContext"
            )
        except NoConnectException as e:
            raise RuntimeError(
                f"Cannot connect to LibreOffice at {self._host}:{self._port}. "
                "Start Impress with: "
                f"soffice --impress --accept=\"socket,host={self._host},"
                f"port={self._port};urp;StarOffice.ServiceManager\""
            ) from e
        desktop = ctx.ServiceManager.createInstanceWithContext(
            "com.sun.star.frame.Desktop", ctx)
        return ctx, desktop

    async def disconnect(self) -> None:
        self._ctx = None
        self._desktop = None

    async def emit(self, gesture_name: str, action_fn: Callable[[], Awaitable[None]]) -> None:
        logger.info("gesture fired: %s", gesture_name)
        await action_fn()

    async def _dispatch(self, command: str) -> None:
        loop = asyncio.get_running_loop()
        try:
            await loop.run_in_executor(None, self._do_dispatch, command)
        except Exception:
            logger.exception("UNO dispatch failed: %s", command)

    def _do_dispatch(self, command: str) -> None:
        component = self._desktop.getCurrentComponent()
        if component is None:
            raise RuntimeError("No active LibreOffice document")
        frame = component.getCurrentController().getFrame()
        dispatcher = self._ctx.ServiceManager.createInstanceWithContext(
            "com.sun.star.frame.DispatchHelper", self._ctx)
        dispatcher.executeDispatch(frame, command, "", 0, ())

    async def next_slide(self) -> None:
        await self._dispatch(_CMD_NEXT)

    async def prev_slide(self) -> None:
        await self._dispatch(_CMD_PREV)

    async def jump_first(self) -> None:
        await self._dispatch(_CMD_FIRST)

    async def jump_last(self) -> None:
        await self._dispatch(_CMD_LAST)

    async def start_slideshow(self) -> None:
        await self._dispatch(_CMD_SLIDESHOW)

    async def stop_slideshow(self) -> None:
        await self._dispatch(_CMD_STOP)
