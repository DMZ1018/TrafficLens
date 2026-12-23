"""Stateful multi-line, bidirectional vehicle counter with dual-line speed traps.

The counter is deliberately decoupled from Ultralytics / OpenCV so that its
geometry and state machine can be unit-tested with synthetic tracks.
"""
from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass, field

import numpy as np

from .config import Config, LineSpec


@dataclass
class Detection:
    """One tracked detection for the current frame (pixel coordinates)."""

    track_id: int | None
    class_name: str
    confidence: float
    xyxy: tuple[float, float, float, float]

    @property
    def center(self) -> tuple[float, float]:
        x1, y1, x2, y2 = self.xyxy
        return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)


@dataclass
class TrackState:
    track_id: int
    xyxy: tuple[float, float, float, float]
    confidence: float
    center: tuple[float, float]
    smooth: tuple[float, float]
    class_hist: deque
    trail: deque
    first_frame: int
    last_frame: int
    gap: int = 1
    prev_smooth: tuple[float, float] | None = None
    last_sides: dict[str, float] = field(default_factory=dict)
    crossed: dict[str, dict] = field(default_factory=dict)
    speed_kmh: float | None = None
    overspeed: bool = False

    @property
    def class_name(self) -> str:
        """Majority vote over recent frames, tie-broken by the latest frame."""
        if not self.class_hist:
            return "vehicle"
        counts = Counter(self.class_hist)
        best = max(counts.values())
        for cls in reversed(self.class_hist):
            if counts[cls] == best:
                return cls
        return self.class_hist[-1]


