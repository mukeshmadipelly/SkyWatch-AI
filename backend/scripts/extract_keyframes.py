"""Extract lightweight JPEG keyframes for recorded video assets (no runtime OpenCV needed)."""

from __future__ import annotations

import json
from pathlib import Path

import cv2

MEDIA_DIR = Path(__file__).resolve().parent.parent / "media"
ASSETS = ["real_car_detection", "real_property_activity", "atlas_gate_demo", "atlas_perimeter_crime"]


def main() -> None:
    for asset in ASSETS:
        mp = MEDIA_DIR / f"{asset}.manifest.json"
        vp = MEDIA_DIR / f"{asset}.mp4"
        if not mp.is_file() or not vp.is_file():
            continue
        manifest = json.loads(mp.read_text(encoding="utf-8"))
        out_dir = MEDIA_DIR / "keyframes" / asset
        out_dir.mkdir(parents=True, exist_ok=True)
        cap = cv2.VideoCapture(str(vp))
        saved = 0
        for fr in manifest.get("frames", []):
            if not fr.get("observations"):
                continue
            cap.set(cv2.CAP_PROP_POS_MSEC, fr["media_offset_ms"])
            ok, img = cap.read()
            if not ok:
                continue
            h, w = img.shape[:2]
            if w > 640:
                img = cv2.resize(img, (640, int(h * 640 / w)))
            out_file = out_dir / f"frame_{fr['frame_no']:04d}.jpg"
            cv2.imwrite(str(out_file), img, [cv2.IMWRITE_JPEG_QUALITY, 72])
            saved += 1
        cap.release()
        print(f"{asset}: saved {saved} keyframes")


if __name__ == "__main__":
    main()
