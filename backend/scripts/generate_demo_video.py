"""Generate a crisp synthetic overhead Atlas Logistics Hub MP4 clip + versioned manifest.

Uses OpenCV + NumPy to render frames, then ffmpeg (H.264 yuv420p +faststart) so every
modern browser can play and seek it smoothly via HTTP Range requests.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

OUT_DIR = Path(__file__).resolve().parent.parent / "media"
OUT_DIR.mkdir(parents=True, exist_ok=True)
ASSET_ID = "atlas_gate_demo"
WIDTH, HEIGHT = 960, 540
FPS = 10
DURATION_S = 24
TOTAL_FRAMES = FPS * DURATION_S


def _norm_box(x1: float, y1: float, x2: float, y2: float) -> list[float]:
    return [
        round(max(0.0, min(1.0, x1 / WIDTH)), 4),
        round(max(0.0, min(1.0, y1 / HEIGHT)), 4),
        round(max(0.0, min(1.0, x2 / WIDTH)), 4),
        round(max(0.0, min(1.0, y2 / HEIGHT)), 4),
    ]


def _draw_background(img: np.ndarray) -> None:
    # Asphalt base
    img[:] = (34, 30, 26)
    # Subtle perimeter grid
    for gx in range(0, WIDTH, 48):
        cv2.line(img, (gx, 0), (gx, HEIGHT), (44, 39, 34), 1)
    for gy in range(0, HEIGHT, 48):
        cv2.line(img, (0, gy), (WIDTH, gy), (44, 39, 34), 1)

    # Roadway lane from Main Gate (Z01) toward Loading Bays (Z05)
    cv2.rectangle(img, (0, 210), (WIDTH, 390), (54, 49, 44), -1)
    cv2.line(img, (0, 300), (WIDTH, 300), (140, 140, 140), 2, cv2.LINE_AA)

    # Warehouse exterior roof (top right)
    cv2.rectangle(img, (380, 20), (940, 180), (62, 54, 48), -1)
    cv2.rectangle(img, (380, 20), (940, 180), (95, 86, 78), 2)
    cv2.putText(img, "ATLAS WAREHOUSE (Z04)", (405, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (205, 212, 220), 2, cv2.LINE_AA)

    # Z08 Drone Dock Pad (top left)
    cv2.rectangle(img, (40, 30), (260, 185), (42, 48, 52), -1)
    cv2.rectangle(img, (40, 30), (260, 185), (60, 200, 220), 2)
    cv2.circle(img, (150, 115), 48, (40, 185, 220), 3, cv2.LINE_AA)
    cv2.putText(img, "H", (135, 132), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (40, 215, 250), 4, cv2.LINE_AA)
    cv2.putText(img, "Z08 DOCK PAD", (52, 56), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (170, 235, 245), 1, cv2.LINE_AA)

    # Z01 Main Gate line (vertical dashed boundary at x=220)
    cv2.rectangle(img, (20, 200), (320, 410), (70, 175, 210), 2)
    for y in range(205, 405, 18):
        cv2.line(img, (220, y), (220, min(y + 10, 405)), (250, 205, 70), 3)
    cv2.putText(img, "Z01 MAIN GATE", (32, 225), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (235, 240, 245), 1, cv2.LINE_AA)
    cv2.putText(img, "OUTSIDE", (110, 430), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (180, 190, 205), 1, cv2.LINE_AA)
    cv2.putText(img, "INSIDE", (238, 430), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (180, 235, 190), 1, cv2.LINE_AA)

    # Z05 Loading Bays & Emergency Exit Lane (right)
    cv2.rectangle(img, (540, 210), (920, 390), (48, 52, 56), -1)
    cv2.rectangle(img, (550, 220), (880, 305), (60, 60, 195), 2)
    for sx in range(560, 870, 28):
        cv2.line(img, (sx, 222), (sx + 14, 303), (50, 50, 115), 2)
    cv2.putText(img, "Z05 EXIT LANE (NO PARKING)", (565, 244), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (195, 205, 255), 1, cv2.LINE_AA)
    cv2.putText(img, "Z05 LOADING BAY", (565, 380), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (200, 210, 220), 1, cv2.LINE_AA)


def _draw_truck(img: np.ndarray, cx: int, cy: int) -> tuple[int, int, int, int]:
    w, h = 118, 54
    x1, y1, x2, y2 = cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2
    # Shadow
    cv2.rectangle(img, (x1 + 4, y1 + 6), (x2 + 4, y2 + 6), (18, 18, 18), -1)
    # Truck bed (blue Ford F150 style)
    cv2.rectangle(img, (x1, y1), (x2 - 36, y2), (185, 95, 32), -1)
    cv2.rectangle(img, (x1 + 6, y1 + 6), (x2 - 42, y2 - 6), (120, 62, 22), -1)
    # Cab
    cv2.rectangle(img, (x2 - 38, y1 + 2), (x2, y2 - 2), (215, 118, 42), -1)
    # Windshield
    cv2.rectangle(img, (x2 - 16, y1 + 7), (x2 - 5, y2 - 7), (70, 58, 46), -1)
    cv2.rectangle(img, (x1, y1), (x2, y2), (245, 200, 120), 1)
    return x1, y1, x2, y2


def _draw_person(img: np.ndarray, cx: int, cy: int) -> tuple[int, int, int, int]:
    cv2.circle(img, (cx + 2, cy + 3), 13, (15, 15, 15), -1)
    cv2.ellipse(img, (cx, cy), (10, 14), 0, 0, 360, (190, 210, 225), -1)
    cv2.circle(img, (cx, cy - 2), 6, (155, 185, 215), -1)
    return cx - 14, cy - 16, cx + 14, cy + 16


def _draw_obstacle(img: np.ndarray, cx: int, cy: int) -> tuple[int, int, int, int]:
    x1, y1, x2, y2 = cx - 22, cy - 18, cx + 22, cy + 18
    cv2.rectangle(img, (x1 + 3, y1 + 4), (x2 + 3, y2 + 4), (15, 15, 15), -1)
    cv2.rectangle(img, (x1, y1), (x2, y2), (55, 125, 195), -1)
    cv2.line(img, (x1, y1), (x2, y2), (35, 80, 130), 2)
    cv2.line(img, (x2, y1), (x1, y2), (35, 80, 130), 2)
    cv2.rectangle(img, (x1, y1), (x2, y2), (100, 185, 240), 2)
    return x1, y1, x2, y2


def _truck_state(sec: float) -> tuple[int, int, str, str, str, str | None]:
    # Returns (cx, cy, motion, zone, gate_side, feature)
    if sec < 2.0:
        cx = int(95 + (sec / 2.0) * 100)
        return cx, 265, "moving", "Z01", "outside", None
    if sec < 4.0:
        cx = int(260 + ((sec - 2.0) / 2.0) * 180)
        return cx, 265, "moving", "Z01", "inside", None
    if sec < 22.0:
        return 710, 262, "stationary", "Z05", "unknown", "exit_lane"
    # Departing right
    cx = int(710 + ((sec - 22.0) / 2.0) * 200)
    return cx, 335, "moving", "Z05", "unknown", None


def main() -> None:
    raw_mp4 = OUT_DIR / f"{ASSET_ID}.raw.mp4"
    final_mp4 = OUT_DIR / f"{ASSET_ID}.mp4"
    manifest_path = OUT_DIR / f"{ASSET_ID}.manifest.json"

    writer = cv2.VideoWriter(str(raw_mp4), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (WIDTH, HEIGHT))
    sampled_frames = []

    for frame_idx in range(TOTAL_FRAMES):
        sec = frame_idx / FPS
        img = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
        _draw_background(img)

        observations = []
        covered_features: list[str] = []

        # Truck
        tcx, tcy, t_motion, t_zone, t_side, t_feat = _truck_state(sec)
        if tcx < WIDTH - 10:
            tx1, ty1, tx2, ty2 = _draw_truck(img, tcx, tcy)
            observations.append({
                "track_local": "TRK_REC1",
                "phrase": "blue pickup truck",
                "motion": t_motion,
                "object_zone": t_zone,
                "gate_side": t_side,
                "feature": t_feat,
                "bbox": _norm_box(tx1, ty1, tx2, ty2),
                "score": 0.94,
            })

        # Person walking near Main Gate (t = 10..17s)
        if 10.0 <= sec <= 17.5:
            px = int(170 + (sec - 10.0) * 16)
            py = 345
            px1, py1, px2, py2 = _draw_person(img, px, py)
            observations.append({
                "track_local": "P_REC1",
                "phrase": "person",
                "motion": "walking",
                "object_zone": "Z01",
                "gate_side": "outside" if px < 220 else "inside",
                "feature": None,
                "bbox": _norm_box(px1, py1, px2, py2),
                "score": 0.89,
            })

        # Wooden crate obstacle on drone dock pad (t = 14..21s)
        if 14.0 <= sec <= 21.5:
            ox1, oy1, ox2, oy2 = _draw_obstacle(img, 150, 118)
            observations.append({
                "track_local": "OBS_REC1",
                "phrase": "crate obstacle",
                "motion": "stationary",
                "object_zone": "Z08",
                "gate_side": "unknown",
                "feature": "dock_pad",
                "bbox": _norm_box(ox1, oy1, ox2, oy2),
                "score": 0.91,
            })
        elif sec >= 22.0:
            covered_features.extend(["dock_pad", "exit_lane"])

        # HUD overlay bar baked into video
        cv2.rectangle(img, (0, HEIGHT - 34), (WIDTH, HEIGHT), (12, 18, 28), -1)
        hud = f"ATLAS-01  DRONE-01  SYNTHETIC RECORDED DEMO CLIP   t={sec:04.1f}s   frame={frame_idx:03d}"
        cv2.putText(img, hud, (16, HEIGHT - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (185, 225, 240), 1, cv2.LINE_AA)

        writer.write(img)

        # Sample at 1 Hz (every FPS frames) for Sentinel's ordered manifest
        if frame_idx % FPS == 0:
            sec_int = frame_idx // FPS
            cam_zone = "Z05" if 4 <= sec_int < 22 else "Z01"
            sampled_frames.append({
                "frame_no": sec_int,
                "media_offset_ms": sec_int * 1000,
                "camera_zone": cam_zone,
                "covered_features": covered_features,
                "observations": observations,
            })

    writer.release()

    # Re-encode to browser-compatible H.264 with faststart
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
        "title": "Atlas Gate & Loading Bay (Recorded Demo)",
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
