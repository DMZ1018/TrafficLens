"""End-to-end video analysis pipeline built on Ultralytics YOLO + ByteTrack."""
from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import time
from collections import deque
from datetime import datetime
from pathlib import Path

import cv2
from ultralytics import YOLO

from .analytics import make_charts
from .config import Config
from .counter import Detection, LineCounter
from .drawing import annotate_frame

CSV_COLUMNS = [
    "event_id",
    "frame",
    "time_s",
    "track_id",
    "class_name",
    "confidence",
    "line_id",
    "line_name",
    "direction",
    "speed_kmh",
    "overspeed",
    "zone_id",
    "x",
    "y",
]


def resolve_model(model: str) -> str:
    """Prefer a local weights/<name> file, otherwise let Ultralytics download it."""
    p = Path(model)
    if p.exists():
        return str(p)
    local = Path("weights") / p.name
    if local.exists():
        return str(local)
    return model


def model_display_name(model: str) -> str:
    stem = Path(model).stem
    if stem.lower().startswith("yolo"):
        return "YOLO" + stem[4:]
    return stem


def resolve_device(device: str | int) -> str | int:
    try:
        import torch
    except Exception:
        return "cpu"
    if device is None or str(device).strip().lower() in {"", "auto"}:
        return 0 if torch.cuda.is_available() else "cpu"
    if str(device).strip().lower() == "cpu":
        return "cpu"
    try:
        index = int(device)
    except (TypeError, ValueError):
        return "cpu"
    return index if torch.cuda.is_available() else "cpu"


def device_label(device: str | int) -> str:
    if str(device) == "cpu":
        return "CPU"
    try:
        import torch

        if torch.cuda.is_available():
            name = torch.cuda.get_device_name(int(device) if str(device).isdigit() else 0)
            m = re.search(r"(RTX|GTX|MX)\s*\d{4}(\s*Ti)?", name)
            if m:
                return "CUDA · " + m.group(0).replace("  ", " ")
            return "CUDA"
    except Exception:
        pass
    return "CPU"


def _sync_cuda(device: str | int) -> None:
    if str(device) == "cpu":
        return
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.synchronize()
    except Exception:
        pass


