# CLAUDE.md — Gesture-Controlled Presentation Navigator

## Project Overview

Gesture-controlled presentation navigation system using a Leap Motion LM-010 sensor.
Maps hand gestures to presentation actions (next slide, previous slide, fullscreen toggle).
Phase 1 targets local presentations via OS keystrokes or LibreOffice UNO API.
Phase 2 will extend to browser-based presentations (Canva) via WebSocket + Chrome extension.

The existing Leap sensor stack (`leap/`) is read-only. All gesture/control code lives under `gesture/`, `api/`, and `gesture_main.py`.

---

## Current State (2026-06-09)

### What works
- Leap sensor detection: swipe left/right, pinch hold — all fire correctly
- **Keystroke mode** (`--xlib`): pyautogui sends arrow keys to X11/XWayland Impress window
- **UNO mode** (`--uno --xlib`): LibreOffice controlled directly over socket
  - Edit mode navigation: `setCurrentPage` via UNO DrawPages API
  - Fullscreen/slideshow navigation: arrow key injection (same as keystroke mode)
  - Fullscreen toggle: `pres.start()` / `pres.end()` via UNO
- FastAPI REST + WebSocket server (`--api`)
- Mock mode (`ARM_MOCK=1`) for testing without sensor

### Known issues / constraints

**Wayland / display server:**
- Session type is **GNOME Wayland**
- `ydotool` is installed (`sudo apt install ydotool`, user added to `input` group via `sudo usermod -aG input $USER` + udev rule)
- `ydotool` requires running from a `newgrp input` shell (group change not yet active after full relogin)
- **Recommended workflow**: use `--xlib` flag which forces pyautogui (Xlib) instead of ydotool — works reliably with X11/XWayland apps
- LibreOffice must be launched as X11: `GDK_BACKEND=x11 loffice --impress`

**UNO `pres.isRunning()` over remote socket:**
- Returns `False` even when slideshow is visibly running (known LO limitation when show started externally via F5)
- Workaround: always start slideshow via the pinch gesture (calls `pres.start()` via UNO), not F5
- During active show: navigation uses arrow key injection (`_show_active` flag tracked in `UNOEmitter`)
- `setCurrentPage` only affects edit view — fullscreen show ignores it

**Sensitivity tuning (current config.py values):**
- `GESTURE_SWIPE_VELOCITY = 700.0` mm/s
- `GESTURE_DEBOUNCE_FRAMES = 4`
- `GESTURE_COOLDOWN_SWIPE = 1.5` s
- May need further adjustment per user/environment

---

## How to Run

### Keystroke mode (simplest, proven working)
```bash
# Terminal 1 — Impress as X11
GDK_BACKEND=x11 loffice --impress yourfile.pptx

# Terminal 2 — gesture controller
newgrp input   # only needed until full relogin
uv run python3 gesture_main.py --xlib --api
```

### UNO mode (direct LibreOffice control)
```bash
# Terminal 1 — Impress with UNO socket
soffice --impress yourfile.pptx \
  --accept="socket,host=localhost,port=2002;urp;StarOffice.ServiceManager"

# Terminal 2
newgrp input
uv run python3 gesture_main.py --uno --xlib --api
```

### Mock / dry-run (no sensor)
```bash
ARM_MOCK=1 uv run python3 gesture_main.py --dry-run
```

---

## Active Gestures (3 total)

| Name | Trigger | Action | Cooldown |
|---|---|---|---|
| `next_slide` | Right-hand swipe right, vx > 700 mm/s | Right arrow / UNO next | 1.5 s |
| `prev_slide` | Right-hand swipe left, vx < -700 mm/s | Left arrow / UNO prev | 1.5 s |
| `fullscreen_toggle` | Pinch held ≥ 1.0 s | F5 enter / Escape exit (keystroke) or pres.start/end (UNO) | 2.0 s |

---

## File Structure

```
gesture/
├── __init__.py
├── registry.py          # GestureRegistry
├── definition.py        # GestureDefinition dataclass
├── detector.py          # GestureDetector — per-frame detection, owns StateMachines
├── state_machine.py     # IDLE → ACTIVE → FIRED → COOLDOWN → IDLE
├── mock_source.py       # Synthetic hand source for ARM_MOCK=1
├── emitter/
│   ├── base.py          # AbstractEmitter (ABC)
│   ├── keysend.py       # AbstractKeySender + PyAutoGuiKeySender + WaylandToolKeySender
│   │                    # select_key_sender() auto-detects: ydotool (Wayland) or pyautogui (X11)
│   ├── local.py         # LocalEmitter — delegates to AbstractKeySender
│   ├── uno_emitter.py   # UNOEmitter — UNO socket + key injection for slideshow
│   └── websocket.py     # WebSocketEmitter — Phase 2 scaffold
├── gestures/
│   ├── __init__.py      # build_default_registry(emitter) — keystroke mode
│   ├── swipe.py         # SwipeGesture factory
│   ├── pinch_hold.py    # PinchHoldGesture factory (stateful toggle: F5/Escape)
│   ├── double_swipe.py  # DoubleSwipeGesture factory (unused, available for re-enabling)
│   └── uno_gestures.py  # build_uno_registry(emitter) — UNO mode
└── loop.py              # GestureLoop — async main loop

gesture_main.py          # Entry point (<60 lines, wiring only)
                         # Flags: --api, --dry-run, --xlib, --uno

api/
├── server.py            # FastAPI app — build_app(loop)
├── routes/
│   ├── gestures.py      # GET/PATCH /gestures, POST /gestures/{name}/trigger
│   └── status.py        # GET /status, GET /health
└── ws/
    └── handler.py       # WebSocket /ws — broadcasts gesture_fired JSON
```

