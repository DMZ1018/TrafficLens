"""Benchmark YOLO11n / YOLO11s throughput on the demo clip with the full counting pipeline.

Example:
    python scripts/benchmark.py --frames 150 --models yolo11n.pt yolo11s.pt --cpu
"""
from __future__ import annotations

import argparse
import gc
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from ultralytics import YOLO  # noqa: E402

from trafficlens.config import load_config  # noqa: E402
from trafficlens.pipeline import model_display_name, resolve_model, run_analysis  # noqa: E402

BG = "#0B1220"
PANEL = "#111A2E"
FG = "#E5E7EB"
MUTED = "#94A3B8"
GRID = "#1E293B"


def main() -> None:
    parser = argparse.ArgumentParser(description="TrafficLens model benchmark")
    parser.add_argument("--source", default=str(ROOT / "assets" / "vehicles_720p.mp4"))
    parser.add_argument("--config", default=str(ROOT / "configs" / "highway_demo.yaml"))
    parser.add_argument("--models", nargs="+", default=["yolo11n.pt", "yolo11s.pt"])
    parser.add_argument("--frames", type=int, default=150)
    parser.add_argument("--imgsz", type=int, default=960)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--cpu", action="store_true", help="Also benchmark the first model on CPU")
    parser.add_argument("--out", default=str(ROOT / "outputs" / "benchmark"))
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    runs: list[tuple[str, str, str]] = [(m, args.device, "GPU") for m in args.models]
    if args.cpu:
        runs.append((args.models[0], "cpu", "CPU"))

    rows = []
    raw_frames: list = []
    import cv2

    cap = cv2.VideoCapture(args.source)
    idx = 0
    while len(raw_frames) < 40:
        ok, frame = cap.read()
        if not ok:
            break
        if idx % 3 == 0:
            raw_frames.append(frame)
        idx += 1
    cap.release()

    for model_name, device, tag in runs:
        cfg = load_config(args.config)
        cfg.model = model_name
        cfg.device = device
        cfg.imgsz = args.imgsz
        cfg.draw.ticker = False  # keep the benchmark focused on core pipeline

        resolved = resolve_model(model_name)
        probe = YOLO(resolved)
        params_m = sum(p.numel() for p in probe.model.parameters()) / 1e6
        weights_mb = Path(resolved).stat().st_size / 1e6 if Path(resolved).exists() else float("nan")
        del probe
        gc.collect()

        print(f"[benchmark] {model_name} on {tag} ({args.frames} frames, imgsz {args.imgsz}) ...")
        result = run_analysis(
            args.source,
            cfg,
            output_dir=None,
            save_video=False,
            max_frames=args.frames,
        )
        meta = result["meta"]
        summary = result["summary"]

        # Isolated forward-pass throughput (no tracker, no drawing).
        network_fps = float("nan")
        if raw_frames:
            import time

            from trafficlens.pipeline import _sync_cuda, resolve_device

            dev = resolve_device(device)
            net = YOLO(resolved)
            for warm in raw_frames[:2]:
                net.predict(warm, imgsz=args.imgsz, device=dev, verbose=False)
            _sync_cuda(dev)
            t0 = time.perf_counter()
            for frame in raw_frames:
                net.predict(frame, imgsz=args.imgsz, device=dev, conf=0.25, verbose=False)
            _sync_cuda(dev)
            network_fps = round(len(raw_frames) / max(time.perf_counter() - t0, 1e-9), 1)
            del net
            gc.collect()

        row = {
            "run": f"{model_display_name(model_name)} · {tag}",
            "model": model_name,
            "device_tag": tag,
            "device": meta["device"],
            "frames": meta["frames"],
            "imgsz": meta["imgsz"],
            "params_m": round(params_m, 2),
            "weights_mb": round(weights_mb, 2),
            "pipeline_fps": meta["pipeline_fps"],
            "inference_fps": meta["inference_fps"],
            "network_fps": network_fps,
            "elapsed_s": meta["elapsed_s"],
            "total_events": summary["total"],
            "toward": summary["by_direction"].get("toward", 0),
            "away": summary["by_direction"].get("away", 0),
            "speed_samples": summary.get("speed_stats", {}).get("count", 0),
        }
        rows.append(row)
        print(
            f"  -> {row['pipeline_fps']} pipeline FPS | {row['inference_fps']} tracking inference FPS | "
            f"{row['network_fps']} pure-net FPS | {row['elapsed_s']} s | events {row['total_events']} ({row['toward']} toward / {row['away']} away)"
        )
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass

    df = pd.DataFrame(rows)
    csv_path = out_dir / "benchmark.csv"
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    with open(out_dir / "benchmark.json", "w", encoding="utf-8") as fh:
        json.dump(rows, fh, ensure_ascii=False, indent=2)

    # Chart
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), dpi=150, gridspec_kw={"width_ratios": [1.15, 1]})
    fig.patch.set_facecolor(BG)
    fig.subplots_adjust(left=0.07, right=0.97, top=0.82, bottom=0.2, wspace=0.25)
    fig.suptitle(f"TrafficLens · 推理性能对比（前 {args.frames} 帧，imgsz {args.imgsz}）", color=FG, fontsize=15, fontweight="bold", x=0.07, ha="left", y=0.95)

    ax = axes[0]
    ax.set_facecolor(PANEL)
    colors = ["#22D3EE", "#A78BFA", "#F59E0B"]
    bars = ax.bar(df["run"], df["pipeline_fps"], color=[colors[i % len(colors)] for i in range(len(df))], width=0.56)
    for bar, val in zip(bars, df["pipeline_fps"]):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(df["pipeline_fps"]) * 0.02, f"{val:.1f}", ha="center", va="bottom", color=FG, fontsize=10.5, fontweight="bold")
    ax.set_ylabel("Pipeline FPS（含绘制）", color=MUTED, fontsize=10)
    ax.set_ylim(0, max(df["pipeline_fps"]) * 1.2)
    ax.tick_params(colors=MUTED, labelsize=9.5, length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.grid(True, axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)

    ax2 = axes[1]
    ax2.set_facecolor(PANEL)
    net_vals = df["network_fps"].fillna(0).to_numpy()
    bars2 = ax2.bar(df["run"], net_vals, color=[colors[i % len(colors)] for i in range(len(df))], width=0.56, alpha=0.88)
    for bar, val in zip(bars2, net_vals):
        ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(net_vals) * 0.02, f"{val:.1f}", ha="center", va="bottom", color=FG, fontsize=10.5, fontweight="bold")
    ax2.set_ylabel("纯模型前向 FPS（不含跟踪/绘制）", color=MUTED, fontsize=10)
    ax2.set_ylim(0, max(net_vals) * 1.2)
    ax2.tick_params(colors=MUTED, labelsize=9.5, length=0)
    for spine in ax2.spines.values():
        spine.set_visible(False)
    ax2.grid(True, axis="y", color=GRID, linewidth=0.8)
    ax2.set_axisbelow(True)

    chart_path = out_dir / "benchmark.png"
    fig.savefig(chart_path, facecolor=BG)
    plt.close(fig)

    print()
    print(df[["run", "params_m", "weights_mb", "pipeline_fps", "inference_fps", "network_fps", "elapsed_s", "total_events"]].to_string(index=False))
    print(f"\nSaved: {csv_path}\nSaved: {chart_path}")


if __name__ == "__main__":
    main()