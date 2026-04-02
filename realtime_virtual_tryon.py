import math
import time
import importlib
from typing import Optional, Tuple

import cv2
import mediapipe as mp
import numpy as np

try:
    MP_POSE = mp.solutions.pose
except AttributeError:
    # Some MediaPipe builds do not expose `solutions` at top-level.
    MP_POSE = importlib.import_module("mediapipe.python.solutions.pose")


# ==============================
# Configuration
# ==============================
CAMERA_INDEX = 0
FRAME_WIDTH = 1280
FRAME_HEIGHT = 720
DRESS_PNG_PATH = "assets/garments/dress.png"  # Update path to your transparent PNG dress
WINDOW_NAME = "Real-Time Virtual Try-On"

# Pose confidence thresholds
MIN_DETECTION_CONFIDENCE = 0.6
MIN_TRACKING_CONFIDENCE = 0.6

# Overlay tuning values for 2D dress alignment
WIDTH_SCALE = 2.1
HEIGHT_SCALE = 2.8
TOP_ANCHOR_OFFSET = 0.22
MIN_SHOULDER_PIXELS = 35

# Camera reconnect behavior
RECONNECT_ATTEMPTS = 5
RECONNECT_DELAY_SECONDS = 0.6


# ==============================
# Utility functions
# ==============================
def load_rgba_image(path: str) -> np.ndarray:
    """Load an RGBA PNG file and validate alpha channel availability."""
    image = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if image is None:
        raise FileNotFoundError(f"Dress image not found: {path}")
    if image.ndim != 3 or image.shape[2] != 4:
        raise ValueError("Dress image must be a transparent PNG with RGBA channels.")
    return image


def rotate_rgba(image_rgba: np.ndarray, angle_deg: float) -> np.ndarray:
    """Rotate an RGBA image while preserving transparency and full bounds."""
    h, w = image_rgba.shape[:2]
    center = (w / 2, h / 2)
    matrix = cv2.getRotationMatrix2D(center, angle_deg, 1.0)

    cos_val = abs(matrix[0, 0])
    sin_val = abs(matrix[0, 1])
    new_w = int(h * sin_val + w * cos_val)
    new_h = int(h * cos_val + w * sin_val)

    matrix[0, 2] += (new_w / 2) - center[0]
    matrix[1, 2] += (new_h / 2) - center[1]

    return cv2.warpAffine(
        image_rgba,
        matrix,
        (new_w, new_h),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(0, 0, 0, 0),
    )


def alpha_blend(background_bgr: np.ndarray, overlay_rgba: np.ndarray, x: int, y: int) -> None:
    """Blend RGBA overlay into a BGR frame in-place with clipping."""
    bg_h, bg_w = background_bgr.shape[:2]
    ov_h, ov_w = overlay_rgba.shape[:2]

    x1 = max(0, x)
    y1 = max(0, y)
    x2 = min(bg_w, x + ov_w)
    y2 = min(bg_h, y + ov_h)

    if x1 >= x2 or y1 >= y2:
        return

    ov_x1 = x1 - x
    ov_y1 = y1 - y
    ov_x2 = ov_x1 + (x2 - x1)
    ov_y2 = ov_y1 + (y2 - y1)

    overlay_crop = overlay_rgba[ov_y1:ov_y2, ov_x1:ov_x2]
    overlay_rgb = overlay_crop[:, :, :3].astype(np.float32)
    alpha = (overlay_crop[:, :, 3:4].astype(np.float32)) / 255.0

    bg_roi = background_bgr[y1:y2, x1:x2].astype(np.float32)
    blended = alpha * overlay_rgb + (1.0 - alpha) * bg_roi
    background_bgr[y1:y2, x1:x2] = blended.astype(np.uint8)


def landmark_to_pixel(landmark, width: int, height: int) -> Optional[Tuple[int, int]]:
    """Convert normalized MediaPipe landmark coordinates to image pixels."""
    if landmark.visibility < 0.45:
        return None
    return int(landmark.x * width), int(landmark.y * height)