---

## Architecture Principles

**Strictly follow SOLID throughout all new code.**

- Single Responsibility: each class does one thing.
- Open/Closed: new gesture or emitter backend = new file + registration only, no edits to existing.
- Liskov Substitution: all emitter backends implement `AbstractEmitter`. `LocalEmitter`, `UNOEmitter`, `WebSocketEmitter` are interchangeable.
- Interface Segregation: `AbstractKeySender` (one method: `press`) kept separate from `AbstractEmitter`.
- Dependency Inversion: `GestureLoop` depends on `AbstractEmitter`, never on pyautogui/websockets directly.

**Fully async.** `asyncio` throughout. Blocking calls (pyautogui, UNO, subprocess) in `run_in_executor`.

---

## Key Emitter Behaviours

### LocalEmitter + keysend.py
`select_key_sender()` auto-picks at startup:
- Linux Wayland + ydotool found → `WaylandToolKeySender` (ydotool subprocess)
- Otherwise → `PyAutoGuiKeySender`
- `--xlib` flag forces `PyAutoGuiKeySender` regardless

### UNOEmitter
- Edit mode: `setCurrentPage(DrawPages[idx])` via UNO
- Slideshow mode (`_show_active=True`): arrow key injection via `_key_sender`
- Toggle: `pres.start()` sets `_show_active=True`; `pres.end()` sets it `False`
- `isRunning()` unreliable over remote socket — do not rely on it

### PinchHoldGesture (pinch_hold.py)
- Closure tracks `_in_fullscreen` bool
- First fire: sends `enter_key` (F5), sets `_in_fullscreen=True`
- Second fire: sends `exit_key` (Escape), sets `_in_fullscreen=False`

---

## Configuration (config.py)

```python
HAND_STALE_S = 0.25

GESTURE_SWIPE_VELOCITY    = 700.0
GESTURE_DEBOUNCE_FRAMES   = 4
GESTURE_PINCH_HOLD_S      = 1.0
GESTURE_DOUBLE_SWIPE_WIN  = 0.5
GESTURE_COOLDOWN_SWIPE    = 1.5
GESTURE_COOLDOWN_FULLSCREEN = 2.0
GESTURE_COOLDOWN_JUMP     = 2.0
GESTURE_PINCH_THRESHOLD   = 0.75
FULLSCREEN_KEY = "f5"

UNO_HOST = "localhost"
UNO_PORT = 2002

API_HOST = "127.0.0.1"
API_PORT = 8765
WS_PATH  = "/ws"
```

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Liveness check |
| `GET` | `/status` | Running state, emitter type, frame rate |
| `GET` | `/gestures` | List all gestures + enabled state |
| `PATCH` | `/gestures/{name}` | Enable/disable, update cooldown |
| `POST` | `/gestures/{name}/trigger` | Manually fire (testing) |
| `WS` | `/ws` | Broadcasts `gesture_fired` JSON to connected clients |

---

## Code Style

- Python 3.10+, type hints on all signatures.
- `async def` for everything touching I/O or waits.
- Dataclasses for structured data.
- `logging` module only — no `print`. DEBUG for frame events, INFO for fires, WARNING for errors.
- `gesture_main.py` stays under 60 lines — wiring only.

---

## What NOT to Touch

- `leap/` — read-only sensor stack.
- `config.py` — append only, no restructuring.

---

## Phase 2 (next)

- Chrome extension connecting to `ws://localhost:8765/ws`
- `WebSocketEmitter` broadcasts gesture events as JSON to extension
- Extension calls Canva/Google Slides JS API on gesture receipt
- New `GestureDefinition` entries with `action_fn` targeting `WebSocketEmitter`
- No registry/loop changes needed

---

## Definition of Done

1. Gesture fires correctly in dry-run mode with logged output.
2. `GET /gestures` returns gesture in API response.
3. `PATCH /gestures/{name}` with `{"enabled": false}` stops firing.
4. WebSocket `/ws` broadcasts event on fire.
5. `leap/` untouched.
