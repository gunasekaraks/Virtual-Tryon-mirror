import glob
import os
import sys
import time
from typing import Dict

import cv2

from camera import CameraStream
from garment_overlay_autofit import GarmentOverlayAutoFit
from pose_detection import PoseDetector
from ui import MirrorUI


WINDOW_NAME = "Virtual Try-On Smart Mirror (Auto-Fit Enabled)"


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
    garments = GarmentOverlayAutoFit.load_garments(garment_paths)

    camera = CameraStream(camera_id=camera_id, width=1280, height=720)
    detector = PoseDetector()
    overlay = GarmentOverlayAutoFit(garments)
    ui = MirrorUI(list(garments.keys()))

    camera.start()
    cv2.namedWindow(WINDOW_NAME)
    cv2.setMouseCallback(WINDOW_NAME, ui.on_mouse)

    prev_time = time.perf_counter()
    fps = 0.0
    frame_count = 0

    try:
        while True:
            frame = camera.read()
            if frame is None:
                continue

            landmarks = detector.detect(frame)
            selected = ui.selected_garment
            pose_ok = bool(landmarks)

            if selected is not None and pose_ok:
                # Auto-calibrate on first frame of each garment and periodically.
                if frame_count % 60 == 0:
                    ls = landmarks.get("left_shoulder")
                    rs = landmarks.get("right_shoulder")
                    lh = landmarks.get("left_hip")
                    rh = landmarks.get("right_hip")

                    if ls and rs and lh and rh:
                        import numpy as np
                        ls_arr = np.array(ls, dtype=np.float32)
                        rs_arr = np.array(rs, dtype=np.float32)
                        lh_arr = np.array(lh, dtype=np.float32)
                        rh_arr = np.array(rh, dtype=np.float32)

                        shoulder_width = float(np.linalg.norm(rs_arr - ls_arr))
                        torso_height = float(np.linalg.norm((lh_arr + rh_arr) / 2.0 - (ls_arr + rs_arr) / 2.0))

                        if selected in garments:
                            overlay.auto_calibrate(selected, shoulder_width, torso_height, garments[selected])

                frame, _ = overlay.apply(frame, landmarks, selected)
            else:
                frame, _ = overlay.apply(frame, landmarks, selected) if selected else (frame, {})

            now = time.perf_counter()
            dt = max(now - prev_time, 1e-6)
            prev_time = now
            fps = (0.9 * fps) + (0.1 * (1.0 / dt)) if fps > 0 else (1.0 / dt)

            frame = ui.draw(frame, fps, pose_ok)

            # Show status message.
            status_msg = "Auto-Fit: ACTIVE" if pose_ok else "Auto-Fit: WAITING FOR POSE"
            status_color = (120, 240, 120) if pose_ok else (80, 170, 255)
            cv2.putText(
                frame,
                status_msg,
                (20, frame.shape[0] - 20),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                status_color,
                2,
            )

            cv2.imshow(WINDOW_NAME, frame)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            ui.handle_key(key)

            frame_count += 1

    finally:
        detector.close()
        camera.stop()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
