"""Dark-themed analytical dashboard for TrafficLens results (matplotlib)."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager

BG = "#0B1220"
PANEL = "#111A2E"
FG = "#E5E7EB"
MUTED = "#94A3B8"
GRID = "#1E293B"
DANGER = "#FB7185"

CLASS_COLORS = {
    "car": "#22D3EE",
    "truck": "#F59E0B",
    "bus": "#F472B6",
    "motorcycle": "#34D399",
}
CLASS_LABELS = {
    "car": "轿车 car",
    "truck": "卡车 truck",
    "bus": "客车 bus",
    "motorcycle": "摩托车 motorcycle",
}
DIR_COLORS = {"toward": "#22D3EE", "away": "#A78BFA"}
DIR_LABELS = {"toward": "驶向镜头 toward", "away": "驶离镜头 away"}


def _pick_cjk_font() -> str | None:
    available = {f.name for f in font_manager.fontManager.ttflist}
    for cand in ["Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "Source Han Sans SC", "WenQuanYi Micro Hei", "PingFang SC"]:
        if cand in available:
            return cand
    return None


def _style_axis(ax) -> None:
    ax.set_facecolor(PANEL)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(colors=MUTED, labelsize=9.5, length=0)
    ax.grid(True, color=GRID, linewidth=0.8, alpha=0.9)
    ax.set_axisbelow(True)


def make_charts(events: list[dict], summary: dict, out_dir: str | Path, speed_limit: float | None = None) -> Path:
    """Render a 2x2 dashboard PNG and return its path."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    font = _pick_cjk_font()
    plt.rcParams["font.sans-serif"] = ([font] if font else []) + ["DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    meta = summary.get("meta", {})
    total = int(summary.get("total", 0))
    duration = float(meta.get("duration_s") or (events[-1]["time_s"] if events else 1.0) or 1.0)

    fig = plt.figure(figsize=(14, 9), dpi=150, facecolor=BG)
    fig.subplots_adjust(left=0.075, right=0.955, top=0.875, bottom=0.075, wspace=0.26, hspace=0.36)

    fig.text(0.05, 0.955, "TrafficLens · 车流分析看板", color=FG, fontsize=19, fontweight="bold", ha="left")
    subtitle = f"{meta.get('model_label', 'YOLO')}  ·  {total} 辆  ·  {duration:.1f} 秒  ·  {meta.get('pipeline_fps', 0):.1f} FPS"
    fig.text(0.955, 0.958, subtitle, color=MUTED, fontsize=10, ha="right")

    # ---------------------------------------------------------- 1. direction donut
    ax1 = fig.add_subplot(2, 2, 1)
    ax1.set_facecolor(BG)
    ax1.set_title("行驶方向分布", color=FG, fontsize=14, fontweight="bold", loc="left", pad=16)
    toward = int(summary.get("by_direction", {}).get("toward", 0))
    away = int(summary.get("by_direction", {}).get("away", 0))
    if total > 0:
        values, labels, colors = [], [], []
        for key, val in (("toward", toward), ("away", away)):
            if val > 0:
                values.append(val)
                labels.append(DIR_LABELS[key])
                colors.append(DIR_COLORS[key])
        wedges, _ = ax1.pie(
            values,
            colors=colors,
            startangle=90,
            counterclock=False,
            wedgeprops=dict(width=0.34, edgecolor=BG, linewidth=4),
        )
        for wedge, val, label in zip(wedges, values, labels):
            ang = np.deg2rad((wedge.theta1 + wedge.theta2) / 2.0)
            x, y = 1.24 * np.cos(ang), 1.24 * np.sin(ang)
            ha = "left" if x > 0.25 else ("right" if x < -0.25 else "center")
            ax1.text(x, y, f"{label}\n{val} 辆 · {val / total * 100:.1f}%", ha=ha, va="center", color=FG, fontsize=10.5)
        ax1.text(0, 0.08, str(total), ha="center", va="center", color=FG, fontsize=32, fontweight="bold")
        ax1.text(0, -0.19, "总车次", ha="center", va="center", color=MUTED, fontsize=10.5)
        ax1.set_xlim(-1.9, 1.9)
        ax1.set_ylim(-1.45, 1.45)
        ax1.axis("off")
    else:
        ax1.text(0.5, 0.5, "暂无计数事件", ha="center", va="center", color=MUTED, fontsize=14, transform=ax1.transAxes)
        ax1.axis("off")

    # ---------------------------------------------------------------- 2. class bar
    ax2 = fig.add_subplot(2, 2, 2)
    _style_axis(ax2)
    ax2.grid(True, axis="x", color=GRID, linewidth=0.8)
    ax2.grid(False, axis="y")
    ax2.set_title("车型分布", color=FG, fontsize=14, fontweight="bold", loc="left", pad=16)
    by_class = summary.get("by_class", {})
    order = sorted(by_class.keys(), key=lambda c: by_class.get(c, 0))
    labels = [CLASS_LABELS.get(c, c) for c in order]
    vals = [int(by_class.get(c, 0)) for c in order]
    colors = [CLASS_COLORS.get(c, "#94A3B8") for c in order]
    y_pos = np.arange(len(order))
    bars = ax2.barh(y_pos, vals, color=colors, height=0.58, alpha=0.95, zorder=3)
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(labels, color=FG, fontsize=10.5)
    max_v = max(vals) if vals else 1
    ax2.set_xlim(0, max(1, max_v) * 1.24)
    for bar, val in zip(bars, vals):
        ax2.text(bar.get_width() + max(0.15, max_v * 0.025), bar.get_y() + bar.get_height() / 2, str(val), va="center", color=FG, fontsize=11, fontweight="bold")
    ax2.tick_params(axis="x", colors=MUTED)
    ax2.tick_params(axis="y", length=0)

    # ----------------------------------------------------------- 3. cumulative flow
    ax3 = fig.add_subplot(2, 2, 3)
    _style_axis(ax3)
    ax3.set_title("累计车流量曲线", color=FG, fontsize=14, fontweight="bold", loc="left", pad=16)
    ax3.set_xlabel("时间（秒）", color=MUTED, fontsize=10)
    ax3.set_ylabel("累计车次", color=MUTED, fontsize=10)
    if events:
        times_all = sorted(e["time_s"] for e in events)
        x_all = [0.0] + times_all
        y_all = list(range(0, len(times_all) + 1))
        ax3.fill_between(x_all, y_all, step="post", color="#22D3EE", alpha=0.12, zorder=2)
        ax3.step(x_all, y_all, where="post", color=FG, linewidth=2.2, label="合计 total", zorder=4)
        for key in ("toward", "away"):
            ts = sorted(e["time_s"] for e in events if e["direction"] == key)
            if ts:
                ax3.step([0.0] + ts, list(range(0, len(ts) + 1)), where="post", color=DIR_COLORS[key], linewidth=1.8, alpha=0.95, label=DIR_LABELS[key], zorder=3)
        ax3.set_xlim(0, max(duration, times_all[-1]) * 1.02)
        ax3.set_ylim(0, len(times_all) * 1.16 + 0.5)
        leg = ax3.legend(loc="upper left", frameon=False, fontsize=9, labelcolor=MUTED)
        for text in leg.get_texts():
            text.set_color(MUTED)
    else:
        ax3.text(0.5, 0.5, "暂无计数事件", ha="center", va="center", color=MUTED, fontsize=13, transform=ax3.transAxes)

    # -------------------------------------------------- 4. speed / flow histogram
    ax4 = fig.add_subplot(2, 2, 4)
    _style_axis(ax4)
    ax4.grid(True, axis="y", color=GRID, linewidth=0.8)
    ax4.grid(False, axis="x")
    speeds = [e["speed_kmh"] for e in events if e.get("speed_kmh") is not None]
    if speeds:
        s = np.asarray(speeds, dtype=float)
        stats = summary.get("speed_stats", {})
        ax4.set_title("车速分布（双虚拟线圈估算）", color=FG, fontsize=14, fontweight="bold", loc="left", pad=16)
        ax4.set_xlabel("估算车速（km/h）", color=MUTED, fontsize=10)
        ax4.set_ylabel("车辆数", color=MUTED, fontsize=10)
        bins = min(14, max(5, int(np.sqrt(s.size)) + 4))
        ax4.hist(s, bins=bins, color="#22D3EE", alpha=0.88, edgecolor=BG, linewidth=1.4, zorder=3)
        if speed_limit:
            ax4.axvline(speed_limit, color=DANGER, linestyle="--", linewidth=1.6, zorder=4)
            ax4.text(speed_limit, ax4.get_ylim()[1] * 0.95, f" 限速 {speed_limit:.0f} km/h", color=DANGER, fontsize=9.5, va="top")
        info = f"均值 {stats.get('mean_kmh', 0):.1f} km/h  ·  样本 {stats.get('count', len(speeds))} 辆"
        if stats.get("overspeed_count"):
            info += f"  ·  超速 {stats['overspeed_count']} 辆"
        ax4.text(0.99, 0.95, info, transform=ax4.transAxes, ha="right", va="top", color=MUTED, fontsize=9.5)
    else:
        ax4.set_title("车流量时间分布（每 2 秒）", color=FG, fontsize=14, fontweight="bold", loc="left", pad=16)
        ax4.set_xlabel("时间（秒）", color=MUTED, fontsize=10)
        ax4.set_ylabel("车次", color=MUTED, fontsize=10)
        if events:
            n_bins = max(1, int(np.ceil(duration / 2.0)))
            counts, edges = np.histogram([e["time_s"] for e in events], bins=n_bins, range=(0, n_bins * 2.0))
            ax4.bar(edges[:-1] + 1.0, counts, width=1.6, color="#22D3EE", alpha=0.88, zorder=3)
        else:
            ax4.text(0.5, 0.5, "暂无计数事件", ha="center", va="center", color=MUTED, fontsize=13, transform=ax4.transAxes)

    out_path = out_dir / "dashboard.png"
    fig.savefig(out_path, facecolor=BG)
    plt.close(fig)
    return out_path