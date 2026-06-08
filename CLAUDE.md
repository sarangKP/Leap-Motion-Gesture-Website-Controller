# CLAUDE.md — Gesture-Controlled Presentation Navigator

## Project Overview

Gesture-controlled presentation navigation system using a Leap Motion LM-010 sensor.
Maps hand gestures to presentation actions (next slide, previous slide, fullscreen toggle,
jump to first/last slide). Phase 1 targets local PPT via OS keystrokes. Phase 2 will
extend to browser-based presentations (Canva) via WebSocket + Chrome extension.

The existing Leap sensor stack (`leap/`) and uArm controller (`arm/`) are unchanged.
All new code lives under `gesture/`.

---

## Architecture Principles

**Strictly follow SOLID throughout all new code.**

- Single Responsibility: each class does one thing. Detector detects. Emitter emits. Registry holds registrations. Nothing else.
- Open/Closed: adding a new gesture or a new emitter backend requires no edits to existing classes — only new registrations or new concrete implementations.
- Liskov Substitution: all emitter backends implement the same `AbstractEmitter` interface. `LocalEmitter` and `WebSocketEmitter` are interchangeable.
- Interface Segregation: keep interfaces small and focused. A gesture definition should not know about emitters; an emitter should not know about detection logic.
- Dependency Inversion: high-level modules (`GestureLoop`) depend on abstractions (`AbstractEmitter`, `AbstractGestureRegistry`), not on `pyautogui` or `websockets` directly.

**The system is fully async.** Use `asyncio` throughout. No blocking calls on the main event loop. `pyautogui` calls go into `asyncio.get_event_loop().run_in_executor()`. WebSocket server uses `websockets` library with async handlers.

---

## File Structure

```
gesture/
├── __init__.py
├── registry.py          # GestureRegistry — holds GestureDefinition entries
├── definition.py        # GestureDefinition dataclass (name, detect_fn, action_fn, cooldown_s, enabled)
├── detector.py          # GestureDetector — runs registry each frame, manages per-gesture StateMachine
├── state_machine.py     # GestureStateMachine — IDLE → ACTIVE → FIRED → COOLDOWN → IDLE
├── emitter/
│   ├── __init__.py
│   ├── base.py          # AbstractEmitter (ABC)
│   ├── local.py         # LocalEmitter — pyautogui backend (Phase 1)
│   └── websocket.py     # WebSocketEmitter — stub for Phase 2 (scaffold only, not wired yet)
├── gestures/
│   ├── __init__.py
│   ├── swipe.py         # SwipeGesture factory (next / prev slide)
│   ├── pinch_hold.py    # PinchHoldGesture factory (fullscreen toggle)
│   └── double_swipe.py  # DoubleSwipeGesture factory (jump to first / last slide)
└── loop.py              # GestureLoop — async main loop, wires detector + emitter

gesture_main.py          # Entry point
api/
├── __init__.py
├── server.py            # FastAPI app — REST endpoints for gesture management
├── routes/
│   ├── gestures.py      # GET /gestures, PATCH /gestures/{name}, POST /gestures/{name}/trigger
│   └── status.py        # GET /status, GET /health
└── ws/
    └── handler.py       # WebSocket endpoint /ws — scaffolded for Phase 2 emitter use
```

---

## Gesture Definitions

Each gesture is a `GestureDefinition` dataclass:

```python
@dataclass
class GestureDefinition:
    name: str                                          # unique key
    detect_fn: Callable[[dict | None, list], bool]    # (primary_hand, all_hands) → bool
    action_fn: Callable[[], Awaitable[None]]           # async, called on FIRED
    cooldown_s: float
    enabled: bool = True
    description: str = ""
```

**Registered gestures (Phase 1):**

| Name | Trigger | Action | Cooldown |
|---|---|---|---|
| `next_slide` | Right-hand swipe right, vx > SWIPE_VELOCITY | `RIGHT` arrow key | 0.8 s |
| `prev_slide` | Right-hand swipe left, vx < -SWIPE_VELOCITY | `LEFT` arrow key | 0.8 s |
| `fullscreen_toggle` | Pinch held for PINCH_HOLD_DURATION seconds | `F5` (configurable) | 2.0 s |
| `jump_last_slide` | Double swipe right within DOUBLE_SWIPE_WINDOW | `CTRL+END` | 2.0 s |
| `jump_first_slide` | Double swipe left within DOUBLE_SWIPE_WINDOW | `CTRL+HOME` | 2.0 s |

---

## State Machine

Each `GestureDefinition` gets its own `GestureStateMachine` instance. States:

```
IDLE → (detect_fn true for DEBOUNCE_FRAMES) → ACTIVE → FIRED → COOLDOWN → IDLE
```

- `FIRED` calls `action_fn` exactly once, asynchronously.
- `COOLDOWN` ignores `detect_fn` entirely for `cooldown_s` seconds.
- State machines are independent — gestures cannot block each other.

---

## Emitter Interface

```python
class AbstractEmitter(ABC):
    @abstractmethod
    async def emit(self, gesture_name: str, action_fn: Callable) -> None: ...

    @abstractmethod
    async def connect(self) -> None: ...

    @abstractmethod
    async def disconnect(self) -> None: ...
```

