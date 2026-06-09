"""UNO-based emitter for LibreOffice Impress — direct programmatic control.

Connects to a running LibreOffice instance via socket (no keystrokes, no
window-focus dependency, no X11/Wayland concerns). LibreOffice must be started
with the UNO socket listener enabled:

    soffice --impress myfile.pptx \
        --accept="socket,host=localhost,port=2002;urp;StarOffice.ServiceManager"

Navigation uses XSlideShowController when a presentation is running (dispatching
.uno: commands to the doc frame doesn't work reliably during live slideshow —
the controller switches to the show controller). Falls back to .uno: dispatch
in edit mode.
"""

import asyncio
import logging
from typing import Awaitable, Callable

from gesture.emitter.base import AbstractEmitter

logger = logging.getLogger(__name__)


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

    def _get_doc(self):
        doc = self._desktop.getCurrentComponent()
        if doc is None:
            raise RuntimeError("No active LibreOffice document")
        return doc

    def _is_show_running(self, doc) -> bool:
        try:
            return doc.getPresentation().isRunning()
        except Exception:
            return False

    def _get_show_ctrl(self, doc):
        """Return the XSlideShowController for a running presentation, or None."""
        import uno
        ctrl = doc.getCurrentController()
        try:
            show_ctrl = ctrl.queryInterface(
                uno.getTypeByName("com.sun.star.presentation.XSlideShowController")
            )
            return show_ctrl
        except Exception:
            return None

    def _do_dispatch(self, command: str) -> None:
        doc = self._get_doc()
        frame = doc.getCurrentController().getFrame()
        dispatcher = self._ctx.ServiceManager.createInstanceWithContext(
            "com.sun.star.frame.DispatchHelper", self._ctx)
        dispatcher.executeDispatch(frame, command, "", 0, ())

    async def _run(self, fn) -> None:
        loop = asyncio.get_running_loop()
        try:
            await loop.run_in_executor(None, fn)
        except Exception:
            logger.exception("UNO call failed")

    async def next_slide(self) -> None:
        def _do():
            doc = self._get_doc()
            show_ctrl = self._get_show_ctrl(doc) if self._is_show_running(doc) else None
            if show_ctrl is not None:
                show_ctrl.gotoNextSlide()
            else:
                self._do_dispatch(".uno:NextPage")
        await self._run(_do)

    async def prev_slide(self) -> None:
        def _do():
            doc = self._get_doc()
            show_ctrl = self._get_show_ctrl(doc) if self._is_show_running(doc) else None
            if show_ctrl is not None:
                show_ctrl.gotoPreviousSlide()
            else:
                self._do_dispatch(".uno:PreviousPage")
        await self._run(_do)

    async def jump_first(self) -> None:
        def _do():
            doc = self._get_doc()
            show_ctrl = self._get_show_ctrl(doc) if self._is_show_running(doc) else None
            if show_ctrl is not None:
                show_ctrl.gotoFirstSlide()
            else:
                self._do_dispatch(".uno:FirstPage")
        await self._run(_do)

    async def jump_last(self) -> None:
        def _do():
            doc = self._get_doc()
            show_ctrl = self._get_show_ctrl(doc) if self._is_show_running(doc) else None
            if show_ctrl is not None:
                show_ctrl.gotoLastSlide()
            else:
                self._do_dispatch(".uno:LastPage")
        await self._run(_do)

    async def toggle_slideshow(self) -> None:
        """Start slideshow if not running; stop it if running."""
        def _do():
            doc = self._get_doc()
            pres = doc.getPresentation()
            if pres.isRunning():
                pres.end()
            else:
                pres.start()
        await self._run(_do)
