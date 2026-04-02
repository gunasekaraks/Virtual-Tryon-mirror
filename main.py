import glob
import os
import sys
import time
from typing import Dict

import cv2

from camera import CameraStream
from garment_overlay import GarmentOverlay
from pose_detection import PoseDetector
from ui import MirrorUI


WINDOW_NAME = "Virtual Try-On Smart Mirror"


def discover_garments(garments_dir: str) -> Dict[str, str]:
    garment_map: Dict[str, str] = {}
    png_files = sorted(glob.glob(os.path.join(garments_dir, "*.png")))

    for idx, path in enumerate(png_files, start=1):
        name = os.path.splitext(os.path.basename(path))[0]
        display_name = name.replace("_", " ").title()
        if display_name in garment_map:
            display_name = f"{display_name} {idx}"
        garment_map[display_name] = path

    return garment_map


def main() -> None:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    garments_dir = os.path.join(base_dir, "assets", "garments")

    # Use requested camera index if provided, otherwise start from 0.
    # CameraStream will auto-fallback to other indices/backends when needed.
    camera_id = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    print(f"Starting camera selection from index {camera_id}")

    garment_paths = discover_garments(garments_dir)
    garments = GarmentOverlay.load_garments(garment_paths)

    camera = CameraStream(camera_id=camera_id, width=1280, height=720)
    detector = PoseDetector()
    overlay = GarmentOverlay(garments) if garments else None
    ui = MirrorUI(list(garments.keys()))

    camera.start()
    cv2.namedWindow(WINDOW_NAME)
    cv2.setMouseCallback(WINDOW_NAME, ui.on_mouse)

    prev_time = time.perf_counter()
    fps = 0.0

    try:
        while True:
            frame = camera.read()
            if frame is None:
                continue

            landmarks = detector.detect(frame)
            selected = ui.selected_garment
            pose_ok = bool(landmarks)

            if overlay is not None and selected is not None and pose_ok:
                frame = overlay.apply(frame, landmarks, selected)

            now = time.perf_counter()
            dt = max(now - prev_time, 1e-6)
            prev_time = now
            fps = (0.9 * fps) + (0.1 * (1.0 / dt)) if fps > 0 else (1.0 / dt)

            frame = ui.draw(frame, fps, pose_ok)
            if not garments:
                cv2.putText(
                    frame,
                    "No RGBA dress PNG found in assets/garments/",
                    (30, 50),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.75,
                    (70, 180, 255),
                    2,
                )
                cv2.putText(
                    frame,
                    "Add transparent PNGs, then restart the app.",
                    (30, 82),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (70, 180, 255),
                    2,
                )
            cv2.imshow(WINDOW_NAME, frame)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            ui.handle_key(key)

    finally:
        detector.close()
        camera.stop()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
