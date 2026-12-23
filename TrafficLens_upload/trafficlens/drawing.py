"""OpenCV renderer for TrafficLens: trails, virtual loops, flashes, boxes and HUD."""
from __future__ import annotations

from typing import TYPE_CHECKING

import cv2
import numpy as np

from .counter import LineCounter

if TYPE_CHECKING:
    from .config import Config


def hex_to_bgr(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    if len(value) != 6:
        return (235, 235, 235)
    r, g, b = int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)
    return (b, g, r)


CLASS_HEX = {
    "car": "#22D3EE",
    "truck": "#F59E0B",
    "bus": "#F472B6",
    "motorcycle": "#34D399",
}
CLASS_BGR = {k: hex_to_bgr(v) for k, v in CLASS_HEX.items()}
DEFAULT_CLASS_BGR = (235, 235, 235)

# Palette (BGR)
C_PANEL = (38, 24, 12)       # #0C1826 deep navy
C_WHITE = (247, 245, 242)
C_MUTED = (184, 163, 148)    # #94A3B8
C_DIM = (95, 80, 66)
C_ACCENT = hex_to_bgr("#22D3EE")
C_VIOLET = hex_to_bgr("#A78BFA")
C_WARN = hex_to_bgr("#F59E0B")
C_DANGER = hex_to_bgr("#FB7185")
C_DARK_TEXT = (39, 24, 17)


def class_color(name: str) -> tuple[int, int, int]:
    return CLASS_BGR.get(name, DEFAULT_CLASS_BGR)