def draw_status(frame: np.ndarray, fps: float, tracking: bool, info: str = "") -> None:
    """Draw runtime information for user feedback and debugging."""
    status_text = "Pose: LOCKED" if tracking else "Pose: SEARCHING"
    status_color = (120, 240, 120) if tracking else (80, 170, 255)

    cv2.putText(frame, f"FPS: {fps:.1f}", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (130, 255, 130), 2)
    cv2.putText(frame, status_text, (20, 75), cv2.FONT_HERSHEY_SIMPLEX, 0.75, status_color, 2)
    if info:
        cv2.putText(frame, info, (20, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (200, 200, 255), 2)


# ==============================
# Virtual try-on core
# ==============================
class RealTimeVirtualTryOn:
    def __init__(self, dress_rgba: np.ndarray) -> None:
        self.dress_rgba = dress_rgba

        self.mp_pose = MP_POSE
        self.pose = self.mp_pose.Pose(
            static_image_mode=False,
            model_complexity=1,
            smooth_landmarks=True,
            min_detection_confidence=MIN_DETECTION_CONFIDENCE,
            min_tracking_confidence=MIN_TRACKING_CONFIDENCE,
        )

        self.cap = None
        self.prev_time = time.perf_counter()
        self.fps_smoothed = 0.0

    def open_camera(self) -> None:
        """Open camera with preferred settings."""
        self.cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_DSHOW)
        if not self.cap.isOpened():
            raise RuntimeError("Cannot open webcam.")

        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    def reconnect_camera(self) -> bool:
        """Attempt to recover from camera disconnection."""
        if self.cap is not None:
            self.cap.release()
            self.cap = None

        for _ in range(RECONNECT_ATTEMPTS):
            try:
                self.open_camera()
                return True
            except RuntimeError:
                time.sleep(RECONNECT_DELAY_SECONDS)
        return False

    def process_frame(self, frame_bgr: np.ndarray) -> Tuple[np.ndarray, bool]:
        """Run pose detection and overlay dress aligned to torso."""
        h, w = frame_bgr.shape[:2]

        # Mirror for natural smart-mirror interaction.
        frame_bgr = cv2.flip(frame_bgr, 1)

        # MediaPipe expects RGB input.
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        result = self.pose.process(frame_rgb)

        tracking_ok = False

        if result.pose_landmarks:
            lm = result.pose_landmarks.landmark
            left_shoulder = landmark_to_pixel(lm[self.mp_pose.PoseLandmark.LEFT_SHOULDER.value], w, h)
            right_shoulder = landmark_to_pixel(lm[self.mp_pose.PoseLandmark.RIGHT_SHOULDER.value], w, h)
            left_hip = landmark_to_pixel(lm[self.mp_pose.PoseLandmark.LEFT_HIP.value], w, h)
            right_hip = landmark_to_pixel(lm[self.mp_pose.PoseLandmark.RIGHT_HIP.value], w, h)

            if None not in (left_shoulder, right_shoulder, left_hip, right_hip):
                tracking_ok = True
                frame_bgr = self.overlay_dress(
                    frame_bgr,
                    left_shoulder,
                    right_shoulder,
                    left_hip,
                    right_hip,
                )

        return frame_bgr, tracking_ok

    def overlay_dress(
        self,
        frame_bgr: np.ndarray,
        left_shoulder: Tuple[int, int],
        right_shoulder: Tuple[int, int],
        left_hip: Tuple[int, int],
        right_hip: Tuple[int, int],
    ) -> np.ndarray:
        """Resize, rotate, and overlay dress image according to torso geometry."""
        ls = np.array(left_shoulder, dtype=np.float32)
        rs = np.array(right_shoulder, dtype=np.float32)
        lh = np.array(left_hip, dtype=np.float32)
        rh = np.array(right_hip, dtype=np.float32)

        shoulder_mid = (ls + rs) / 2.0
        hip_mid = (lh + rh) / 2.0

        shoulder_width = float(np.linalg.norm(rs - ls))
        if shoulder_width < MIN_SHOULDER_PIXELS:
            return frame_bgr

        torso_height = float(np.linalg.norm(hip_mid - shoulder_mid))
        target_w = max(int(shoulder_width * WIDTH_SCALE), 50)
        target_h = max(int(torso_height * HEIGHT_SCALE), 80)

        # Resize garment to torso dimensions.
        resized = cv2.resize(self.dress_rgba, (target_w, target_h), interpolation=cv2.INTER_AREA)

        # Rotate garment by shoulder slope angle.
        dx = rs[0] - ls[0]
        dy = rs[1] - ls[1]
        angle_deg = math.degrees(math.atan2(dy, dx))
        rotated = rotate_rgba(resized, angle_deg)

        # Anchor near upper torso so dress neck aligns around shoulders.
        gh, gw = rotated.shape[:2]
        anchor_x = int(shoulder_mid[0] - gw / 2)
        anchor_y = int(shoulder_mid[1] - gh * TOP_ANCHOR_OFFSET)

        alpha_blend(frame_bgr, rotated, anchor_x, anchor_y)

        # Debug markers for shoulders.
        cv2.circle(frame_bgr, tuple(ls.astype(int)), 5, (0, 255, 255), -1)
        cv2.circle(frame_bgr, tuple(rs.astype(int)), 5, (0, 255, 255), -1)

        return frame_bgr

    def update_fps(self) -> float:
        """Compute smoothed FPS for stable visual reporting."""
        now = time.perf_counter()
        dt = max(now - self.prev_time, 1e-6)
        self.prev_time = now
        instant_fps = 1.0 / dt
        self.fps_smoothed = instant_fps if self.fps_smoothed == 0.0 else (0.9 * self.fps_smoothed + 0.1 * instant_fps)
        return self.fps_smoothed

    def run(self) -> None:
        """Main real-time loop with graceful disconnect handling."""
        self.open_camera()
        cv2.namedWindow(WINDOW_NAME)

        disconnect_message = ""

        try:
            while True:
                if self.cap is None or not self.cap.isOpened():
                    recovered = self.reconnect_camera()
                    disconnect_message = "Camera reconnected." if recovered else "Camera disconnected. Reconnect failed."
                    if not recovered:
                        break

                ok, frame = self.cap.read()
                if not ok or frame is None:
                    recovered = self.reconnect_camera()
                    disconnect_message = "Camera signal lost. Reconnected." if recovered else "Camera signal lost."
                    if not recovered:
                        break
                    continue

                output, tracking = self.process_frame(frame)
                fps = self.update_fps()
                draw_status(output, fps, tracking, disconnect_message)
                disconnect_message = ""

                cv2.imshow(WINDOW_NAME, output)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    break

        finally:
            if self.cap is not None:
                self.cap.release()
                self.cap = None
            self.pose.close()
            cv2.destroyAllWindows()


def main() -> None:
    dress_rgba = load_rgba_image(DRESS_PNG_PATH)
    app = RealTimeVirtualTryOn(dress_rgba)
    app.run()


if __name__ == "__main__":
    main()
