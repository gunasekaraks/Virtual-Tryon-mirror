import math
from typing import Dict, Optional, Tuple

import cv2
import numpy as np


class GarmentOverlay:
    def __init__(self, garments: Dict[str, np.ndarray]) -> None:
        self.garments = garments

    @staticmethod
    def load_garments(garment_paths: Dict[str, str]) -> Dict[str, np.ndarray]:
        loaded = {}
        for name, path in garment_paths.items():
            image = cv2.imread(path, cv2.IMREAD_UNCHANGED)
            if image is None:
                continue
            if image.shape[2] != 4:
                continue
            loaded[name] = image
        return loaded

    def apply(
        self,
        frame_bgr: np.ndarray,
        landmarks: Dict[str, Optional[Tuple[int, int]]],
        garment_name: str,
    ) -> np.ndarray:
        if garment_name not in self.garments:
            return frame_bgr

        required = ["left_shoulder", "right_shoulder", "left_hip", "right_hip"]
        if not all(landmarks.get(k) is not None for k in required):
            return frame_bgr

        ls = np.array(landmarks["left_shoulder"], dtype=np.float32)
        rs = np.array(landmarks["right_shoulder"], dtype=np.float32)
        lh = np.array(landmarks["left_hip"], dtype=np.float32)
        rh = np.array(landmarks["right_hip"], dtype=np.float32)

        shoulder_mid = (ls + rs) / 2.0
        hip_mid = (lh + rh) / 2.0

        shoulder_width = np.linalg.norm(rs - ls)
        torso_height = np.linalg.norm(hip_mid - shoulder_mid)

        # Scale factors are empirical defaults for dress PNGs.
        target_w = max(int(shoulder_width * 2.1), 50)
        target_h = max(int(torso_height * 2.8), 80)

        garment = self.garments[garment_name]
        garment_resized = cv2.resize(garment, (target_w, target_h), interpolation=cv2.INTER_AREA)

        dx = rs[0] - ls[0]
        dy = rs[1] - ls[1]
        angle_deg = math.degrees(math.atan2(dy, dx))

        garment_rotated = self._rotate_rgba(garment_resized, angle_deg)

        gh, gw = garment_rotated.shape[:2]
        anchor_x = int(shoulder_mid[0] - gw / 2)
        anchor_y = int(shoulder_mid[1] - gh * 0.22)

        self._alpha_blend(frame_bgr, garment_rotated, anchor_x, anchor_y)
        return frame_bgr

    @staticmethod
    def _rotate_rgba(image_rgba: np.ndarray, angle_deg: float) -> np.ndarray:
        h, w = image_rgba.shape[:2]
        center = (w / 2, h / 2)
        matrix = cv2.getRotationMatrix2D(center, angle_deg, 1.0)

        cos_a = abs(matrix[0, 0])
        sin_a = abs(matrix[0, 1])
        new_w = int((h * sin_a) + (w * cos_a))
        new_h = int((h * cos_a) + (w * sin_a))

        matrix[0, 2] += (new_w / 2) - center[0]
        matrix[1, 2] += (new_h / 2) - center[1]

        rotated = cv2.warpAffine(
            image_rgba,
            matrix,
            (new_w, new_h),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(0, 0, 0, 0),
        )
        return rotated

    @staticmethod
    def _alpha_blend(background_bgr: np.ndarray, overlay_rgba: np.ndarray, x: int, y: int) -> None:
        bh, bw = background_bgr.shape[:2]
        oh, ow = overlay_rgba.shape[:2]

        x1 = max(0, x)
        y1 = max(0, y)
        x2 = min(bw, x + ow)
        y2 = min(bh, y + oh)

        if x1 >= x2 or y1 >= y2:
            return

        overlay_x1 = x1 - x
        overlay_y1 = y1 - y
        overlay_x2 = overlay_x1 + (x2 - x1)
        overlay_y2 = overlay_y1 + (y2 - y1)

        overlay_crop = overlay_rgba[overlay_y1:overlay_y2, overlay_x1:overlay_x2]
        overlay_rgb = overlay_crop[:, :, :3].astype(np.float32)
        alpha = (overlay_crop[:, :, 3:4].astype(np.float32)) / 255.0

        background_roi = background_bgr[y1:y2, x1:x2].astype(np.float32)
        blended = alpha * overlay_rgb + (1.0 - alpha) * background_roi
        background_bgr[y1:y2, x1:x2] = blended.astype(np.uint8)