def _fill_round_rect(img: np.ndarray, x1: int, y1: int, x2: int, y2: int, r: int, color) -> None:
    r = max(0, min(r, (x2 - x1) // 2, (y2 - y1) // 2))
    if r == 0:
        cv2.rectangle(img, (x1, y1), (x2, y2), color, -1)
        return
    cv2.rectangle(img, (x1 + r, y1), (x2 - r, y2), color, -1)
    cv2.rectangle(img, (x1, y1 + r), (x2, y2 - r), color, -1)
    for cx, cy in ((x1 + r, y1 + r), (x2 - r, y1 + r), (x1 + r, y2 - r), (x2 - r, y2 - r)):
        cv2.circle(img, (cx, cy), r, color, -1, cv2.LINE_AA)


def _dashed_line(img, p1, p2, color, thickness: int, dash: int, gap: int) -> None:
    p1 = np.asarray(p1, dtype=float)
    p2 = np.asarray(p2, dtype=float)
    length = float(np.linalg.norm(p2 - p1))
    if length < 1:
        return
    direction = (p2 - p1) / length
    pos = 0.0
    while pos < length:
        a = p1 + direction * pos
        b = p1 + direction * min(pos + dash, length)
        cv2.line(img, (int(round(a[0])), int(round(a[1]))), (int(round(b[0])), int(round(b[1]))), color, thickness, cv2.LINE_AA)
        pos += dash + gap


def _draw_chips(frame: np.ndarray, chips: list[dict]) -> None:
    if not chips:
        return
    overlay = frame.copy()
    for c in chips:
        cv2.rectangle(overlay, (c["x"], c["y"]), (c["x"] + c["w"], c["y"] + c["h"]), c["bg"], -1)
        if c.get("accent") is not None:
            cv2.rectangle(overlay, (c["x"], c["y"]), (c["x"] + c["accent_w"], c["y"] + c["h"]), c["accent"], -1)
    cv2.addWeighted(overlay, 0.80, frame, 0.20, 0, frame)
    for c in chips:
        cv2.putText(
            frame,
            c["text"],
            (c["x"] + c["pad_x"], c["y"] + c["h"] - c["pad_bottom"]),
            c["font"],
            c["font_scale"],
            c["fg"],
            c["thickness"],
            cv2.LINE_AA,
        )


# ------------------------------------------------------------------ components
def _draw_trails(frame: np.ndarray, counter: LineCounter, frame_idx: int, P) -> None:
    glow = None
    for state in counter.tracks.values():
        if frame_idx - state.last_frame > 12:
            continue
        pts = list(state.trail)
        if len(pts) < 2:
            continue
        if glow is None:
            glow = np.zeros_like(frame)
        base = class_color(state.class_name)
        n = len(pts)
        for i in range(1, n):
            fade = 0.28 + 0.72 * (i / (n - 1))
            col = (int(base[0] * fade), int(base[1] * fade), int(base[2] * fade))
            cv2.line(
                glow,
                (int(pts[i - 1][0]), int(pts[i - 1][1])),
                (int(pts[i][0]), int(pts[i][1])),
                col,
                max(2, P(3)),
                cv2.LINE_AA,
            )
    if glow is not None:
        cv2.addWeighted(frame, 1.0, glow, 0.95, 0, frame)


def _draw_lines(frame: np.ndarray, counter: LineCounter, cfg: "Config", P, font_scale: float) -> None:
    H, W = frame.shape[:2]
    # Soft glow under counting gates.
    glow = np.zeros_like(frame)
    for spec in cfg.lines:
        if not spec.draw or spec.dashed or not spec.count:
            continue
        _, a, b = counter.geometry[spec.id]
        cv2.line(glow, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), hex_to_bgr(spec.color), max(2, P(11)), cv2.LINE_AA)
    cv2.addWeighted(frame, 1.0, glow, 0.30, 0, frame)

    chips: list[dict] = []
    thickness = max(1, P(1))
    for spec in cfg.lines:
        if not spec.draw:
            continue
        if spec.dashed and not cfg.draw.speed_refs:
            continue
        _, a, b = counter.geometry[spec.id]
        color = hex_to_bgr(spec.color)
        pa = (int(round(a[0])), int(round(a[1])))
        pb = (int(round(b[0])), int(round(b[1])))

        if spec.dashed:
            _dashed_line(frame, pa, pb, color, max(1, P(2)), P(12), P(9))
        else:
            cv2.line(frame, pa, pb, color, max(2, P(3)), cv2.LINE_AA)
            for px, py in (pa, pb):
                cv2.circle(frame, (px, py), max(2, P(6)), (20, 14, 10), -1, cv2.LINE_AA)
                cv2.circle(frame, (px, py), max(2, P(4)), color, -1, cv2.LINE_AA)

        if not cfg.draw.line_labels:
            continue

        if spec.count and spec.id in counter.line_stats:
            stats = counter.line_stats[spec.id]
            d_a = stats["by_direction"].get(spec.a2b_label, 0)
            d_b = stats["by_direction"].get(spec.b2a_label, 0)
            text = f"{spec.short_name}  {spec.a2b_label.upper()} {d_a}  {spec.b2a_label.upper()} {d_b}"
            fs = font_scale * (0.44 if not spec.dashed else 0.40)
            fg = C_WHITE
            alpha_pad = P(7)
        else:
            dist = None
            for zone in cfg.speed_zones:
                if zone.first_line == spec.id or zone.second_line == spec.id:
                    dist = zone.distance_m
                    break
            text = spec.short_name if dist is None else f"{spec.short_name}  {dist:.0f} m"
            fs = font_scale * 0.40
            fg = (200, 185, 168)
            alpha_pad = P(6)

        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, fs, thickness)
        chip_h = th + P(11)
        chip_w = tw + alpha_pad * 2 + P(8)
        x = int(min(max(P(6), min(pa[0], pb[0]) + P(6)), W - chip_w - P(6)))
        y = int(min(max(P(6), pa[1] - chip_h - P(8)), H - chip_h - P(6)))
        chips.append(
            {
                "text": text,
                "x": x,
                "y": y,
                "w": chip_w,
                "h": chip_h,
                "bg": C_PANEL,
                "fg": fg,
                "accent": color,
                "accent_w": max(2, P(4)),
                "pad_x": alpha_pad + P(4),
                "pad_bottom": P(6),
                "font": cv2.FONT_HERSHEY_SIMPLEX,
                "font_scale": fs,
                "thickness": thickness,
            }
        )
    _draw_chips(frame, chips)


