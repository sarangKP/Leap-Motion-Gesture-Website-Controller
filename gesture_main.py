import argparse
import asyncio
import logging
import os

import uvicorn

from config import API_HOST, API_PORT, UNO_HOST, UNO_PORT
from gesture.loop import GestureLoop


def _leap_sources():
    from leap import open_connection, get_primary_hand, get_hands
    open_connection()
    return get_primary_hand, get_hands


def _mock_sources():
    from gesture import mock_source
    return mock_source.get_primary_hand, mock_source.get_hands


def _build_loop(args: argparse.Namespace) -> GestureLoop:
    use_mock = os.environ.get("ARM_MOCK") == "1"
    get_primary, get_hands = _mock_sources() if use_mock else _leap_sources()

    if args.uno:
        from gesture.emitter.uno_emitter import UNOEmitter
        from gesture.gestures.uno_gestures import build_uno_registry
        if args.xlib:
            from gesture.emitter.keysend import PyAutoGuiKeySender
            key_sender = PyAutoGuiKeySender()
        else:
            key_sender = None
        emitter = UNOEmitter(host=UNO_HOST, port=UNO_PORT, key_sender=key_sender)
        registry = build_uno_registry(emitter)
    else:
        from gesture.emitter.local import LocalEmitter
        from gesture.gestures import build_default_registry
        if args.xlib:
            from gesture.emitter.keysend import PyAutoGuiKeySender
            key_sender = PyAutoGuiKeySender()
        else:
            key_sender = None  # auto-detect
        emitter = LocalEmitter(dry_run=args.dry_run, key_sender=key_sender)
        registry = build_default_registry(emitter)

    return GestureLoop(registry, emitter, get_primary, get_hands)


async def _run(args: argparse.Namespace) -> None:
    loop = _build_loop(args)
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
    parser.add_argument("--api",     action="store_true", help="run FastAPI + WebSocket server alongside the gesture loop")
    parser.add_argument("--dry-run", action="store_true", help="detect gestures and log them without sending keystrokes")
    parser.add_argument("--xlib",    action="store_true", help="force pyautogui/Xlib backend (use when target app runs as X11/XWayland)")
    parser.add_argument("--uno",     action="store_true", help="control LibreOffice Impress directly via UNO API (no keystrokes)")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(_run(args))


if __name__ == "__main__":
    main()
