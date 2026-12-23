"""Geometry / state-machine unit tests for TrafficLens (no model needed)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from trafficlens.config import Config, LineSpec, SpeedZoneSpec  # noqa: E402
from trafficlens.counter import Detection, LineCounter  # noqa: E402


def make_config(with_speed: bool = True) -> Config:
    lines = [
        LineSpec(id="aux", name="Aux", start=(0.1, 0.3), end=(0.9, 0.3), count=False, dashed=True, color="#FBBF24"),
        LineSpec(id="gate", name="Gate", start=(0.1, 0.5), end=(0.9, 0.5), color="#22D3EE", a2b_label="down", b2a_label="up"),
    ]
    zones = [SpeedZoneSpec(id="zone", first_line="aux", second_line="gate", distance_m=10.0, limit_kmh=80.0)] if with_speed else []
    return Config(lines=lines, speed_zones=zones, trail_length=10)


def det(tid, x, y, cls="car", conf=0.9):
    return Detection(track_id=tid, class_name=cls, confidence=conf, xyxy=(x - 20, y - 20, x + 20, y + 20))


def test_downward_crossing_counts_once():
    cfg = make_config(with_speed=False)
    counter = LineCounter(cfg, 1000, 1000, fps=25)
    y = 460.0
    events = []
    for f in range(12):
        events += counter.update(f, f / 25, [det(1, 500, y)])
        y += 10.0  # crosses y=500 between frames 4 and 5
    # jitter back and forth across the line afterwards
    for f in range(12, 20):
        events += counter.update(f, f / 25, [det(1, 500, 480 if f % 2 else 520)])
    assert len(events) == 1
    assert events[0]["direction"] == "down"
    assert events[0]["class_name"] == "car"
    assert counter.total == 1
    assert counter.line_stats["gate"]["by_direction"] == {"down": 1, "up": 0}


def test_upward_crossing_direction():
    cfg = make_config(with_speed=False)
    counter = LineCounter(cfg, 1000, 1000, fps=25)
    events = []
    y = 560.0
    for f in range(15):
        events += counter.update(f, f / 25, [det(7, 400, y, cls="truck")])
        y -= 10.0
    assert len(events) == 1
    assert events[0]["direction"] == "up"
    assert events[0]["class_name"] == "truck"
    assert counter.by_class["truck"] == 1


def test_crossing_outside_segment_is_ignored():
    cfg = make_config(with_speed=False)
    counter = LineCounter(cfg, 1000, 1000, fps=25)
    events = []
    y = 460.0
    for f in range(12):
        events += counter.update(f, f / 25, [det(3, 950, y)])  # x beyond line end (0.9 * 1000)
        y += 10.0
    assert events == []
    assert counter.total == 0


def test_teleport_after_long_gap_is_ignored():
    cfg = make_config(with_speed=False)
    counter = LineCounter(cfg, 1000, 1000, fps=25)
    counter.update(0, 0.0, [det(5, 500, 470)])
    counter.update(1, 0.04, [det(5, 500, 475)])
    events = counter.update(20, 0.8, [det(5, 500, 530)])  # gap > 6 frames, appears below line
    assert events == []


def test_missing_track_id_is_skipped():
    cfg = make_config(with_speed=False)
    counter = LineCounter(cfg, 1000, 1000, fps=25)
    events = []
    y = 460.0
    for f in range(12):
        events += counter.update(f, f / 25, [det(None, 500, y)])
        y += 10.0
    assert events == []


def test_dual_line_speed_estimate_and_overspeed():
    cfg = make_config(with_speed=True)
    counter = LineCounter(cfg, 1000, 1000, fps=25)
    events = []
    # frame 0: y=290 (above aux at 300), frame 1: y=320 -> crosses aux
    y = 290.0
    for f in range(1, 16):
        events += counter.update(f - 1, (f - 1) / 25, [det(9, 500, y)])
        y += 30.0  # crosses gate y=500 between frame 7 (y=500? let's compute) and next
    assert len(events) == 1
    ev = events[0]
    assert ev["speed_kmh"] is not None
    assert ev["speed_kmh"] > 80.0
    assert ev["overspeed"] is True
    assert ev["zone_id"] == "zone"
    summary = counter.summary()
    assert summary["speed_stats"]["count"] == 1
    assert summary["speed_stats"]["overspeed_count"] == 1


def test_class_majority_vote_stabilises_flicker():
    cfg = make_config(with_speed=False)
    counter = LineCounter(cfg, 1000, 1000, fps=25)
    classes = ["car", "car", "car", "truck", "bus", "car", "car", "car", "car"]
    y = 450.0
    events = []
    for f, cls in enumerate(classes):
        events += counter.update(f, f / 25, [det(2, 500, y, cls=cls)])
        y += 12.0
    assert len(events) == 1
    assert events[0]["class_name"] == "car"