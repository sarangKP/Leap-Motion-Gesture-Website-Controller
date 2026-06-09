import argparse
import asyncio
import logging
import os

import uvicorn

from config import API_HOST, API_PORT
from gesture.emitter.local import LocalEmitter
from gesture.gestures import build_default_registry
from gesture.loop import GestureLoop


def _build_loop(dry_run: bool, xlib: bool = False) -> GestureLoop:
    if xlib:
        from gesture.emitter.keysend import PyAutoGuiKeySender
        key_sender = PyAutoGuiKeySender()
    else:
        key_sender = None  # auto-detect
    emitter = LocalEmitter(dry_run=dry_run, key_sender=key_sender)
    registry = build_default_registry(emitter)
    if os.environ.get("ARM_MOCK") == "1":
        from gesture import mock_source
        return GestureLoop(registry, emitter, mock_source.get_primary_hand, mock_source.get_hands)

    from leap import open_connection, get_primary_hand, get_hands
    open_connection()
    return GestureLoop(registry, emitter, get_primary_hand, get_hands)


async def _run(args: argparse.Namespace) -> None:
    loop = _build_loop(dry_run=args.dry_run, xlib=args.xlib)
    if args.api:
        from api.server import build_app
        app = build_app(loop)
        config = uvicorn.Config(app, host=API_HOST, port=API_PORT, log_level="info")
        server = uvicorn.Server(config)
        await asyncio.gather(loop.run(), server.serve())
    else:
        await loop.run()


def main() -> None:
    parser = argparse.ArgumentParser(description="Gesture-controlled presentation navigator")
    parser.add_argument("--api", action="store_true", help="run FastAPI + WebSocket server alongside the gesture loop")
    parser.add_argument("--dry-run", action="store_true", help="detect gestures and log them without sending keystrokes")
    parser.add_argument("--xlib", action="store_true", help="force pyautogui/Xlib backend (use when target app runs as X11/XWayland)")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(_run(args))


if __name__ == "__main__":
    main()
