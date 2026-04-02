import math
from typing import Dict, Optional, Tuple

import cv2
import numpy as np


class GarmentOverlay:
    def __init__(self, garments: Dict[str, np.ndarray]) -> None:
        self.garments = garments
        self._smoothed_quad: Optional[np.ndarray] = None
        self._smooth_alpha = 0.65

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
        hip_width = np.linalg.norm(rh - lh)
        torso_height = np.linalg.norm(hip_mid - shoulder_mid)

        if shoulder_width < 10 or torso_height < 20:
            return frame_bgr

        # Build a torso-oriented basis from shoulders and shoulder->hip direction.
        x_axis = rs - ls
        x_norm = np.linalg.norm(x_axis)
        if x_norm < 1e-6:
            return frame_bgr
        x_axis /= x_norm

        y_axis = hip_mid - shoulder_mid
        y_norm = np.linalg.norm(y_axis)
        if y_norm < 1e-6:
            return frame_bgr
        y_axis /= y_norm

        # Use separate top/bottom widths to keep the dress shape closer to torso geometry.
        top_half_w = max(shoulder_width * 0.66, 20.0)
        bottom_half_w = max(max(hip_width, shoulder_width) * 0.85, top_half_w * 1.05)

        top_y_offset = -0.08 * torso_height
        bottom_y_offset = 0.28 * torso_height

        target_quad = np.array(
            [
                shoulder_mid - x_axis * top_half_w + y_axis * top_y_offset,
                shoulder_mid + x_axis * top_half_w + y_axis * top_y_offset,
                hip_mid + x_axis * bottom_half_w + y_axis * bottom_y_offset,
                hip_mid - x_axis * bottom_half_w + y_axis * bottom_y_offset,
            ],
            dtype=np.float32,
        )

        if self._smoothed_quad is None:
            self._smoothed_quad = target_quad.copy()
        else:
            self._smoothed_quad = (
                self._smooth_alpha * self._smoothed_quad
                + (1.0 - self._smooth_alpha) * target_quad
            )

        garment = self.garments[garment_name]
        garment_bbox = self._visible_bbox(garment)
        if garment_bbox is None:
            return frame_bgr

        gx, gy, gw, gh = garment_bbox
        src_quad = np.array(
            [
                [gx + gw * 0.20, gy + gh * 0.05],
                [gx + gw * 0.80, gy + gh * 0.05],
                [gx + gw * 0.88, gy + gh * 0.98],
                [gx + gw * 0.12, gy + gh * 0.98],
            ],
            dtype=np.float32,
        )

        warped = self._warp_rgba_to_frame(garment, src_quad, self._smoothed_quad, frame_bgr.shape[1], frame_bgr.shape[0])
        self._alpha_blend_fullframe(frame_bgr, warped)
        return frame_bgr

    @staticmethod
    def _visible_bbox(image_rgba: np.ndarray) -> Optional[Tuple[int, int, int, int]]:
        alpha = image_rgba[:, :, 3]
        ys, xs = np.where(alpha > 0)
        if len(xs) == 0 or len(ys) == 0:
            return None

        x1 = int(xs.min())
        y1 = int(ys.min())
        x2 = int(xs.max())
        y2 = int(ys.max())
        return x1, y1, (x2 - x1 + 1), (y2 - y1 + 1)

    @staticmethod
    def _warp_rgba_to_frame(
        garment_rgba: np.ndarray,
        src_quad: np.ndarray,
        dst_quad: np.ndarray,
        out_w: int,
        out_h: int,
    ) -> np.ndarray:
        matrix = cv2.getPerspectiveTransform(src_quad, dst_quad.astype(np.float32))
        return cv2.warpPerspective(
            garment_rgba,
            matrix,
            (out_w, out_h),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(0, 0, 0, 0),
        )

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

    @staticmethod
    def _alpha_blend_fullframe(background_bgr: np.ndarray, overlay_rgba: np.ndarray) -> None:
        overlay_rgb = overlay_rgba[:, :, :3].astype(np.float32)
        alpha = (overlay_rgba[:, :, 3:4].astype(np.float32)) / 255.0

        background_f = background_bgr.astype(np.float32)
        blended = alpha * overlay_rgb + (1.0 - alpha) * background_f
        background_bgr[:, :, :] = blended.astype(np.uint8)
