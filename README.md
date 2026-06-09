# Leap Gesture Controller

Control presentations with hand gestures using an **Ultraleap / Leap Motion LM-010** sensor.

Swipe right → next slide. Swipe left → previous slide. Pinch and hold → toggle fullscreen.

Works with **LibreOffice Impress** (local, via keystrokes or UNO API), **PowerPoint** (via keystrokes), and **browser-based presentations** like Canva and Google Slides (via a browser extension).

---

## Table of Contents

- [Requirements](#requirements)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Modes of Operation](#modes-of-operation)
- [Architecture](#architecture)
- [File Structure](#file-structure)
- [Gestures](#gestures)
- [Configuration](#configuration)
- [REST API](#rest-api)
- [Browser Extension](#browser-extension)
- [Platform Notes](#platform-notes)
- [Adding a New Gesture](#adding-a-new-gesture)

---

## Requirements

- Python 3.10+
- [uv](https://github.com/astral-sh/uv) package manager
- Ultraleap Gemini v5 driver installed and tracking service running
- Leap Motion LM-010 sensor

### Driver installation

| Platform | Source |
|---|---|
| Linux | Wayback Machine `.deb` — search for `ultraleap-hand-tracking-service` |
| Windows | [Steam](https://store.steampowered.com/app/2002550) or [archive.org/details/Leapmotion-drivers](https://archive.org/details/Leapmotion-drivers) |
| macOS | [archive.org/details/Leapmotion-drivers](https://archive.org/details/Leapmotion-drivers) |

---

## Installation

```bash
git clone <repo>
cd Leap_controller
uv sync
```

All Python dependencies (`fastapi`, `uvicorn`, `pyautogui`, `websockets`) are installed automatically by `uv sync`.

**Verify sensor access:**
```bash
uv run python3 -c "from leap import open_connection; print('OK')"
```

---

## Quick Start

### Keystroke mode — PowerPoint, any presentation app

```bash
uv run python3 gesture_main.py --xlib
```

Swipe and pinch gestures send arrow keys / F5 to whatever window has focus. Works with PowerPoint, Keynote, LibreOffice, and any app that responds to keyboard shortcuts.

### LibreOffice Impress via UNO (direct API control)

```bash
# Terminal 1 — start Impress with UNO socket open
soffice --impress yourfile.pptx \
  --accept="socket,host=localhost,port=2002;urp;StarOffice.ServiceManager"

# Terminal 2 — gesture controller
uv run python3 gesture_main.py --uno --xlib
```

### Web presentations (Canva, Google Slides)

```bash
uv run python3 gesture_main.py --xlib --api
```

Then load the browser extension (see [Browser Extension](#browser-extension)).

### Dry run — no sensor required

```bash
ARM_MOCK=1 uv run python3 gesture_main.py --dry-run
```

Simulates hand events from a mock source and logs what would fire — no hardware or keystrokes needed.

---

## Modes of Operation

| Flag combination | Emitter | How it works |
|---|---|---|
| *(none)* | `LocalEmitter` | Auto-detects key sender (ydotool on Wayland, pyautogui elsewhere) |
| `--xlib` | `LocalEmitter` | Forces pyautogui — reliable for X11/XWayland apps |
| `--uno --xlib` | `UNOEmitter` | Direct LibreOffice API in edit mode; `XSlideShowController` in slideshow mode |
| `--api` | any + API server | Runs FastAPI + WebSocket server alongside the gesture loop |
| `--dry-run` | `LocalEmitter` | Logs gestures, no keystrokes sent |
| `ARM_MOCK=1` | any | Replaces sensor with synthetic hand source |

Flags compose freely: `--uno --xlib --api` is valid.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Leap Sensor                          │
│                     (LM-010 hardware)                       │
└───────────────────────────┬─────────────────────────────────┘
                            │ libLeapC (C API, ctypes)
                            ▼
┌─────────────────────────────────────────────────────────────┐
│  leap/reader.py  —  background poll thread @ ~115 Hz        │
│  Parses palm position, velocity, pinch, finger bones        │
│  Thread-safe: get_primary_hand() / get_hands()              │
└───────────────────────────┬─────────────────────────────────┘
                            │ dict per hand, 60 Hz
                            ▼
┌─────────────────────────────────────────────────────────────┐
│  gesture/loop.py  —  GestureLoop (async, 60 Hz)             │
│  Calls detector.step() each frame                           │
└───────────────────────────┬─────────────────────────────────┘
                            │ list of FiredGesture
                            ▼
┌─────────────────────────────────────────────────────────────┐
│  gesture/detector.py  —  GestureDetector                    │
│  One GestureStateMachine per gesture                        │
│  IDLE → ACTIVE (debounce) → FIRED → COOLDOWN → IDLE        │
└───────────────────────────┬─────────────────────────────────┘
                            │ gesture name + action_fn
                            ▼
┌───────────────────────────────────────────────────────────────────────────┐
│                          Emitter (pluggable)                              │
├─────────────────┬──────────────────────┬──────────────────────────────────┤
│  LocalEmitter   │    UNOEmitter        │  (WebSocketEmitter — Phase 2)    │
│  ─────────────  │    ──────────────    │  ────────────────────────────    │
│  pyautogui  ──► │  Edit mode:          │  Broadcasts JSON over WS         │
│  arrow keys     │    setCurrentPage    │  to browser extension            │
│  to focused     │  Slideshow mode:     │                                  │
│  window         │    XSlideShowCtrl    │                                  │
│                 │    gotoNextSlide()   │                                  │
└────────┬────────┴──────────┬───────────┴──────────────────────────────────┘
         │                   │
         ▼                   ▼
  OS keystroke        LibreOffice Impress
  (any app)           (socket localhost:2002)
```

### The sensor-to-action bridge

Every 16.7 ms (60 Hz), `GestureLoop` calls `get_primary_hand()` which returns a snapshot dict:

```python
{
  'type': 'Right',          # or 'Left'
  'x', 'y', 'z': float,     # palm position in mm
  'vx', 'vy', 'vz': float,  # palm velocity in mm/s
  'pinch': float,            # 0.0–1.0 pinch strength
  'grab': float,             # 0.0–1.0 grab strength
  'fingers': [...]           # bone joint positions per digit
}
```

This dict is passed to every registered `detect_fn`. A detect function is a pure predicate — it returns `True` if the gesture condition is met this frame, `False` otherwise. The `GestureStateMachine` requires the predicate to return `True` for `GESTURE_DEBOUNCE_FRAMES` (4) consecutive frames before marking the gesture as fired, then enforces a cooldown before it can fire again.

When a gesture fires, the loop calls `emitter.emit(name, action_fn)`. The `action_fn` is a closure that captures the emitter and calls the right method (`press("right")`, `next_slide()`, etc.).

### Dependency inversion

`GestureLoop` depends only on `AbstractEmitter` — it never imports pyautogui, `uno`, or websockets. Swapping from keystroke mode to UNO mode is done entirely in `gesture_main.py` by constructing a different emitter and registry.

---

## File Structure

```
Leap_controller/
│
├── gesture_main.py          # Entry point — CLI arg parsing, wires emitter + registry + loop
├── config.py                # All tunable constants (thresholds, cooldowns, ports)
│
├── leap/                    # Ultraleap sensor stack — READ ONLY
│   ├── leapc.py             # ctypes bindings for libLeapC (structs, function sigs, platform path)
│   ├── reader.py            # Background poll thread, thread-safe public API
│   └── __init__.py          # Re-exports: open_connection, get_primary_hand, get_hands, …
│
├── gesture/
│   ├── loop.py              # GestureLoop — async 60 Hz main loop
│   ├── detector.py          # GestureDetector — steps all state machines each frame
│   ├── state_machine.py     # GestureStateMachine — IDLE/ACTIVE/FIRED/COOLDOWN FSM
│   ├── registry.py          # GestureRegistry — dict of GestureDefinition, keyed by name
│   ├── definition.py        # GestureDefinition dataclass — name, detect_fn, action_fn, cooldown_s
│   ├── mock_source.py       # Synthetic hand source for ARM_MOCK=1 testing
│   │
│   ├── gestures/
│   │   ├── __init__.py      # build_default_registry(emitter) — keystroke mode gesture set
│   │   ├── swipe.py         # make_swipe_gesture() — velocity threshold detector + key press action
│   │   ├── pinch_hold.py    # make_pinch_hold_gesture() — sustained pinch detector + toggle action
│   │   ├── uno_gestures.py  # build_uno_registry(emitter) — UNO mode gesture set
│   │   └── double_swipe.py  # DoubleSwipeGesture factory (available, not enabled by default)
│   │
│   └── emitter/
│       ├── base.py          # AbstractEmitter ABC — emit(), connect(), disconnect()
│       ├── local.py         # LocalEmitter — delegates to AbstractKeySender
│       ├── keysend.py       # AbstractKeySender + PyAutoGuiKeySender + WaylandToolKeySender
│       │                    # select_key_sender() auto-detects the right backend at startup
│       ├── uno_emitter.py   # UNOEmitter — UNO socket for edit mode, XSlideShowController for slideshow
│       └── websocket.py     # WebSocketEmitter — Phase 2 scaffold, broadcasts gesture JSON
│
├── api/
│   ├── server.py            # build_app(loop) — FastAPI app factory, wires WS broadcast
│   ├── routes/
│   │   ├── gestures.py      # GET/PATCH /gestures, POST /gestures/{name}/trigger
│   │   └── status.py        # GET /health, GET /status
│   └── ws/
│       └── handler.py       # ConnectionManager + websocket_endpoint — /ws broadcast path
│
└── extension/
    ├── chrome/              # Chrome Manifest V3 extension
    │   ├── manifest.json
    │   ├── background.js    # Service worker — WS client, relays to active tab
    │   └── content.js       # Injected into Canva/Slides — dispatches keyboard events
    └── firefox/             # Firefox Manifest V2 extension (persistent background page)
        ├── manifest.json
        ├── background.js    # Same logic, uses browser.* API
        └── content.js       # Same content script
```

---

## Gestures

| Name | Trigger | Action | Cooldown |
|---|---|---|---|
| `next_slide` | Right-hand swipe right, `vx > 700 mm/s` | Right arrow / UNO next | 1.5 s |
| `prev_slide` | Right-hand swipe left, `vx < -700 mm/s` | Left arrow / UNO prev | 1.5 s |
| `fullscreen_toggle` | Pinch held ≥ 1.0 s | F5 / Escape toggle (keystroke) or `pres.start()`/`end()` (UNO) | 2.0 s |

All three gestures respond to the **right hand only**. If no right hand is detected the detect function returns `False`.

---

## Configuration

All constants live in `config.py`. Edit values there — no code changes elsewhere needed.

```python
# Sensor
HAND_STALE_S = 0.25           # seconds — hand data older than this is treated as absent

# Detection thresholds
GESTURE_SWIPE_VELOCITY  = 700.0   # mm/s  — minimum palm velocity to count as a swipe
GESTURE_DEBOUNCE_FRAMES = 4       # frames detect_fn must stay True before gesture fires
GESTURE_PINCH_HOLD_S    = 1.0     # seconds pinch must be sustained
GESTURE_PINCH_THRESHOLD = 0.75    # 0–1 pinch_strength minimum

# Cooldowns
GESTURE_COOLDOWN_SWIPE      = 1.5   # seconds after next/prev fires
GESTURE_COOLDOWN_FULLSCREEN = 2.0   # seconds after fullscreen toggle

# Keys
FULLSCREEN_KEY = "f5"   # change to "f" for Keynote, browser apps

# LibreOffice UNO
UNO_HOST = "localhost"
UNO_PORT = 2002

# API server
API_HOST = "127.0.0.1"
API_PORT = 8765
WS_PATH  = "/ws"
```

---

## REST API

Start with `--api` to enable the server on `http://127.0.0.1:8765`.

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Liveness check — `{"status": "ok"}` |
| `GET` | `/status` | Loop state, emitter type, sensor FPS |
| `GET` | `/gestures` | List all gestures with enabled state and cooldown |
| `PATCH` | `/gestures/{name}` | Update `enabled` (bool) and/or `cooldown_s` (float) |
| `POST` | `/gestures/{name}/trigger` | Manually fire a gesture (useful for testing) |
| `WS` | `/ws` | WebSocket — broadcasts `{"event":"gesture_fired","gesture":"...","timestamp":...}` |

**Examples:**

```bash
# Check sensor connection
curl http://localhost:8765/status

# Disable next_slide
curl -X PATCH http://localhost:8765/gestures/next_slide \
     -H 'Content-Type: application/json' \
     -d '{"enabled": false}'

# Manually fire prev_slide
curl -X POST http://localhost:8765/gestures/prev_slide/trigger

# Watch gesture events in real time
websocat ws://localhost:8765/ws
```

---

## Browser Extension

For Canva, Google Slides, and other browser-based presentations. The gesture controller broadcasts all gesture events over WebSocket; the extension relays them to the active tab as keyboard events.

### Loading in Firefox

1. Start the gesture controller: `uv run python3 gesture_main.py --xlib --api`
2. Open `about:debugging` → This Firefox → Load Temporary Add-on
3. Select `extension/firefox/manifest.json`
4. Open a Canva or Google Slides presentation

### Loading in Chrome

1. Open `chrome://extensions` → enable Developer mode → Load unpacked
2. Select the `extension/chrome/` directory

### How the bridge works

```
Gesture fires
     │
     ▼
GestureLoop.notify_fired(name)
     │
     ▼
ConnectionManager.broadcast_fired(name)   ← api/ws/handler.py
     │  JSON over WebSocket /ws
     ▼
background.js (extension service worker / background page)
     │  chrome.tabs.sendMessage / browser.tabs.sendMessage
     ▼
content.js (injected into presentation tab)
     │  KeyboardEvent dispatch on document.activeElement
     ▼
Canva / Google Slides handles arrow key → slide advances
```

### Supported sites

| Site | Next/Prev | Fullscreen toggle |
|---|---|---|
| Canva | ✓ ArrowRight / ArrowLeft | Not supported — browser security blocks `requestFullscreen()` from synthetic events |
| Google Slides | ✓ ArrowRight / ArrowLeft | Not supported |

---

## Platform Notes

### Linux (Wayland)

On a GNOME Wayland session, `select_key_sender()` picks **ydotool** or **wtype** over pyautogui. For apps running as X11/XWayland (LibreOffice launched with `GDK_BACKEND=x11`), force pyautogui with `--xlib`:

```bash
# ydotool requires the input group
sudo usermod -aG input $USER   # then re-login (or use newgrp input for the current shell)

# LibreOffice must run as X11 for UNO + xlib mode
GDK_BACKEND=x11 soffice --impress yourfile.pptx \
  --accept="socket,host=localhost,port=2002;urp;StarOffice.ServiceManager"

uv run python3 gesture_main.py --uno --xlib
```

### Windows

No special flags needed. `select_key_sender()` auto-picks pyautogui (Win32 backend). The Leap driver installs as a Windows service and starts automatically.

```bash
python gesture_main.py --api
```

### macOS

Same as Windows — pyautogui is auto-selected. Grant Accessibility permissions to the terminal app when prompted (System Preferences → Security & Privacy → Accessibility).

---

## Adding a New Gesture

All gesture logic lives in `gesture/gestures/`. The pattern:

**1. Write a factory function** in a new file (e.g. `gesture/gestures/my_gesture.py`):

```python
from gesture.definition import GestureDefinition
from gesture.emitter.local import LocalEmitter
from config import GESTURE_COOLDOWN_SWIPE

def make_my_gesture(name: str, emitter: LocalEmitter) -> GestureDefinition:
    def detect(primary_hand, all_hands) -> bool:
        # return True when the gesture condition is met this frame
        if primary_hand is None:
            return False
        return primary_hand.get("grab", 0.0) > 0.9

    async def action_fn():
        await emitter.press("space")

    return GestureDefinition(
        name=name,
        detect_fn=detect,
        action_fn=action_fn,
        cooldown_s=GESTURE_COOLDOWN_SWIPE,
        description="Full grab -> space",
    )
```

**2. Register it** in `gesture/gestures/__init__.py`:

```python
from gesture.gestures.my_gesture import make_my_gesture

def build_default_registry(emitter):
    return GestureRegistry([
        ...existing gestures...,
        make_my_gesture("my_gesture", emitter),
    ])
```

The gesture now appears in `GET /gestures`, can be toggled via `PATCH /gestures/my_gesture`, and broadcasts over `/ws` when fired. No other files need changing.
