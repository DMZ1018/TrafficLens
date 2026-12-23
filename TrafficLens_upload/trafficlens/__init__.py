"""TrafficLens: vehicle counting, direction/speed analytics on top of Ultralytics YOLO."""

__version__ = "1.0.0"

from .config import Config, LineSpec, SpeedZoneSpec, load_config  # noqa: F401
from .counter import Detection, LineCounter  # noqa: F401