def _draw_flashes(frame: np.ndarray, counter: LineCounter, frame_idx: int, P, font_scale: float) -> None:
    active = []
    for c in counter.recent_crossings:
        age = frame_idx - c["frame"]
        if 0 <= age <= 16:
            active.append((c, age))
    if not active:
        return

    glow = np.zeros_like(frame)
    for c, age in active:
        t = age / 16.0
        color = hex_to_bgr(c["color"])
        col = (int(color[0] * (1 - 0.65 * t)), int(color[1] * (1 - 0.65 * t)), int(color[2] * (1 - 0.65 * t)))
        cx, cy = int(c["point"][0]), int(c["point"][1])
        cv2.circle(glow, (cx, cy), max(2, P(10 + 30 * t)), col, max(1, P(3)), cv2.LINE_AA)
        if age <= 9:
            cv2.circle(glow, (cx, cy), max(1, P(4)), col, -1, cv2.LINE_AA)
    cv2.addWeighted(frame, 1.0, glow, 0.9, 0, frame)

    for c, age in active:
        if age > 11:
            continue
        color = hex_to_bgr(c["color"])
        px = int(c["point"][0] + P(10))
        py = int(max(P(24), c["point"][1] - P(20) - P(22) * (age / 11.0)))
        fs = font_scale * 0.56
        cv2.putText(frame, c["text"], (px, py), cv2.FONT_HERSHEY_SIMPLEX, fs, (10, 10, 10), max(2, P(4)), cv2.LINE_AA)
        cv2.putText(frame, c["text"], (px, py), cv2.FONT_HERSHEY_SIMPLEX, fs, color, max(1, P(2)), cv2.LINE_AA)


def _draw_boxes(frame: np.ndarray, counter: LineCounter, cfg: "Config", frame_idx: int, P, font_scale: float) -> None:
    H, W = frame.shape[:2]
    chips: list[dict] = []
    thickness = max(1, P(1))
    for state in counter.tracks.values():
        if frame_idx - state.last_frame > 12:
            continue  # track lost by the tracker: fade it out instead of leaving ghosts
        x1, y1, x2, y2 = [int(round(v)) for v in state.xyxy]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(W - 1, x2), min(H - 1, y2)
        col = class_color(state.class_name)
        line_t = max(1, P(2))
        cv2.rectangle(frame, (x1, y1), (x2, y2), col, line_t, cv2.LINE_AA)

        # L-shaped corner accents for a crisper look.
        corner = max(P(8), int(min(x2 - x1, y2 - y1) * 0.22))
        thick = max(2, P(3))
        for px, py, dx, dy in ((x1, y1, 1, 1), (x2, y1, -1, 1), (x1, y2, 1, -1), (x2, y2, -1, -1)):
            cv2.line(frame, (px, py), (px + dx * corner, py), col, thick, cv2.LINE_AA)
            cv2.line(frame, (px, py), (px, py + dy * corner), col, thick, cv2.LINE_AA)

        if not cfg.draw.labels:
            continue
        text = f"#{state.track_id} {state.class_name} {state.confidence:.2f}"
        if state.speed_kmh is not None:
            text += f"  {state.speed_kmh:.0f} km/h"
        fs = font_scale * 0.44
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, fs, thickness)
        chip_h = th + P(10)
        chip_w = tw + P(12)
        cx = int(min(max(0, x1), W - chip_w - P(2)))
        cy = int(y1 - chip_h - P(3))
        if cy < 0:
            cy = int(min(H - chip_h, y1 + P(3)))
        bg = C_DANGER if state.overspeed else col
        fg = C_WHITE if state.overspeed else C_DARK_TEXT
        chips.append(
            {
                "text": text,
                "x": cx,
                "y": cy,
                "w": chip_w,
                "h": chip_h,
                "bg": bg,
                "fg": fg,
                "accent": None,
                "accent_w": 0,
                "pad_x": P(6),
                "pad_bottom": P(5),
                "font": cv2.FONT_HERSHEY_SIMPLEX,
                "font_scale": fs,
                "thickness": thickness,
            }
        )
    _draw_chips(frame, chips)


