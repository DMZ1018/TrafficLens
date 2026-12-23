"""TrafficLens configuration objects and YAML loader."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

import yaml

DEFAULT_CLASSES = ["car", "motorcycle", "bus", "truck"]

# COCO class ids used by Ultralytics detection models.
COCO_CLASS_IDS = {
    "person": 0,
    "bicycle": 1,
    "car": 2,
    "motorcycle": 3,
    "airplane": 4,
    "bus": 5,
    "train": 6,
    "truck": 7,
}


@dataclass
class LineSpec:
    """A virtual counting line defined in normalized image coordinates."""

    id: str
    name: str
    start: tuple[float, float]
    end: tuple[float, float]
    count: bool = True
    draw: bool = True
    dashed: bool = False
    color: str = "#22D3EE"
    a2b_label: str = "A2B"
    b2a_label: str = "B2A"
    short_name: str = ""

    def __post_init__(self) -> None:
        self.start = (float(self.start[0]), float(self.start[1]))
        self.end = (float(self.end[0]), float(self.end[1]))
        if not self.short_name:
            self.short_name = self.name


@dataclass
class SpeedZoneSpec:
    """Dual-line speed trap: speed = distance / (t_second_line - t_first_line)."""

    id: str
    first_line: str
    second_line: str
    distance_m: float = 20.0
    limit_kmh: float = 100.0
    name: str = ""

    def __post_init__(self) -> None:
        self.distance_m = float(self.distance_m)
        self.limit_kmh = float(self.limit_kmh)
        if not self.name:
            self.name = self.id


@dataclass
class DrawConfig:
    boxes: bool = True
    labels: bool = True
    trails: bool = True
    hud: bool = True
    ticker: bool = True
    line_labels: bool = True
    speed_refs: bool = True


@dataclass
class Config:
    model: str = "yolo11n.pt"
    tracker: str = "bytetrack.yaml"
    device: str = "auto"  # auto | cpu | 0
    imgsz: int = 960
    conf: float = 0.25
    iou: float = 0.5
    classes: list[str] = field(default_factory=lambda: list(DEFAULT_CLASSES))
    resize_width: int = 1280
    line_smooth: float = 0.55
    trail_length: int = 24
    max_speed_gap_s: float = 8.0
    draw: DrawConfig = field(default_factory=DrawConfig)
    lines: list[LineSpec] = field(default_factory=list)
    speed_zones: list[SpeedZoneSpec] = field(default_factory=list)

    @property
    def class_ids(self) -> list[int]:
        return [COCO_CLASS_IDS[c] for c in self.classes if c in COCO_CLASS_IDS]

    def line(self, line_id: str) -> LineSpec:
        for spec in self.lines:
            if spec.id == line_id:
                return spec
        raise KeyError(f"Unknown line id: {line_id}")

    def validate(self) -> None:
        ids = [line.id for line in self.lines]
        if len(ids) != len(set(ids)):
            raise ValueError(f"Duplicate line ids: {ids}")
        for zone in self.speed_zones:
            self.line(zone.first_line)
            self.line(zone.second_line)
            if zone.first_line == zone.second_line:
                raise ValueError(f"Speed zone {zone.id} uses the same line twice")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _build_dataclass(cls: type, data: dict[str, Any] | None):
    data = data or {}
    valid = {f.name for f in fields(cls)}
    return cls(**{k: v for k, v in data.items() if k in valid})


def default_demo_lines() -> tuple[list[LineSpec], list[SpeedZoneSpec]]:
    """Road geometry for the bundled highway demo video (16:9, normalized coords)."""
    lines = [
        LineSpec(
            id="left_far",
            name="Speed ref L",
            short_name="SPEED REF L",
            start=(0.29, 0.46),
            end=(0.425, 0.46),
            count=False,
            dashed=True,
            color="#FBBF24",
        ),
        LineSpec(
            id="left_gate",
            name="Left gate",
            short_name="LEFT GATE",
            start=(0.08, 0.60),
            end=(0.42, 0.60),
            color="#22D3EE",
            a2b_label="toward",
            b2a_label="away",
        ),
        LineSpec(
            id="right_near",
            name="Speed ref R",
            short_name="SPEED REF R",
            start=(0.545, 0.70),
            end=(0.99, 0.70),
            count=False,
            dashed=True,
            color="#FBBF24",
        ),
        LineSpec(
            id="right_gate",
            name="Right gate",
            short_name="RIGHT GATE",
            start=(0.55, 0.58),
            end=(0.98, 0.58),
            color="#A78BFA",
            a2b_label="toward",
            b2a_label="away",
        ),
    ]
    zones = [
        SpeedZoneSpec(id="left_speed", first_line="left_far", second_line="left_gate", distance_m=22.0, limit_kmh=100.0),
        SpeedZoneSpec(id="right_speed", first_line="right_near", second_line="right_gate", distance_m=22.0, limit_kmh=100.0),
    ]
    return lines, zones


def load_config(path: str | Path | None = None, overrides: dict[str, Any] | None = None) -> Config:
    data: dict[str, Any] = {}
    if path is not None:
        with open(path, "r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}

    draw = _build_dataclass(DrawConfig, data.get("draw"))
    lines = [LineSpec(**line) for line in data.get("lines", [])]
    zones = [SpeedZoneSpec(**zone) for zone in data.get("speed_zones", [])]
    if not lines:
        lines, zones = default_demo_lines()

    scalar = {k: v for k, v in data.items() if k not in {"draw", "lines", "speed_zones"}}
    cfg = Config(**scalar, draw=draw, lines=lines, speed_zones=zones)

    if overrides:
        for key, value in overrides.items():
            if value is None:
                continue
            if key in {"draw", "lines", "speed_zones"}:
                continue
            if hasattr(cfg, key):
                setattr(cfg, key, value)
    cfg.validate()
    return cfg