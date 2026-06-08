"""Synthetic hand-frame source for ARM_MOCK=1 — lets the gesture loop run without a Leap sensor."""

import math
import time

_START = time.monotonic()


def _mock_hand() -> dict:
    t = time.monotonic() - _START
    # Slow oscillation so swipe/pinch thresholds are rarely crossed by accident —
    # enough signal to exercise the loop in dry-run without spamming fires.
    return {
        "type": "Right",
        "x": 200.0 * math.sin(t * 0.5), "y": 200.0, "z": 50.0,
        "vx": 100.0 * math.cos(t * 0.5), "vy": 0.0, "vz": 0.0,
        "pinch": 0.0, "grab": 0.0, "fingers": [],
    }


def get_primary_hand() -> dict:
    return _mock_hand()


def get_hands() -> list:
    return [_mock_hand()]
