"""Offline video preprocessor (M12): decode any local MP4 with OpenCV into a versioned Sentinel manifest.

Usage:
    python backend/scripts/preprocess_video.py path/to/clip.mp4 --asset-id my_clip --sample-hz 1

Optionally uses `ultralytics` (YOLO) if installed locally; otherwise writes an index-only
manifest with frame timestamps and dimensions so you can attach calibrated detections or
vision-model enrichments offline before deployment.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2


def preprocess(video_path: Path, asset_id: str, out_dir: Path, sample_hz: float = 1.0, motion_fallback: bool = True) -> Path:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    step = max(1, int(round(fps / sample_hz)))

    yolo = None
    mog2 = None
    try:
        from ultralytics import YOLO  # type: ignore

        yolo = YOLO("yolov8n.pt")
        preprocessor = "opencv+yolov8n"
    except Exception:
        if motion_fallback:
            mog2 = cv2.createBackgroundSubtractorMOG2(history=80, varThreshold=40, detectShadows=False)
            preprocessor = "opencv-mog2-motion"
        else:
            preprocessor = "opencv-index-only"

    frames = []
    idx = 0
    sampled = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        mask = mog2.apply(frame) if mog2 is not None else None
        if idx % step == 0:
            offset_ms = int(round((idx / fps) * 1000))
            observations = []
            if yolo is not None:
                res = yolo.predict(frame, verbose=False, conf=0.35)[0]
                for box in res.boxes:
                    cls_id = int(box.cls[0])
                    name = str(res.names.get(cls_id, "unknown"))
                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    observations.append({
                        "track_local": None,
                        "phrase": name,
                        "motion": "unknown",
                        "object_zone": None,
                        "gate_side": "unknown",
                        "feature": None,
                        "bbox": [
                            round(max(0.0, min(1.0, x1 / width)), 4),
                            round(max(0.0, min(1.0, y1 / height)), 4),
                            round(max(0.0, min(1.0, x2 / width)), 4),
                            round(max(0.0, min(1.0, y2 / height)), 4),
                        ],
                        "score": round(float(box.conf[0]), 3),
                    })
            elif mask is not None and idx >= step * 2:
                cleaned = cv2.morphologyEx(mask, cv2.MORPH_OPEN, None)
                cnts, _ = cv2.findContours(cleaned, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                big = sorted(
                    ((cv2.contourArea(c), cv2.boundingRect(c)) for c in cnts if cv2.contourArea(c) > 1200),
                    key=lambda x: -x[0],
                )[:4]
                for area, (x, y, bw, bh) in big:
                    observations.append({
                        "track_local": None,
                        "phrase": "moving object",
                        "motion": "moving",
                        "object_zone": None,
                        "gate_side": "unknown",
                        "feature": None,
                        "bbox": [
                            round(max(0.0, min(1.0, x / width)), 4),
                            round(max(0.0, min(1.0, y / height)), 4),
                            round(max(0.0, min(1.0, (x + bw) / width)), 4),
                            round(max(0.0, min(1.0, (y + bh) / height)), 4),
                        ],
                        "score": round(min(0.95, max(0.35, area / 18000.0)), 3),
                    })
            frames.append({
                "frame_no": sampled,
                "media_offset_ms": offset_ms,
                "camera_zone": None,
                "covered_features": [],
                "observations": observations,
            })
            sampled += 1
        idx += 1
    cap.release()

    duration_ms = int(round((idx / fps) * 1000))
    manifest = {
        "schema_version": 1,
        "asset_id": asset_id,
        "title": f"Recorded clip: {video_path.name}",
        "rights": "User-supplied local clip",
        "preprocessor": preprocessor,
        "note": "Offline-preprocessed manifest; no live server-side inference.",
        "duration_ms": duration_ms,
        "width": width,
        "height": height,
        "fps": round(fps, 2),
        "sample_hz": sample_hz,
        "frames": frames,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{asset_id}.manifest.json"
    out_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Preprocess a local MP4 into a Sentinel manifest.")
    parser.add_argument("video", type=Path)
    parser.add_argument("--asset-id", default="custom_clip")
    parser.add_argument("--out-dir", type=Path, default=Path(__file__).resolve().parent.parent / "media")
    parser.add_argument("--sample-hz", type=float, default=1.0)
    args = parser.parse_args()
    out = preprocess(args.video, args.asset_id, args.out_dir, args.sample_hz)
    print(f"Wrote manifest to {out}")


if __name__ == "__main__":
    main()