def orientation(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
    """Signed area of triangle (a, b, c): >0 means c is left of a->b."""
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


class LineCounter:
    """Tracks vehicle states over time and counts signalised line crossings."""

    def __init__(self, config: Config, width: int, height: int, fps: float = 25.0) -> None:
        self.config = config
        self.width = int(width)
        self.height = int(height)
        self.fps = float(fps) if fps and fps > 0 else 25.0

        # Normalized line coordinates -> pixel coordinates for this frame size.
        self.geometry: dict[str, tuple[LineSpec, tuple[float, float], tuple[float, float]]] = {}
        for spec in config.lines:
            a = (spec.start[0] * self.width, spec.start[1] * self.height)
            b = (spec.end[0] * self.width, spec.end[1] * self.height)
            self.geometry[spec.id] = (spec, a, b)

        self.tracks: dict[int, TrackState] = {}
        self.events: list[dict] = []
        self.speeds: list[float] = []
        self.recent_crossings: deque = deque(maxlen=64)

        self.total = 0
        self.by_class: dict[str, int] = {cls: 0 for cls in config.classes}
        self.by_direction: dict[str, int] = {}

        self.line_stats: dict[str, dict] = {}
        for spec in config.lines:
            if not spec.count:
                continue
            dirs = list(dict.fromkeys([spec.a2b_label, spec.b2a_label]))
            for d in dirs:
                self.by_direction.setdefault(d, 0)
            self.line_stats[spec.id] = {
                "total": 0,
                "by_direction": {d: 0 for d in dirs},
                "by_class": {c: 0 for c in config.classes},
                "by_direction_class": {d: {c: 0 for c in config.classes} for d in dirs},
            }

    # ------------------------------------------------------------------ update
    def update(self, frame_idx: int, timestamp: float, detections: list[Detection]) -> list[dict]:
        """Consume tracked detections for one frame and return newly created events."""
        new_events: list[dict] = []
        alpha = float(self.config.line_smooth)

        for det in detections:
            if det.track_id is None:
                continue
            tid = int(det.track_id)
            if tid < 0:
                continue
            cx, cy = det.center
            state = self.tracks.get(tid)

            if state is None:
                state = TrackState(
                    track_id=tid,
                    xyxy=det.xyxy,
                    confidence=float(det.confidence),
                    center=(cx, cy),
                    smooth=(cx, cy),
                    class_hist=deque([det.class_name], maxlen=9),
                    trail=deque(maxlen=int(self.config.trail_length)),
                    first_frame=frame_idx,
                    last_frame=frame_idx,
                )
                state.trail.append((cx, cy))
                for lid, (_, a, b) in self.geometry.items():
                    state.last_sides[lid] = orientation(a, b, (cx, cy))
                self.tracks[tid] = state
                continue

            prev = state.smooth
            gap = frame_idx - state.last_frame
            smooth = (prev[0] + alpha * (cx - prev[0]), prev[1] + alpha * (cy - prev[1]))

            state.prev_smooth = prev
            state.smooth = smooth
            state.center = (cx, cy)
            state.xyxy = det.xyxy
            state.confidence = float(det.confidence)
            state.class_hist.append(det.class_name)
            state.trail.append((cx, cy))
            state.last_frame = frame_idx
            state.gap = gap

            # Re-appearance after a long gap: re-seed side signs to avoid phantom crossings.
            if gap > 6:
                for lid, (_, a, b) in self.geometry.items():
                    state.last_sides[lid] = orientation(a, b, smooth)
                continue

            for lid, (spec, a, b) in self.geometry.items():
                if lid in state.crossed:
                    continue
                side = orientation(a, b, smooth)
                if abs(side) < 1e-7:
                    continue  # sitting exactly on the line: wait for a clear side
                prev_side = state.last_sides.get(lid, 0.0)
                if abs(prev_side) < 1e-7:
                    state.last_sides[lid] = side
                    continue
                if (prev_side > 0) == (side > 0):
                    state.last_sides[lid] = side
                    continue

                # Candidate sign change: make sure the intersection lies on segment A-B.
                oa = orientation(prev, smooth, a)
                ob = orientation(prev, smooth, b)
                if oa * ob > 0:
                    state.last_sides[lid] = side
                    continue

                denom = prev_side - side
                t = prev_side / denom if abs(denom) > 1e-9 else 0.5
                t = min(1.0, max(0.0, t))
                point = (prev[0] + t * (smooth[0] - prev[0]), prev[1] + t * (smooth[1] - prev[1]))
                a2b = prev_side < 0.0 < side

                rec = {"frame": int(frame_idx), "time_s": float(timestamp), "point": point, "a2b": bool(a2b)}
                state.crossed[lid] = rec
                state.last_sides[lid] = side

                if spec.count:
                    self._record_count(state, spec, rec, det, new_events)

        if frame_idx > 0 and frame_idx % 150 == 0:
            stale = [tid for tid, st in self.tracks.items() if frame_idx - st.last_frame > 450]
            for tid in stale:
                del self.tracks[tid]

        return new_events

    # --------------------------------------------------------------- counting
    def _record_count(self, state: TrackState, spec: LineSpec, rec: dict, det: Detection, out: list[dict]) -> None:
        cls = state.class_name
        direction = spec.a2b_label if rec["a2b"] else spec.b2a_label

        speed: float | None = None
        overspeed = False
        zone_id: str | None = None
        for zone in self.config.speed_zones:
            if zone.second_line != spec.id:
                continue
            first = state.crossed.get(zone.first_line)
            if first is None:
                continue
            dt = rec["time_s"] - first["time_s"]
            if 0.05 < dt <= self.config.max_speed_gap_s:
                candidate = zone.distance_m / dt * 3.6
                # Guard against impossible values caused by corrupted tracks.
                if candidate <= zone.limit_kmh * 2.5:
                    speed = candidate
                    overspeed = candidate > zone.limit_kmh
                    zone_id = zone.id

        if speed is not None:
            state.speed_kmh = speed
            state.overspeed = overspeed
            self.speeds.append(speed)

        event = {
            "event_id": len(self.events) + 1,
            "frame": int(rec["frame"]),
            "time_s": round(float(rec["time_s"]), 3),
            "track_id": int(state.track_id),
            "class_name": cls,
            "confidence": round(float(det.confidence), 3),
            "line_id": spec.id,
            "line_name": spec.name,
            "direction": direction,
            "speed_kmh": round(speed, 1) if speed is not None else None,
            "overspeed": bool(overspeed) if speed is not None else False,
            "zone_id": zone_id,
            "x": round(float(rec["point"][0]), 1),
            "y": round(float(rec["point"][1]), 1),
        }
        self.events.append(event)

        self.total += 1
        self.by_class[cls] = self.by_class.get(cls, 0) + 1
        self.by_direction[direction] = self.by_direction.get(direction, 0) + 1

        ls = self.line_stats[spec.id]
        ls["total"] += 1
        ls["by_direction"][direction] = ls["by_direction"].get(direction, 0) + 1
        ls["by_class"][cls] = ls["by_class"].get(cls, 0) + 1
        dclass = ls["by_direction_class"].setdefault(direction, {})
        dclass[cls] = dclass.get(cls, 0) + 1

        self.recent_crossings.append(
            {
                "frame": int(rec["frame"]),
                "point": rec["point"],
                "color": spec.color,
                "text": f"+1 {cls}",
                "event_id": event["event_id"],
            }
        )
        out.append(event)

    # ---------------------------------------------------------------- summary
    def summary(self, meta: dict | None = None) -> dict:
        speeds = np.asarray(self.speeds, dtype=float) if self.speeds else np.zeros(0, dtype=float)
        speed_stats: dict = {"count": 0}
        if speeds.size:
            speed_stats = {
                "count": int(speeds.size),
                "mean_kmh": round(float(speeds.mean()), 1),
                "median_kmh": round(float(np.median(speeds)), 1),
                "p95_kmh": round(float(np.percentile(speeds, 95)), 1),
                "min_kmh": round(float(speeds.min()), 1),
                "max_kmh": round(float(speeds.max()), 1),
                "overspeed_count": int(sum(1 for e in self.events if e.get("overspeed"))),
            }

        return {
            "meta": meta or {},
            "total": int(self.total),
            "by_direction": {k: int(v) for k, v in self.by_direction.items()},
            "by_class": {k: int(v) for k, v in self.by_class.items()},
            "line_stats": self.line_stats,
            "speed_stats": speed_stats,
            "event_count": len(self.events),
        }