def _draw_hud(
    frame: np.ndarray,
    counter: LineCounter,
    cfg: "Config",
    model_label: str,
    fps: float,
    frame_idx: int,
    total_frames: int,
    device_label: str,
    P,
    font_scale: float,
) -> None:
    H, W = frame.shape[:2]
    x1, y1 = P(18), P(14)
    pw, ph = P(398), P(178)
    x2, y2 = x1 + pw, y1 + ph
    overlay = frame.copy()
    _fill_round_rect(overlay, x1, y1, x2, y2, P(12), C_PANEL)
    cv2.rectangle(overlay, (x1, y2 - P(4)), (x2, y2), (58, 44, 32), -1)
    progress = 1.0 if total_frames <= 0 else min(1.0, (frame_idx + 1) / float(total_frames))
    cv2.rectangle(overlay, (x1, y2 - P(4)), (x1 + int(pw * progress), y2), C_ACCENT, -1)
    cv2.addWeighted(overlay, 0.82, frame, 0.18, 0, frame)

    cv2.rectangle(frame, (x1, y1 + P(14)), (x1 + P(4), y1 + ph - P(16)), C_ACCENT, -1)
    t1 = max(1, P(1))

    # Title + model tag
    cv2.putText(frame, "TrafficLens", (x1 + P(16), y1 + P(36)), cv2.FONT_HERSHEY_DUPLEX, font_scale * 0.80, C_WHITE, max(2, P(2)), cv2.LINE_AA)
    tag = f"{model_label}  |  {cfg.imgsz}px"
    (tw, _), _ = cv2.getTextSize(tag, cv2.FONT_HERSHEY_SIMPLEX, font_scale * 0.44, t1)
    cv2.putText(frame, tag, (x2 - tw - P(14), y1 + P(33)), cv2.FONT_HERSHEY_SIMPLEX, font_scale * 0.44, C_MUTED, t1, cv2.LINE_AA)

    # Total
    cv2.putText(frame, "TOTAL VEHICLES", (x1 + P(16), y1 + P(58)), cv2.FONT_HERSHEY_SIMPLEX, font_scale * 0.40, C_MUTED, t1, cv2.LINE_AA)
    cv2.putText(frame, f"{counter.total}", (x1 + P(14), y1 + P(114)), cv2.FONT_HERSHEY_DUPLEX, font_scale * 1.62, C_WHITE, max(2, P(2)), cv2.LINE_AA)

    toward = counter.by_direction.get("toward", 0)
    away = counter.by_direction.get("away", 0)
    cv2.putText(frame, f"TOWARD  {toward}", (x1 + P(150), y1 + P(88)), cv2.FONT_HERSHEY_SIMPLEX, font_scale * 0.52, C_ACCENT, max(1, P(2)), cv2.LINE_AA)
    cv2.putText(frame, f"AWAY    {away}", (x1 + P(150), y1 + P(114)), cv2.FONT_HERSHEY_SIMPLEX, font_scale * 0.52, C_VIOLET, max(1, P(1)), cv2.LINE_AA)

    # Per-class breakdown
    classes = list(cfg.classes)
    if classes:
        row_x = x1 + P(18)
        usable = pw - P(32)
        step = usable / len(classes)
        for i, cls in enumerate(classes):
            cx = row_x + int(i * step)
            color = class_color(cls)
            cv2.circle(frame, (cx + P(4), y1 + P(136)), max(2, P(4)), color, -1, cv2.LINE_AA)
            label = f"{cls} {counter.by_class.get(cls, 0)}"
            cv2.putText(frame, label, (cx + P(12), y1 + P(141)), cv2.FONT_HERSHEY_SIMPLEX, font_scale * 0.42, C_WHITE, t1, cv2.LINE_AA)

    cv2.line(frame, (x1 + P(16), y1 + P(152)), (x2 - P(16), y1 + P(152)), C_DIM, 1, cv2.LINE_AA)

    left = f"FPS {fps:4.1f}   FRAME {frame_idx + 1}/{total_frames if total_frames > 0 else '--'}"
    cv2.putText(frame, left, (x1 + P(16), y1 + P(170)), cv2.FONT_HERSHEY_SIMPLEX, font_scale * 0.42, C_MUTED, t1, cv2.LINE_AA)
    if device_label:
        (dw, _), _ = cv2.getTextSize(device_label, cv2.FONT_HERSHEY_SIMPLEX, font_scale * 0.42, t1)
        cv2.putText(frame, device_label, (x2 - dw - P(14), y1 + P(170)), cv2.FONT_HERSHEY_SIMPLEX, font_scale * 0.42, C_MUTED, t1, cv2.LINE_AA)


