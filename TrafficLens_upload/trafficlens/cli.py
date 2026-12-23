"""Command-line interface for TrafficLens."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import load_config
from .pipeline import run_analysis


def _progress_printer(total_label: str = ""):
    state = {"last": -1}

    def cb(done: int, total: int) -> None:
        total = total or 0
        if total > 0:
            pct = int(done * 100 / total)
            if pct >= state["last"] + 10 or done == total:
                state["last"] = pct
                bar = "#" * (pct // 5) + "-" * (20 - pct // 5)
                print(f"\r  [{bar}] {pct:3d}%  frame {done}/{total}", end="", flush=True)
        elif done % 30 == 0:
            print(f"\r  frame {done}", end="", flush=True)

    return cb


def _apply_overrides(cfg, args) -> None:
    for key in ("model", "conf", "iou", "imgsz", "device", "resize_width"):
        val = getattr(args, key, None)
        if val is not None:
            setattr(cfg, key, val)


def _print_summary(result: dict) -> None:
    s = result["summary"]
    m = s["meta"]
    lines = s.get("line_stats", {})
    print()
    print("=" * 64)
    print("  TrafficLens analysis summary")
    print("=" * 64)
    print(f"  Source    : {m['source']}  ->  {m['width']}x{m['height']} @ {m['fps']} fps, {m['frames']} frames ({m['duration_s']}s)")
    print(f"  Model     : {m['model']} | {m['device']} | imgsz {m['imgsz']} | conf {m['conf']} | iou {m['iou']} | {m['tracker']}")
    print(f"  Speed     : {m['pipeline_fps']} pipeline FPS  ({m['inference_fps']} inference FPS, {m['elapsed_s']}s total)")
    print(f"  TOTAL     : {s['total']} vehicles")
    print(f"  Direction : " + " | ".join(f"{k} {v}" for k, v in s["by_direction"].items()))
    print(f"  Classes   : " + " | ".join(f"{k} {v}" for k, v in s["by_class"].items()))
    for line_id, st in lines.items():
        d = " | ".join(f"{k} {v}" for k, v in st["by_direction"].items())
        print(f"  Line [{line_id:<12}]: total {st['total']:>3}   {d}")
    sp = s.get("speed_stats", {})
    if sp.get("count"):
        print(f"  Speed est : n={sp['count']}  mean={sp['mean_kmh']} km/h  median={sp['median_kmh']}  p95={sp['p95_kmh']}  overspeed={sp['overspeed_count']}")
    paths = result.get("paths", {})
    if paths:
        print("  Outputs   :")
        for key, value in paths.items():
            print(f"    - {key:<10}: {value}")
    print("=" * 64)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trafficlens",
        description="TrafficLens: multi-line vehicle counting and speed analytics with Ultralytics YOLO + ByteTrack.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(p: argparse.ArgumentParser, default_output: str | None) -> None:
        p.add_argument("--source", default="0" if default_output is None else None, required=default_output is not None,
                       help="Video file path (or camera index for live mode)")
        p.add_argument("--config", default="configs/highway_demo.yaml", help="YAML configuration file")
        p.add_argument("--output", default=default_output, help="Output directory (annotated video, CSV, JSON, dashboard)")
        p.add_argument("--model", default=None, help="Override model, e.g. yolo11n.pt / yolo11s.pt")
        p.add_argument("--conf", type=float, default=None, help="Override confidence threshold")
        p.add_argument("--iou", type=float, default=None, help="Override NMS IoU threshold")
        p.add_argument("--imgsz", type=int, default=None, help="Override inference image size")
        p.add_argument("--device", default=None, help="Override device: auto / cpu / 0")
        p.add_argument("--resize-width", type=int, default=None, help="Downscale processing width (0 keeps original)")

    p_an = sub.add_parser("analyze", help="Analyze a video file and export video + CSV + JSON + charts")
    add_common(p_an, default_output="outputs/demo")
    p_an.add_argument("--max-frames", type=int, default=None, help="Process only the first N frames")
    p_an.add_argument("--no-video", action="store_true", help="Skip writing the annotated video")
    p_an.add_argument("--display", action="store_true", help="Show a live preview window")

    p_live = sub.add_parser("live", help="Real-time webcam mode (press Q to quit)")
    add_common(p_live, default_output=None)
    p_live.add_argument("--max-frames", type=int, default=None, help="Stop after N frames (useful for smoke tests)")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    cfg = load_config(args.config if Path(args.config).exists() else None)
    _apply_overrides(cfg, args)

    if args.command == "live":
        save_video = bool(args.output)
        print(f"[TrafficLens] live source={args.source} model={cfg.model} device={cfg.device} (press Q in the window to quit)")
        result = run_analysis(
            int(args.source) if str(args.source).isdigit() else args.source,
            cfg,
            output_dir=args.output,
            save_video=save_video,
            display=True,
            max_frames=args.max_frames,
            progress_cb=_progress_printer(),
        )
    else:
        print(f"[TrafficLens] analyzing {args.source} with {cfg.model} (device={cfg.device}, imgsz={cfg.imgsz})")
        result = run_analysis(
            args.source,
            cfg,
            output_dir=args.output,
            save_video=not args.no_video,
            display=bool(args.display),
            max_frames=args.max_frames,
            progress_cb=_progress_printer(),
        )
    print()
    _print_summary(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())