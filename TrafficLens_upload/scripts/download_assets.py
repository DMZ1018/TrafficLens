"""Download TrafficLens demo assets (sample highway video + YOLO11 weights).

Usage:
    python scripts/download_assets.py
    python scripts/download_assets.py --skip-video --skip-weights
"""
from __future__ import annotations

import argparse
import subprocess
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
WEIGHTS = ROOT / "weights"

VIDEO_URLS = [
    "https://media.roboflow.com/supervision/video-examples/vehicles.mp4",
    "https://github.com/roboflow/supervision/raw/develop/docs/assets/vehicles.mp4",
]

WEIGHT_URLS = {
    "yolo11n.pt": [
        "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt",
        "https://ghproxy.net/https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt",
    ],
    "yolo11s.pt": [
        "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11s.pt",
        "https://ghproxy.net/https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11s.pt",
    ],
}


def _download(urls: list[str], dest: Path, min_size: int = 100_000) -> bool:
    if dest.exists() and dest.stat().st_size >= min_size:
        print(f"[ok] already exists: {dest}")
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    for url in urls:
        print(f"[get] {url}")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 TrafficLens"})
            with urllib.request.urlopen(req, timeout=180) as resp, open(dest, "wb") as fh:
                while True:
                    chunk = resp.read(1024 * 256)
                    if not chunk:
                        break
                    fh.write(chunk)
            if dest.exists() and dest.stat().st_size >= min_size:
                print(f"[ok] saved {dest} ({dest.stat().st_size / 1e6:.1f} MB)")
                return True
        except Exception as exc:  # try the next mirror
            print(f"[warn] failed: {exc}")
            dest.unlink(missing_ok=True)
    return False


def make_720p(src: Path, dst: Path, width: int = 1280) -> None:
    """Downscale the 4K source video to 720p H.264 for faster processing and smaller repo."""
    if dst.exists() and dst.stat().st_size > 100_000:
        print(f"[ok] already exists: {dst}")
        return
    try:
        import imageio_ffmpeg

        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        cmd = [
            ffmpeg,
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(src),
            "-vf",
            f"scale={width}:-2:flags=lanczos",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "21",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-an",
            str(dst),
        ]
        subprocess.run(cmd, check=True)
        print(f"[ok] created {dst} ({dst.stat().st_size / 1e6:.1f} MB)")
    except Exception as exc:
        print(f"[warn] ffmpeg resize failed ({exc}); falling back to OpenCV mp4v writer")
        import cv2

        cap = cv2.VideoCapture(str(src))
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        ok, frame = cap.read()
        if not ok:
            raise RuntimeError(f"Cannot read {src}")
        h = int(round(frame.shape[0] * width / frame.shape[1] / 2)) * 2
        writer = cv2.VideoWriter(str(dst), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, h))
        while ok:
            writer.write(cv2.resize(frame, (width, h), interpolation=cv2.INTER_AREA))
            ok, frame = cap.read()
        cap.release()
        writer.release()
        print(f"[ok] created {dst} ({dst.stat().st_size / 1e6:.1f} MB)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Download TrafficLens demo assets")
    parser.add_argument("--skip-video", action="store_true")
    parser.add_argument("--skip-weights", action="store_true")
    parser.add_argument("--width", type=int, default=1280, help="Width of the processed demo clip")
    args = parser.parse_args()

    if not args.skip_video:
        raw = ASSETS / "vehicles.mp4"
        if _download(VIDEO_URLS, raw, min_size=1_000_000):
            make_720p(raw, ASSETS / f"vehicles_{args.width // 10 * 10}p.mp4", width=args.width)

    if not args.skip_weights:
        for name, urls in WEIGHT_URLS.items():
            ok = _download(urls, WEIGHTS / name, min_size=1_000_000)
            if not ok:
                print(f"[warn] could not download {name}; Ultralytics will try to fetch it on first use.")


if __name__ == "__main__":
    main()