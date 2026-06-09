"""UNO-based emitter for LibreOffice Impress — direct programmatic control.

Connects to a running LibreOffice instance via socket. LibreOffice must be
started with the UNO socket listener:

    soffice --impress myfile.pptx \
        --accept="socket,host=localhost,port=2002;urp;StarOffice.ServiceManager"

Edit-mode navigation uses setCurrentPage (UNO DrawPages API).

Fullscreen/slideshow navigation: the running show's internal controller is not
accessible via remote UNO socket when the show was started externally (F5).
setCurrentPage only updates the hidden edit view — the show ignores it.
Solution: track show state ourselves (_show_active) and inject arrow keys via
the OS key-sender when the show is running, same as LocalEmitter does.
"""

import asyncio
import logging
from typing import Awaitable, Callable, Optional

from gesture.emitter.base import AbstractEmitter
from gesture.emitter.keysend import AbstractKeySender, select_key_sender

logger = logging.getLogger(__name__)


class UNOEmitter(AbstractEmitter):
    """Controls LibreOffice Impress via UNO (edit mode) + XSlideShowController (slideshow)."""

    def __init__(
        self,
        host: str = "localhost",
        port: int = 2002,
        key_sender: Optional[AbstractKeySender] = None,
    ):
        self._host = host
        self._port = port
        self._ctx = None
        self._desktop = None
        self._key_sender = key_sender if key_sender is not None else select_key_sender()
        self._show_active = False  # tracked by toggle_slideshow
        self._show_ctrl = None    # XSlideShowController, acquired after pres.start()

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

    def _get_doc(self):
        doc = self._desktop.getCurrentComponent()
        if doc is None:
            raise RuntimeError("No active LibreOffice document")
        return doc

    def _navigate_edit(self, doc, delta: int) -> None:
        ctrl = doc.getCurrentController()
        pages = doc.DrawPages
        count = pages.Count
        try:
            current = ctrl.getCurrentPage()
            idx = next(i for i in range(count) if pages.getByIndex(i) == current)
        except Exception:
            idx = 0
        new_idx = max(0, min(count - 1, idx + delta))
        if new_idx != idx:
            ctrl.setCurrentPage(pages.getByIndex(new_idx))

    async def _run(self, fn) -> None:
        loop = asyncio.get_running_loop()
        try:
            await loop.run_in_executor(None, fn)
        except Exception:
            logger.exception("UNO call failed")

    def _acquire_show_ctrl(self) -> None:
        """Get XSlideShowController from the presentation object (not the draw controller)."""
        try:
            ctrl = self._get_doc().getPresentation().getController()
            if ctrl is None:
                raise RuntimeError("getController() returned None")
            self._show_ctrl = ctrl
            logger.info("XSlideShowController acquired")
        except Exception:
            logger.warning("XSlideShowController unavailable; slideshow navigation will use key injection")
            self._show_ctrl = None

    async def next_slide(self) -> None:
        if self._show_active:
            if self._show_ctrl is not None:
                await self._run(self._show_ctrl.gotoNextSlide)
            else:
                await self._key_sender.press("right")
        else:
            await self._run(lambda: self._navigate_edit(self._get_doc(), +1))

    async def prev_slide(self) -> None:
        if self._show_active:
            if self._show_ctrl is not None:
                await self._run(self._show_ctrl.gotoPreviousSlide)
            else:
                await self._key_sender.press("left")
        else:
            await self._run(lambda: self._navigate_edit(self._get_doc(), -1))

    async def toggle_slideshow(self) -> None:
        if self._show_active:
            await self._run(lambda: self._get_doc().getPresentation().end())
            self._show_active = False
            self._show_ctrl = None
        else:
            await self._run(lambda: self._get_doc().getPresentation().start())
            # LO needs ~0.5 s to open the presentation window before the controller is accessible
            await asyncio.sleep(0.5)
            await self._run(self._acquire_show_ctrl)
            self._show_active = True
