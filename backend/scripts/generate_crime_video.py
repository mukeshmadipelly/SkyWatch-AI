"""Generate synthetic perimeter breach + weapon + unattended bag MP4 clip and versioned manifest."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

OUT_DIR = Path(__file__).resolve().parent.parent / "media"
OUT_DIR.mkdir(parents=True, exist_ok=True)
ASSET_ID = "atlas_perimeter_crime"
WIDTH, HEIGHT = 960, 540
FPS = 10
DURATION_S = 22
TOTAL_FRAMES = FPS * DURATION_S


def _norm_box(x1: float, y1: float, x2: float, y2: float) -> list[float]:
    return [
        round(max(0.0, min(1.0, x1 / WIDTH)), 4),
        round(max(0.0, min(1.0, y1 / HEIGHT)), 4),
        round(max(0.0, min(1.0, x2 / WIDTH)), 4),
        round(max(0.0, min(1.0, y2 / HEIGHT)), 4),
    ]


def _draw_bg(img: np.ndarray) -> None:
    img[:] = (26, 28, 34)
    # Restricted yard pavement
    cv2.rectangle(img, (0, 180), (WIDTH, HEIGHT), (38, 42, 48), -1)
    # Perimeter wall across top (y=150..185)
    cv2.rectangle(img, (0, 145), (WIDTH, 185), (78, 72, 68), -1)
    cv2.line(img, (0, 145), (WIDTH, 145), (195, 165, 70), 3)
    cv2.putText(img, "Z09 PERIMETER WALL  (NO UNAUTHORIZED CROSSING)", (24, 132), cv2.FONT_HERSHEY_SIMPLEX, 0.56, (230, 210, 120), 2, cv2.LINE_AA)
    # Z06 Restricted storage yard
    cv2.rectangle(img, (180, 230), (790, 465), (38, 30, 52), -1)
    cv2.rectangle(img, (180, 230), (790, 465), (185, 110, 230), 2)
    cv2.putText(img, "Z06 RESTRICTED STORAGE YARD", (200, 260), cv2.FONT_HERSHEY_SIMPLEX, 0.56, (220, 185, 245), 1, cv2.LINE_AA)


def _draw_person(img: np.ndarray, cx: int, cy: int, climbing: bool = False) -> tuple[int, int, int, int]:
    color = (60, 100, 240) if climbing else (195, 205, 225)
    cv2.ellipse(img, (cx, cy), (14, 18), 0, 0, 360, color, -1)
    cv2.circle(img, (cx, cy - 6), 8, (150, 175, 210), -1)
    return cx - 18, cy - 22, cx + 18, cy + 22


def _draw_crowbar(img: np.ndarray, cx: int, cy: int) -> tuple[int, int, int, int]:
    cv2.line(img, (cx + 12, cy - 4), (cx + 42, cy - 26), (55, 65, 250), 5)
    cv2.line(img, (cx + 42, cy - 26), (cx + 48, cy - 18), (55, 65, 250), 4)
    return cx + 8, cy - 30, cx + 52, cy + 2


def _draw_bag(img: np.ndarray, cx: int, cy: int) -> tuple[int, int, int, int]:
    x1, y1, x2, y2 = cx - 22, cy - 15, cx + 22, cy + 15
    cv2.rectangle(img, (x1 + 3, y1 + 4), (x2 + 3, y2 + 4), (10, 10, 12), -1)
    cv2.rectangle(img, (x1, y1), (x2, y2), (35, 35, 42), -1)
    cv2.rectangle(img, (x1, y1), (x2, y2), (80, 190, 250), 2)
    cv2.putText(img, "BAG", (cx - 14, cy + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (235, 235, 245), 1, cv2.LINE_AA)
    return x1, y1, x2, y2


def main() -> None:
    raw_mp4 = OUT_DIR / f"{ASSET_ID}.raw.mp4"
    final_mp4 = OUT_DIR / f"{ASSET_ID}.mp4"
    manifest_path = OUT_DIR / f"{ASSET_ID}.manifest.json"
    writer = cv2.VideoWriter(str(raw_mp4), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (WIDTH, HEIGHT))
    sampled_frames = []

    for frame_idx in range(TOTAL_FRAMES):
        sec = frame_idx / FPS
        img = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
        _draw_bg(img)
        observations = []

        # t=1..4s: Person jumps over perimeter wall (S10)
        if 1.0 <= sec <= 4.0:
            py = int(115 + ((sec - 1.0) / 3.0) * 115)
            px = 420
            x1, y1, x2, y2 = _draw_person(img, px, py, climbing=True)
            observations.append({
                "track_local": "INTR_1",
                "phrase": "person jumping perimeter wall",
                "motion": "climbing",
                "object_zone": "Z09",
                "gate_side": "unknown",
                "feature": None,
                "bbox": _norm_box(x1, y1, x2, y2),
                "score": 0.92,
            })
        # t=4.1..8.5s: Walks into Z06 holding crowbar weapon (E03) and carrying black bag
        elif 4.0 < sec <= 8.5:
            t_norm = (sec - 4.0) / 4.5
            px = int(420 + t_norm * 100)
            py = int(230 + t_norm * 110)
            x1, y1, x2, y2 = _draw_person(img, px, py)
            cx1, cy1, cx2, cy2 = _draw_crowbar(img, px, py)
            bx1, by1, bx2, by2 = _draw_bag(img, 520, 355)
            observations.append({
                "track_local": "INTR_1",
                "phrase": "person holding metal crowbar weapon",
                "motion": "walking",
                "object_zone": "Z06",
                "gate_side": "unknown",
                "feature": None,
                "bbox": _norm_box(x1, y1, x2, y2),
                "score": 0.90,
            })
            observations.append({
                "track_local": "WPN_1",
                "phrase": "metal crowbar weapon",
                "motion": "moving",
                "object_zone": "Z06",
                "gate_side": "unknown",
                "feature": None,
                "bbox": _norm_box(cx1, cy1, cx2, cy2),
                "score": 0.87,
            })
            observations.append({
                "track_local": "BAG_1",
                "phrase": "black bag",
                "motion": "stationary",
                "object_zone": "Z06",
                "gate_side": "unknown",
                "feature": None,
                "bbox": _norm_box(bx1, by1, bx2, by2),
                "score": 0.89,
            })
        # t=8.6..21s: Person gone; black bag left unattended -> triggers H05 at +10s (t=19s)!
        elif sec > 8.5:
            bx1, by1, bx2, by2 = _draw_bag(img, 520, 355)
            observations.append({
                "track_local": "BAG_1",
                "phrase": "black bag",
                "motion": "stationary",
                "object_zone": "Z06",
                "gate_side": "unknown",
                "feature": None,
                "bbox": _norm_box(bx1, by1, bx2, by2),
                "score": 0.93,
            })

        cv2.rectangle(img, (0, HEIGHT - 34), (WIDTH, HEIGHT), (12, 16, 26), -1)
        hud = f"ATLAS-01  DRONE-01  PERIMETER BREACH DEMO CLIP   t={sec:04.1f}s   frame={frame_idx:03d}"
        cv2.putText(img, hud, (16, HEIGHT - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (255, 195, 185), 1, cv2.LINE_AA)
        writer.write(img)

        if frame_idx % FPS == 0:
            sec_int = frame_idx // FPS
            sampled_frames.append({
                "frame_no": sec_int,
                "media_offset_ms": sec_int * 1000,
                "camera_zone": "Z09" if sec_int <= 4 else "Z06",
                "covered_features": [],
                "observations": observations,
            })

    writer.release()
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(raw_mp4),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-preset", "fast", "-crf", "26",
            str(final_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    raw_mp4.unlink(missing_ok=True)

    manifest = {
        "schema_version": 1,
        "asset_id": ASSET_ID,
        "title": "Perimeter Wall Jump, Weapon & Unattended Bag",
        "rights": "Synthetic generated demo asset for FlytBase Sentinel AI prototype",
        "preprocessor": "offline-synthetic-v1 (OpenCV + calibrated zone polygons)",
        "note": "Offline-preprocessed detections; not live server-side inference.",
        "duration_ms": DURATION_S * 1000,
        "width": WIDTH,
        "height": HEIGHT,
        "fps": FPS,
        "sample_hz": 1,
        "frames": sampled_frames,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Wrote {final_mp4} ({final_mp4.stat().st_size} bytes)")
    print(f"Wrote {manifest_path} ({len(sampled_frames)} sampled frames)")


if __name__ == "__main__":
    main()