def _draw_ticker(frame: np.ndarray, counter: LineCounter, P, font_scale: float) -> None:
    events = counter.events[-4:][::-1]
    if not events:
        return
    H, W = frame.shape[:2]
    t1 = max(1, P(1))
    x2 = W - P(18)
    w = P(282)
    x1 = x2 - w
    y1 = P(14)
    head_h = P(30)
    row_h = P(23)
    y2 = y1 + head_h + row_h * len(events) + P(8)

    overlay = frame.copy()
    _fill_round_rect(overlay, x1, y1, x2, y2, P(12), C_PANEL)
    cv2.addWeighted(overlay, 0.82, frame, 0.18, 0, frame)
    cv2.putText(frame, "RECENT EVENTS", (x1 + P(14), y1 + P(21)), cv2.FONT_HERSHEY_SIMPLEX, font_scale * 0.42, C_ACCENT, t1, cv2.LINE_AA)

    for i, ev in enumerate(events):
        yy = y1 + head_h + P(16) + i * row_h
        color = C_DANGER if ev.get("overspeed") else class_color(ev["class_name"])
        cv2.circle(frame, (x1 + P(18), yy - P(5)), max(2, P(3)), color, -1, cv2.LINE_AA)
        text = f"#{ev['track_id']} {ev['class_name']} {ev['direction']} +1"
        if ev.get("speed_kmh") is not None:
            text += f"  {ev['speed_kmh']:.0f} km/h"
        fg = C_DANGER if ev.get("overspeed") else C_WHITE
        cv2.putText(frame, text, (x1 + P(28), yy), cv2.FONT_HERSHEY_SIMPLEX, font_scale * 0.42, fg, t1, cv2.LINE_AA)


def _draw_watermark(frame: np.ndarray, P, font_scale: float) -> None:
    H, W = frame.shape[:2]
    text = "TrafficLens  |  Ultralytics YOLO  |  ByteTrack"
    fs = font_scale * 0.38
    t = max(1, P(1))
    (tw, _), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, fs, t)
    x = W - tw - P(16)
    y = H - P(12)
    cv2.putText(frame, text, (x + 1, y + 1), cv2.FONT_HERSHEY_SIMPLEX, fs, (0, 0, 0), t + 1, cv2.LINE_AA)
    cv2.putText(frame, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, fs, (225, 225, 225), t, cv2.LINE_AA)


def annotate_frame(
    frame: np.ndarray,
    counter: LineCounter,
    cfg: "Config",
    model_label: str,
    fps: float,
    frame_idx: int,
    total_frames: int,
    device_label: str = "",
) -> np.ndarray:
    """Draw all overlays on a copy of ``frame`` and return it."""
    frame = frame.copy()
    H, W = frame.shape[:2]
    sc = W / 1280.0

    def P(v: float) -> int:
        return max(1, int(round(v * sc)))

    if cfg.draw.trails:
        _draw_trails(frame, counter, frame_idx, P)
    _draw_lines(frame, counter, cfg, P, sc)
    _draw_flashes(frame, counter, frame_idx, P, sc)
    _draw_boxes(frame, counter, cfg, frame_idx, P, sc)
    if cfg.draw.hud:
        _draw_hud(frame, counter, cfg, model_label, fps, frame_idx, total_frames, device_label, P, sc)
    if cfg.draw.ticker:
        _draw_ticker(frame, counter, P, sc)
    _draw_watermark(frame, P, sc)
    return frame