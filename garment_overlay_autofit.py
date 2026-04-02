import math
from typing import Dict, Optional, Tuple

import cv2
import numpy as np


class GarmentOverlayAutoFit:
    def __init__(self, garments: Dict[str, np.ndarray]) -> None:
        self.garments = garments

        # Auto-calibrated parameters (optimized per garment).
        self.fit_params = {}

        # Default baseline parameters used for first-time fitting.
        self.baseline_width_scale = 2.1
        self.baseline_height_scale = 2.8
        self.baseline_top_offset = 0.22
        self.baseline_x_offset = 0.0
        self.baseline_y_offset = 0.0

    @staticmethod
    def load_garments(garment_paths: Dict[str, str]) -> Dict[str, np.ndarray]:
        loaded = {}
        for name, path in garment_paths.items():
            image = cv2.imread(path, cv2.IMREAD_UNCHANGED)
            if image is None:
                continue
            if image.ndim != 3 or image.shape[2] != 4:
                continue
            loaded[name] = image
        return loaded

    def _get_fit_params(self, garment_name: str) -> Dict[str, float]:
        """Retrieve or initialize fit parameters for a garment."""
        if garment_name not in self.fit_params:
            self.fit_params[garment_name] = {
                "width_scale": self.baseline_width_scale,
                "height_scale": self.baseline_height_scale,
                "top_offset": self.baseline_top_offset,
                "x_offset": self.baseline_x_offset,
                "y_offset": self.baseline_y_offset,
            }
        return self.fit_params[garment_name]

    def apply(
        self,
        frame_bgr: np.ndarray,
        landmarks: Dict[str, Optional[Tuple[int, int]]],
        garment_name: str,
    ) -> Tuple[np.ndarray, Dict]:
        """Apply dress overlay with automatic fit optimization."""
        metadata = {"shoulder_mid": None, "hip_mid": None, "anchor": None}

        if garment_name not in self.garments:
            return frame_bgr, metadata

        required = ["left_shoulder", "right_shoulder", "left_hip", "right_hip"]
        if not all(landmarks.get(k) is not None for k in required):
            return frame_bgr, metadata

        ls = np.array(landmarks["left_shoulder"], dtype=np.float32)
        rs = np.array(landmarks["right_shoulder"], dtype=np.float32)
        lh = np.array(landmarks["left_hip"], dtype=np.float32)
        rh = np.array(landmarks["right_hip"], dtype=np.float32)

        shoulder_mid = (ls + rs) / 2.0
        hip_mid = (lh + rh) / 2.0

        shoulder_width = np.linalg.norm(rs - ls)
        torso_height = np.linalg.norm(hip_mid - shoulder_mid)

        # Retrieve fit parameters for this garment (auto-calibrated).
        params = self._get_fit_params(garment_name)

        # Compute scaling using stored or default parameters.
        target_w = max(int(shoulder_width * params["width_scale"]), 50)
        target_h = max(int(torso_height * params["height_scale"]), 80)

        garment = self.garments[garment_name]
        garment_resized = cv2.resize(garment, (target_w, target_h), interpolation=cv2.INTER_AREA)

        # Compute rotation from shoulder slope.
        dx = rs[0] - ls[0]
        dy = rs[1] - ls[1]
        angle_deg = math.degrees(math.atan2(dy, dx))
        garment_rotated = self._rotate_rgba(garment_resized, angle_deg)

        gh, gw = garment_rotated.shape[:2]

        # Anchor calculation with auto-fit offsets.
        anchor_x = int(shoulder_mid[0] - gw / 2 + params["x_offset"])
        anchor_y = int(shoulder_mid[1] - gh * params["top_offset"] + params["y_offset"])

        self._alpha_blend(frame_bgr, garment_rotated, anchor_x, anchor_y)

        # Store metadata for analysis.
        metadata["shoulder_mid"] = tuple(shoulder_mid.astype(int))
        metadata["hip_mid"] = tuple(hip_mid.astype(int))
        metadata["left_shoulder"] = tuple(ls.astype(int))
        metadata["right_shoulder"] = tuple(rs.astype(int))
        metadata["left_hip"] = tuple(lh.astype(int))
        metadata["right_hip"] = tuple(rh.astype(int))
        metadata["anchor"] = (anchor_x, anchor_y)
        metadata["shoulder_width"] = shoulder_width
        metadata["torso_height"] = torso_height
        metadata["garment_name"] = garment_name

        return frame_bgr, metadata

    def auto_calibrate(
        self,
        garment_name: str,
        shoulder_width: float,
        torso_height: float,
        garment: np.ndarray,
    ) -> None:
        """Auto-calibrate fit parameters for a garment based on aspect ratio and size."""
        if garment_name not in self.fit_params:
            self.fit_params[garment_name] = {}

        params = self.fit_params[garment_name]

        # Aspect ratio analysis: compute garment's natural aspect ratio.
        gh, gw = garment.shape[:2]
        garment_aspect = gw / max(gh, 1)
        body_aspect = shoulder_width / max(torso_height, 1)

        # Adaptive width scaling based on body vs garment aspect ratio.
        aspect_ratio = body_aspect / max(garment_aspect, 0.1)
        params["width_scale"] = 2.0 + (aspect_ratio - 1.0) * 0.3
        params["width_scale"] = max(1.5, min(3.5, params["width_scale"]))

        # Height scaling ensures dress covers torso + margin.
        params["height_scale"] = 2.6 + (torso_height / max(shoulder_width, 1)) * 0.2
        params["height_scale"] = max(2.2, min(3.2, params["height_scale"]))

        # Top offset: position neck slightly above shoulder_mid.
        params["top_offset"] = 0.18 + (torso_height / max(shoulder_width, 1)) * 0.05
        params["top_offset"] = max(0.12, min(0.28, params["top_offset"]))

        # Center offsets default to 0 (no lateral shift).
        params["x_offset"] = 0.0
        params["y_offset"] = 0.0

    @staticmethod
    def _rotate_rgba(image_rgba: np.ndarray, angle_deg: float) -> np.ndarray:
        """Rotate RGBA image while preserving transparency."""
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
        """Alpha blend with safe clipping."""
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
