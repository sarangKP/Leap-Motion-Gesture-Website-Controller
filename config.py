# Leap sensor
HAND_STALE_S = 0.25   # seconds — hand data older than this treated as stale

# Gesture detection thresholds
GESTURE_SWIPE_VELOCITY    = 700.0   # mm/s — minimum X velocity for swipe
GESTURE_DEBOUNCE_FRAMES   = 4       # frames detect_fn must stay True before firing
GESTURE_PINCH_HOLD_S      = 1.0     # seconds pinch must be sustained for fullscreen
GESTURE_DOUBLE_SWIPE_WIN  = 0.5     # seconds window for double-swipe detection
GESTURE_COOLDOWN_SWIPE    = 1.5    # seconds cooldown after next/prev
GESTURE_COOLDOWN_FULLSCREEN = 2.0   # seconds cooldown after fullscreen toggle
GESTURE_COOLDOWN_JUMP     = 2.0     # seconds cooldown after first/last jump
GESTURE_PINCH_THRESHOLD   = 0.75    # pinch_strength to consider "pinching"

# LibreOffice UNO socket (used with --uno flag)
UNO_HOST = "localhost"
UNO_PORT = 2002

# API server
API_HOST = "127.0.0.1"
API_PORT = 8765
WS_PATH  = "/ws"

# Fullscreen key — change per application
# PowerPoint: "f5"  |  LibreOffice: "f5"  |  Browser: "f"
FULLSCREEN_KEY = "f5"
