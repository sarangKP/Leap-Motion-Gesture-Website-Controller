"""
Leap Motion reader — libLeapC.so (Ultraleap Gemini v5).

Polls the LeapC C API in a background thread and exposes the latest frame
data via a thread-safe public API.

Leap coordinate frame (sensor face UP, desktop mounting):
  X = lateral  (+right)
  Y = height   (+up)
  Z = depth    (+toward user)
"""

import ctypes
import time
import threading

from leap.leapc import (
    lib,
    Hand, TrackingEvent, ConnectionMessage,
    eLeapRS_Success, eLeapEventType_Connection, eLeapEventType_Tracking,
)
from config import HAND_STALE_S

# ── Shared state ──────────────────────────────────────────────────────────────

_lock            = threading.Lock()
_latest_hands    = []
_latest_primary  = None
_connected       = False
_leap_fps        = 0.0
_last_frame_time = 0.0
_running         = False

# Consecutive poll-error threshold before treating the sensor as disconnected.
_ERR_THRESHOLD = 10


def _parse_hand(h: Hand) -> dict:
    pos = h.palm.position
    vel = h.palm.velocity
    # Copy bone joint positions out of the LeapC buffer into plain tuples.
    # LeapC invalidates pHands memory on the next LeapPollConnection call,
    # so we must not store ctypes references beyond this function.
    fingers = []
    for d in range(5):
        digit = h.digits[d]
        bones = [
            (
                (digit.bones[b].prev_joint.x,
                 digit.bones[b].prev_joint.y,
                 digit.bones[b].prev_joint.z),
                (digit.bones[b].next_joint.x,
                 digit.bones[b].next_joint.y,
                 digit.bones[b].next_joint.z),
            )
            for b in range(4)
        ]
        fingers.append({"bones": bones, "extended": bool(digit.is_extended)})
    return {
        'type':    'Right' if h.type == 1 else 'Left',
        'x': pos.x, 'y': pos.y, 'z': pos.z,
        'vx': vel.x, 'vy': vel.y, 'vz': vel.z,
        'pinch':   h.pinch_strength,
        'grab':    h.grab_strength,
        'fingers': fingers,
    }


def _poll_loop(conn):
    global _latest_hands, _latest_primary, _connected, _leap_fps, _last_frame_time
    msg       = ConnectionMessage()
    err_count = 0
    try:
        while _running:
            rc = lib.LeapPollConnection(conn, 100, ctypes.byref(msg))
            if rc != eLeapRS_Success:
                err_count += 1
                if err_count >= _ERR_THRESHOLD:
                    # Sensor likely disconnected — clear stale data.
                    with _lock:
                        _latest_hands   = []
                        _latest_primary = None
                    time.sleep(0.05)
                continue
            err_count = 0

            if msg.type == eLeapEventType_Connection:
                with _lock:
                    _connected = True

            elif msg.type == eLeapEventType_Tracking and msg.pointer:
                evt = ctypes.cast(
                    msg.pointer, ctypes.POINTER(TrackingEvent)
                ).contents
                hands = [_parse_hand(evt.pHands[i]) for i in range(evt.nHands)]
                primary = None
                for hand in hands:
                    if primary is None or hand['type'] == 'Right':
                        primary = hand
                now = time.monotonic()
                with _lock:
                    _latest_hands    = hands
                    _latest_primary  = primary
                    _leap_fps        = evt.framerate
                    _last_frame_time = now
    finally:
        with _lock:
            _latest_hands   = []
            _latest_primary = None


# ── Public API ────────────────────────────────────────────────────────────────

def open_connection():
    """Connect to the Ultraleap tracking service. Returns a connection handle."""
    global _running
    conn = ctypes.c_void_p(0)
    rc = lib.LeapCreateConnection(None, ctypes.byref(conn))
    if rc != eLeapRS_Success:
        raise RuntimeError(
            f"LeapCreateConnection failed (rc={rc}). "
            "Is ultraleap-hand-tracking-service running?"
        )
    rc = lib.LeapOpenConnection(conn)
    if rc != eLeapRS_Success:
        lib.LeapDestroyConnection(conn)
        raise RuntimeError(f"LeapOpenConnection failed (rc={rc})")
    _running = True
    threading.Thread(target=_poll_loop, args=(conn,), daemon=True).start()
    return conn


def close_connection(conn):
    """Shut down the tracking connection."""
    global _running
    _running = False
    try:
        lib.LeapCloseConnection(conn)
        lib.LeapDestroyConnection(conn)
    except Exception:
        pass


def is_connected() -> bool:
    """True once the service has acknowledged the connection."""
    with _lock:
        return _connected


def get_fps() -> float:
    """Tracking frame rate reported by the service (Hz)."""
    with _lock:
        return _leap_fps


def get_hands() -> list:
    """Return copy of latest hand list. Empty if no hands or sensor stale."""
    with _lock:
        if time.monotonic() - _last_frame_time > HAND_STALE_S and _last_frame_time > 0:
            return []
        return list(_latest_hands)


def get_primary_hand():
    """Return primary hand (prefers Right), or None if no hands / sensor stale."""
    with _lock:
        if time.monotonic() - _last_frame_time > HAND_STALE_S and _last_frame_time > 0:
            return None
        return _latest_primary