`LocalEmitter` wraps `pyautogui` in `run_in_executor`. `WebSocketEmitter` is scaffolded
but not wired to any gesture in Phase 1 — it starts a server and broadcasts gesture
events as JSON, ready for the Chrome extension in Phase 2.

---

## API Endpoints

Use **FastAPI** with `uvicorn`. The API runs as a concurrent asyncio task alongside the gesture loop.

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Service alive check |
| `GET` | `/status` | Running state, active emitter, frame rate |
| `GET` | `/gestures` | List all registered gestures and enabled state |
| `PATCH` | `/gestures/{name}` | Enable/disable a gesture or update cooldown |
| `POST` | `/gestures/{name}/trigger` | Manually fire a gesture (for testing) |
| `WS` | `/ws` | WebSocket connection — broadcasts gesture fired events as JSON |

The WebSocket `/ws` endpoint is live in Phase 1 even though no external client uses it yet.
When Phase 2 begins, the Chrome extension connects here.

---

## WebSocket Message Schema

Outbound (server → client) when a gesture fires:

```json
{
  "event": "gesture_fired",
  "gesture": "next_slide",
  "timestamp": 1718123456.789
}
```

Inbound (client → server) for future use:

```json
{
  "command": "trigger",
  "gesture": "next_slide"
}
```

---

## Configuration (config.py additions)

Add these to the existing `config.py`. Do not create a separate config file.

```python
# Gesture detection thresholds
GESTURE_SWIPE_VELOCITY    = 400.0   # mm/s — minimum X velocity for swipe
GESTURE_DEBOUNCE_FRAMES   = 2       # frames detect_fn must stay True before firing
GESTURE_PINCH_HOLD_S      = 1.0     # seconds pinch must be sustained for fullscreen
GESTURE_DOUBLE_SWIPE_WIN  = 0.5     # seconds window for double-swipe detection
GESTURE_COOLDOWN_SWIPE    = 0.8     # seconds cooldown after next/prev
GESTURE_COOLDOWN_FULLSCREEN = 2.0   # seconds cooldown after fullscreen toggle
GESTURE_COOLDOWN_JUMP     = 2.0     # seconds cooldown after first/last jump
GESTURE_PINCH_THRESHOLD   = 0.75    # pinch_strength to consider "pinching"

# API server
API_HOST = "127.0.0.1"
API_PORT = 8765
WS_PATH  = "/ws"

# Fullscreen key — change per application
# PowerPoint: "f5"  |  LibreOffice: "f5"  |  Browser: "f"
FULLSCREEN_KEY = "f5"
```

---

## Commands

```bash
# Install dependencies
uv add fastapi uvicorn websockets pyautogui

# Run gesture controller only (no API)
uv run python3 gesture_main.py

# Run with API + WebSocket server
uv run python3 gesture_main.py --api

# Run in dry-run mode (detects gestures, logs them, does not send keystrokes)
uv run python3 gesture_main.py --dry-run

# Run mock mode (no Leap sensor required)
ARM_MOCK=1 uv run python3 gesture_main.py --dry-run
```

---

## Code Style

- Python 3.10+, type hints on all function signatures.
- `async def` for everything that touches I/O, the event loop, or waits.
- Dataclasses over plain dicts for structured data (`GestureDefinition`, `GestureState`).
- No global mutable state outside of `GestureRegistry`. Registry is a singleton via dependency injection, not a module-level global.
- Logging via Python `logging` module, not `print`. Log level `DEBUG` for frame-by-frame events, `INFO` for gesture fires, `WARNING` for missed detections.
- All `pyautogui` calls wrapped in try/except — a failed keystroke must never crash the gesture loop.
- Keep `gesture_main.py` under 60 lines. Wiring only, no logic.

---

## What NOT to Touch

- `leap/` — read-only. Do not modify the sensor stack.
- `arm/` — read-only. The uArm controller is a separate concern.
- `main.py` — the existing uArm entry point. Do not modify.
- `config.py` — append new constants at the bottom only. Do not restructure.

---

## Phase 2 Hooks (scaffold now, implement later)

- `WebSocketEmitter.emit()` should broadcast the gesture event JSON to all connected clients. Scaffold the method with a `# TODO Phase 2` comment and a `logger.debug` call so it is traceable without doing anything yet.
- The Chrome extension will connect to `ws://localhost:8765/ws`. Document this in a comment inside `ws/handler.py`.
- Canva-specific actions will be new `GestureDefinition` entries with `action_fn` calling `WebSocketEmitter` instead of `LocalEmitter`. No changes to registry structure needed.

---

## Definition of Done

A task is complete when:
1. The gesture fires correctly in dry-run mode with logged output.
2. `GET /gestures` returns the gesture in the API response.
3. `PATCH /gestures/{name}` with `{"enabled": false}` stops the gesture from firing.
4. The WebSocket `/ws` broadcasts the event when the gesture fires.
5. No existing `leap/` or `arm/` tests are broken.
