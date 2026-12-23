"""Generate the system architecture diagram used in README / experiment report."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "images" / "architecture.png"

BG = "#0B1220"
PANEL = "#111A2E"
PANEL2 = "#0F1A30"
BORDER = "#24324A"
FG = "#E5E7EB"
MUTED = "#94A3B8"
CYAN = "#22D3EE"
VIOLET = "#A78BFA"
AMBER = "#F59E0B"
GREEN = "#34D399"
PINK = "#F472B6"


def box(ax, x, y, w, h, face=PANEL, edge=BORDER, lw=1.4, r=0.035, alpha=1.0, z=2):
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0.006,rounding_size={r}",
        facecolor=face,
        edgecolor=edge,
        linewidth=lw,
        alpha=alpha,
        zorder=z,
    )
    ax.add_patch(patch)
    return patch


def arrow(ax, x1, y1, x2, y2, color=MUTED, lw=1.8, style="-|>", rad=0.0, ls="-"):
    p = FancyArrowPatch(
        (x1, y1),
        (x2, y2),
        arrowstyle=style,
        mutation_scale=14,
        color=color,
        linewidth=lw,
        linestyle=ls,
        connectionstyle=f"arc3,rad={rad}",
        zorder=1,
    )
    ax.add_patch(p)


def main() -> None:
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(15, 8.2), dpi=150)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    ax.text(2.2, 95.2, "TrafficLens 系统架构", color=FG, fontsize=23, fontweight="bold", va="center")
    ax.text(97.8, 95.0, "Ultralytics YOLO11  ·  ByteTrack  ·  OpenCV  ·  Streamlit", color=MUTED, fontsize=10.5, ha="right", va="center")

    # ---------------------------------------------------------------- inputs
    box(ax, 2, 68, 19, 20, edge="#2B3B57")
    ax.text(3.6, 85.2, "输入层", color=CYAN, fontsize=11, fontweight="bold")
    ax.text(3.6, 80.6, "• 视频文件 / 摄像头", color=FG, fontsize=10.5)
    ax.text(3.6, 76.9, "• 1280×720 @ 25 fps", color=MUTED, fontsize=9.5)
    ax.text(3.6, 73.2, "• 支持 MP4 / MOV / AVI", color=MUTED, fontsize=9.5)

    box(ax, 2, 38, 19, 25, edge="#2B3B57")
    ax.text(3.6, 59.2, "配置层  configs/*.yaml", color=AMBER, fontsize=10.2, fontweight="bold")
    ax.text(3.6, 55.0, "• 模型 / 阈值 / imgsz", color=FG, fontsize=9.6)
    ax.text(3.6, 51.4, "• 虚拟线圈（归一化坐标）", color=FG, fontsize=9.6)
    ax.text(3.6, 47.8, "• 方向标签 a2b / b2a", color=FG, fontsize=9.6)
    ax.text(3.6, 44.2, "• 测速区间 distance_m / limit", color=FG, fontsize=9.6)
    ax.text(3.6, 40.6, "• 绘制与 HUD 开关", color=MUTED, fontsize=9.2)

    box(ax, 2, 9, 19, 23, edge="#2B3B57")
    ax.text(3.6, 27.2, "交互层", color=GREEN, fontsize=11, fontweight="bold")
    ax.text(3.6, 22.8, "• CLI: analyze / live", color=FG, fontsize=10)
    ax.text(3.6, 19.0, "• Streamlit 工作台", color=FG, fontsize=10)
    ax.text(3.6, 15.2, "• 单元测试 / 基准脚本", color=FG, fontsize=10)
    ax.text(3.6, 11.4, "• 可替换线圈参数实时重跑", color=MUTED, fontsize=9.2)

    # ------------------------------------------------------- detection + track
    box(ax, 26, 63, 30, 25, edge=CYAN, lw=1.8)
    ax.text(27.8, 83.8, "① 检测与跟踪", color=CYAN, fontsize=12, fontweight="bold")
    ax.text(27.8, 79.0, "Ultralytics YOLO11", color=FG, fontsize=13, fontweight="bold")
    ax.text(27.8, 74.8, "COCO 车辆类过滤：car / motorcycle", color=MUTED, fontsize=9.8)
    ax.text(27.8, 71.4, "bus / truck       imgsz 960, conf 0.25", color=MUTED, fontsize=9.8)
    ax.text(27.8, 67.4, "ByteTrack 多目标跟踪  →  track_id", color=GREEN, fontsize=10.4, fontweight="bold")

    # ------------------------------------------------------------ engine
    box(ax, 26, 28, 30, 28, edge=VIOLET, lw=1.8)
    ax.text(27.8, 52.2, "② 计数引擎  LineCounter", color=VIOLET, fontsize=12, fontweight="bold")
    ax.text(27.8, 47.6, "• 轨迹中心 EMA 平滑（α = 0.55）", color=FG, fontsize=9.8)
    ax.text(27.8, 44.0, "• 叉积符号 + 线段交点 → 越线判定", color=FG, fontsize=9.8)
    ax.text(27.8, 40.4, "• 方向判别（a2b / b2a）与防重复计数", color=FG, fontsize=9.8)
    ax.text(27.8, 36.8, "• 分车型 / 分车道 / 分方向统计", color=FG, fontsize=9.8)
    ax.text(27.8, 33.2, "• 双线圈时间差测速 + 超速标记", color=AMBER, fontsize=9.8, fontweight="bold")
    ax.text(27.8, 30.2, "纯 Python 状态机 · 可单元测试", color=MUTED, fontsize=8.8)

    # --------------------------------------------------------- render + analytics
    box(ax, 26, 2.5, 30, 21, edge=GREEN, lw=1.8)
    ax.text(27.8, 20.2, "③ 可视化与分析", color=GREEN, fontsize=12, fontweight="bold")
    ax.text(27.8, 15.8, "Renderer：检测框 / 轨迹 / 虚拟线圈", color=FG, fontsize=9.8)
    ax.text(27.8, 12.2, "越线闪光 + 计数 HUD + 事件滚动条", color=FG, fontsize=9.8)
    ax.text(27.8, 8.6, "Analytics：matplotlib 2×2 深色看板", color=FG, fontsize=9.8)
    ax.text(27.8, 5.2, "OpenCV + imageio-ffmpeg（H.264 转码）", color=MUTED, fontsize=8.8)

    # --------------------------------------------------------------- outputs
    box(ax, 62, 50, 36, 39, edge="#2B3B57")
    ax.text(63.8, 86.2, "④ 输出产物", color=CYAN, fontsize=12, fontweight="bold")
    items = [
        ("annotated.mp4", "H.264 标注视频：框 / 轨迹 / 线圈 / HUD", CYAN),
        ("events.csv", "逐事件：时间、轨迹 ID、车型、方向、车速", AMBER),
        ("summary.json", "聚合统计 + 运行元数据 + 配置快照", VIOLET),
        ("dashboard.png", "方向环图 / 车型条形图 / 累计曲线 / 车速分布", GREEN),
        ("benchmark.csv/png", "YOLO11n vs YOLO11s、GPU vs CPU 基准", PINK),
    ]
    yy = 80.6
    for name, desc, col in items:
        ax.add_patch(FancyBboxPatch((63.8, yy - 0.2), 0.5, 0.5, boxstyle="round,pad=0,rounding_size=0.1", facecolor=col, edgecolor=col, zorder=3))
        ax.text(65.0, yy + 0.7, name, color=FG, fontsize=10.8, fontweight="bold", va="center")
        ax.text(65.0, yy - 2.0, desc, color=MUTED, fontsize=9.2, va="center")
        yy -= 6.9

    box(ax, 62, 30, 36, 14, face=PANEL2, edge=GREEN, lw=1.5)
    ax.text(63.8, 40.2, "Streamlit 工作台", color=GREEN, fontsize=11.5, fontweight="bold")
    ax.text(63.8, 36.2, "上传视频 · 拖动调节线圈位置 / 标定距离 / 限速", color=FG, fontsize=9.8)
    ax.text(63.8, 32.6, "在线查看视频、指标卡、事件表并一键下载结果", color=MUTED, fontsize=9.6)

    box(ax, 62, 14, 36, 11, face=PANEL2, edge=BORDER)
    ax.text(63.8, 21.0, "关键指标（内置演示）", color=MUTED, fontsize=9.8, fontweight="bold")
    ax.text(63.8, 17.2, "10 辆次  |  toward 7 / away 3  |  6 个车速样本  |  40 FPS", color=FG, fontsize=10.5, fontweight="bold")

    # ---------------------------------------------------------------- arrows
    arrow(ax, 21.2, 78, 25.8, 77, color=CYAN, lw=2.2)
    arrow(ax, 21.2, 52, 25.8, 52, color=AMBER, lw=1.8, ls="--")
    arrow(ax, 41, 62.8, 41, 56.3, color=CYAN, lw=2.2)
    arrow(ax, 41, 27.8, 41, 23.9, color=VIOLET, lw=2.2)
    arrow(ax, 56.2, 69, 62.0, 69, color=MUTED, lw=1.6, rad=-0.08)
    arrow(ax, 56.2, 36.5, 61.8, 69, color=VIOLET, lw=1.6, rad=0.18)
    arrow(ax, 56.2, 15, 61.8, 15, color=GREEN, lw=1.6)
    arrow(ax, 80, 29.8, 80, 25.2, color=GREEN, lw=1.6, style="<|-|>")
    arrow(ax, 21.2, 20, 25.8, 15, color=GREEN, lw=1.6, ls="--")

    fig.subplots_adjust(left=0.01, right=0.99, top=0.98, bottom=0.02)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, facecolor=BG)
    plt.close(fig)
    print(f"Saved: {OUT}")


if __name__ == "__main__":
    main()