def _transcode_h264(raw_path: Path, final_path: Path) -> bool:
    """Convert OpenCV mp4v output to browser-friendly H.264 using bundled ffmpeg."""
    ffmpeg = None
    try:
        import imageio_ffmpeg

        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ffmpeg = None
    if ffmpeg is None:
        os.replace(raw_path, final_path)
        return False
    cmd = [
        ffmpeg,
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(raw_path),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-an",
        str(final_path),
    ]
    try:
        subprocess.run(cmd, check=True, timeout=900, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        raw_path.unlink(missing_ok=True)
        return True
    except Exception:
        os.replace(raw_path, final_path)
        return False


def _fit_frame(frame, target_width: int):
    h, w = frame.shape[:2]
    if target_width and w > target_width:
        tw = int(target_width)
        th = int(round(h * tw / w / 2.0)) * 2
        frame = cv2.resize(frame, (tw, th), interpolation=cv2.INTER_AREA)
    else:
        h, w = frame.shape[:2]
        if w % 2 or h % 2:
            frame = cv2.resize(frame, (w - w % 2, h - h % 2), interpolation=cv2.INTER_AREA)
    return frame


def _result_to_detections(result, names: dict) -> list[Detection]:
    boxes = getattr(result, "boxes", None)
    if boxes is None or len(boxes) == 0:
        return []
    xyxy = boxes.xyxy.detach().cpu().numpy()
    conf = boxes.conf.detach().cpu().numpy()
    cls = boxes.cls.detach().cpu().numpy().astype(int)
    if boxes.id is not None:
        ids = boxes.id.detach().cpu().numpy().astype(int).tolist()
    else:
        ids = [None] * len(cls)
    detections: list[Detection] = []
    for i in range(len(cls)):
        x1, y1, x2, y2 = [float(v) for v in xyxy[i]]
        detections.append(
            Detection(
                track_id=ids[i],
                class_name=str(names.get(int(cls[i]), str(cls[i]))),
                confidence=float(conf[i]),
                xyxy=(x1, y1, x2, y2),
            )
        )
    return detections


def write_events_csv(events: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for ev in events:
            row = dict(ev)
            if row.get("speed_kmh") is None:
                row["speed_kmh"] = ""
            if row.get("zone_id") is None:
                row["zone_id"] = ""
            writer.writerow(row)


def run_analysis(
    source: str | int,
    cfg: Config,
    output_dir: str | Path | None = None,
    save_video: bool = True,
    display: bool = False,
    max_frames: int | None = None,
    progress_cb=None,
    window_title: str = "TrafficLens",
) -> dict:
    """Run detection + tracking + counting on a video file or camera index.

    Returns a dict with ``summary``, ``events``, ``meta`` and output ``paths``.
    """
    source_is_cam = isinstance(source, int) or (isinstance(source, str) and source.isdigit())
    src = int(source) if source_is_cam else str(source)
    cap = cv2.VideoCapture(src)
    if not cap.isOpened():
        raise FileNotFoundError(f"Cannot open video source: {source!r}")

    src_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    src_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    src_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    if not src_fps or src_fps > 240:
        src_fps = 25.0
    src_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0) if not source_is_cam else 0

    ok, first = cap.read()
    if not ok:
        cap.release()
        raise RuntimeError(f"Failed to read the first frame from {source!r}")
    first = _fit_frame(first, int(cfg.resize_width or 0))
    H, W = first.shape[:2]
    fps = src_fps if not source_is_cam else (src_fps or 30.0)

    out_dir = Path(output_dir) if output_dir else None
    out_paths: dict[str, str] = {}
    raw_video = final_video = None
    writer = None
    if save_video and out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        raw_video = out_dir / "_annotated_raw.mp4"
        final_video = out_dir / "annotated.mp4"
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(raw_video), fourcc, fps, (W, H))
        if not writer.isOpened():
            cap.release()
            raise RuntimeError("OpenCV could not create a VideoWriter (mp4v).")

    device = resolve_device(cfg.device)
    dev_label = device_label(device)
    model_src = resolve_model(cfg.model)
    model = YOLO(model_src)
    model_label = model_display_name(cfg.model)
    names = model.names if isinstance(model.names, dict) else {i: n for i, n in enumerate(model.names)}
    class_ids = cfg.class_ids

    # One forward pass to warm up CUDA/cuDNN so reported FPS is steady-state, not init cost.
    try:
        warm = first.copy()
        model.predict(warm, imgsz=int(cfg.imgsz), device=device, conf=0.5, verbose=False)
        _sync_cuda(device)
    except Exception:
        pass

    counter = LineCounter(cfg, W, H, fps)

    frames_done = 0
    infer_time = 0.0
    wall_start = time.perf_counter()
    frame_times: deque = deque(maxlen=30)
    stop_requested = False
    current = first
    total_hint = max_frames if max_frames else src_frames

    try:
        while True:
            frame_t0 = time.perf_counter()
            sync_before = frame_t0
            results = model.track(
                current,
                persist=True,
                tracker=cfg.tracker,
                conf=float(cfg.conf),
                iou=float(cfg.iou),
                imgsz=int(cfg.imgsz),
                device=device,
                classes=class_ids if class_ids else None,
                verbose=False,
            )
            _sync_cuda(device)
            infer_time += time.perf_counter() - sync_before

            detections = _result_to_detections(results[0], names)
            timestamp = frames_done / fps
            counter.update(frames_done, timestamp, detections)

            frame_times.append(time.perf_counter() - frame_t0)
            if frame_times and sum(frame_times) > 0:
                inst_fps = len(frame_times) / sum(frame_times)
            else:
                inst_fps = 0.0

            annotated = annotate_frame(
                current,
                counter,
                cfg,
                model_label=model_label,
                fps=inst_fps,
                frame_idx=frames_done,
                total_frames=total_hint,
                device_label=dev_label,
            )
            if writer is not None:
                writer.write(annotated)
            if display:
                try:
                    cv2.imshow(window_title, annotated)
                    if (cv2.waitKey(1) & 0xFF) == ord("q"):
                        stop_requested = True
                except cv2.error:
                    display = False
                    print("[TrafficLens] OpenCV GUI is not available in this environment; display disabled.")

            frames_done += 1
            if progress_cb is not None:
                progress_cb(frames_done, total_hint)
            if stop_requested:
                break
            if max_frames and frames_done >= int(max_frames):
                break

            ok, nxt = cap.read()
            if not ok:
                break
            current = _fit_frame(nxt, int(cfg.resize_width or 0))
    finally:
        cap.release()
        if writer is not None:
            writer.release()
        if display:
            try:
                cv2.destroyAllWindows()
                cv2.waitKey(1)
            except cv2.error:
                pass

    wall_elapsed = time.perf_counter() - wall_start

    if raw_video is not None and final_video is not None and raw_video.exists():
        ok_h264 = _transcode_h264(raw_video, final_video)
        out_paths["video"] = str(final_video)
        out_paths["video_h264"] = bool(ok_h264)

    duration_s = frames_done / fps if fps > 0 else 0.0
    meta = {
        "source": str(source),
        "source_width": src_w,
        "source_height": src_h,
        "width": W,
        "height": H,
        "fps": round(fps, 3),
        "duration_s": round(duration_s, 3),
        "frames": frames_done,
        "model": cfg.model,
        "model_label": model_label,
        "model_path": model_src,
        "tracker": cfg.tracker,
        "device": dev_label,
        "imgsz": int(cfg.imgsz),
        "conf": float(cfg.conf),
        "iou": float(cfg.iou),
        "classes": list(cfg.classes),
        "infer_time_s": round(infer_time, 3),
        "elapsed_s": round(wall_elapsed, 3),
        "inference_fps": round(frames_done / max(infer_time, 1e-9), 1),
        "pipeline_fps": round(frames_done / max(wall_elapsed, 1e-9), 1),
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }
    summary = counter.summary(meta)
    summary["config"] = cfg.to_dict()

    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "events.csv"
        json_path = out_dir / "summary.json"
        write_events_csv(counter.events, csv_path)
        with open(json_path, "w", encoding="utf-8") as fh:
            json.dump(summary, fh, ensure_ascii=False, indent=2)
        out_paths["csv"] = str(csv_path)
        out_paths["json"] = str(json_path)
        limit = cfg.speed_zones[0].limit_kmh if cfg.speed_zones else None
        chart_path = make_charts(counter.events, summary, out_dir / "charts", speed_limit=limit)
        out_paths["dashboard"] = str(chart_path)

    return {
        "summary": summary,
        "events": counter.events,
        "meta": meta,
        "paths": out_paths,
    }