"""
Shared ctypes bindings for libLeapC.so (Ultraleap Gemini v5).
Structs mirror LeapC.h with #pragma pack(1) — sizes verified against header.
Import `lib` plus whichever structs/constants you need.
"""

import ctypes
import sys

if sys.platform == "win32":
    _LIB_PATH = r"C:\Program Files\Ultraleap\LeapSDK\lib\x64\LeapC.dll"
elif sys.platform == "darwin":
    _LIB_PATH = "/Applications/Ultraleap Hand Tracking.app/Contents/LeapSDK/lib/libLeapC.dylib"
else:
    _LIB_PATH = "/usr/lib/x86_64-linux-gnu/libLeapC.so"

try:
    lib = ctypes.CDLL(_LIB_PATH)
except OSError as _e:
    raise RuntimeError(
        f"Ultraleap driver not installed — {_LIB_PATH} not found.\n"
        "Install Ultraleap Gemini: Steam (Windows) or archive.org/details/Leapmotion-drivers"
    ) from _e

# ── Structs ──────────────────────────────────────────────────────────────────

class Vec3(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("x", ctypes.c_float), ("y", ctypes.c_float), ("z", ctypes.c_float)]

class Quat(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("x", ctypes.c_float), ("y", ctypes.c_float),
                ("z", ctypes.c_float), ("w", ctypes.c_float)]

class Bone(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("prev_joint", Vec3), ("next_joint", Vec3),
                ("width", ctypes.c_float), ("rotation", Quat)]

class Digit(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("finger_id", ctypes.c_int32), ("bones", Bone * 4),
                ("is_extended", ctypes.c_uint32)]

class Palm(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("position",            Vec3),
        ("stabilized_position", Vec3),
        ("velocity",            Vec3),
        ("normal",              Vec3),
        ("width",               ctypes.c_float),
        ("direction",           Vec3),
        ("orientation",         Quat),
    ]

class Hand(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("id",             ctypes.c_uint32),
        ("flags",          ctypes.c_uint32),
        ("type",           ctypes.c_int32),   # 0=Left  1=Right
        ("confidence",     ctypes.c_float),
        ("visible_time",   ctypes.c_uint64),
        ("pinch_distance", ctypes.c_float),
        ("grab_angle",     ctypes.c_float),
        ("pinch_strength", ctypes.c_float),
        ("grab_strength",  ctypes.c_float),
        ("palm",           Palm),
        ("digits",         Digit * 5),
        ("arm",            Bone),
    ]

class FrameHeader(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("reserved", ctypes.c_void_p),
                ("frame_id",  ctypes.c_int64),
                ("timestamp", ctypes.c_int64)]

class TrackingEvent(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("info",              FrameHeader),
        ("tracking_frame_id", ctypes.c_int64),
        ("nHands",            ctypes.c_uint32),
        ("pHands",            ctypes.POINTER(Hand)),
        ("framerate",         ctypes.c_float),
    ]

class ConnectionMessage(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("size",      ctypes.c_uint32),
        ("type",      ctypes.c_int32),
        ("pointer",   ctypes.c_void_p),   # union of event pointers
        ("device_id", ctypes.c_uint32),
    ]

# ── Constants ─────────────────────────────────────────────────────────────────

eLeapRS_Success            = 0
eLeapEventType_Connection  = 1
eLeapEventType_Tracking    = 0x100

# ── Function signatures ───────────────────────────────────────────────────────

lib.LeapCreateConnection.restype  = ctypes.c_int
lib.LeapCreateConnection.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]

lib.LeapOpenConnection.restype    = ctypes.c_int
lib.LeapOpenConnection.argtypes   = [ctypes.c_void_p]

lib.LeapPollConnection.restype    = ctypes.c_int
lib.LeapPollConnection.argtypes   = [ctypes.c_void_p, ctypes.c_uint32,
                                      ctypes.POINTER(ConnectionMessage)]

lib.LeapCloseConnection.restype   = None
lib.LeapCloseConnection.argtypes  = [ctypes.c_void_p]

lib.LeapDestroyConnection.restype  = None
lib.LeapDestroyConnection.argtypes = [ctypes.c_void_p]
