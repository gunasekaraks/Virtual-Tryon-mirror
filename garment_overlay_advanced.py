import math
from typing import Dict, Optional, Tuple

import cv2
import numpy as np


class GarmentOverlayAdvanced:
    def __init__(self, garments: Dict[str, np.ndarray], debug_mode: bool = True) -> None:
        self.garments = garments
        self.debug_mode = debug_mode

        # Tunable parameters (adjustable with keyboard in real-time).
        self.fit_width_scale = 2.1
        self.fit_height_scale = 2.8
        self.fit_top_offset = 0.22
        self.fit_x_center_offset = 0.0
        self.fit_y_center_offset = 0.0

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

    def apply(
        self,
        frame_bgr: np.ndarray,
        landmarks: Dict[str, Optional[Tuple[int, int]]],
        garment_name: str,
    ) -> Tuple[np.ndarray, Dict]:
        """Apply dress overlay and return frame + metadata for debug rendering."""
        metadata = {"shoulder_mid": None, "hip_mid": None, "anchor": None, "scaled_size": None}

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
        torso_center = (shoulder_mid + hip_mid) / 2.0

        shoulder_width = np.linalg.norm(rs - ls)
        torso_height = np.linalg.norm(hip_mid - shoulder_mid)

        # Compute scaling with improved aspect-ratio awareness.
        target_w = max(int(shoulder_width * self.fit_width_scale), 50)
        target_h = max(int(torso_height * self.fit_height_scale), 80)

        garment = self.garments[garment_name]
        garment_resized = cv2.resize(garment, (target_w, target_h), interpolation=cv2.INTER_AREA)

        # Compute rotation from shoulder slope.
        dx = rs[0] - ls[0]
        dy = rs[1] - ls[1]
        angle_deg = math.degrees(math.atan2(dy, dx))
        garment_rotated = self._rotate_rgba(garment_resized, angle_deg)

        gh, gw = garment_rotated.shape[:2]

        # Improved anchor calculation: center on torso, then apply offsets.
        anchor_x = int(shoulder_mid[0] - gw / 2 + self.fit_x_center_offset)
        anchor_y = int(shoulder_mid[1] - gh * self.fit_top_offset + self.fit_y_center_offset)

        self._alpha_blend(frame_bgr, garment_rotated, anchor_x, anchor_y)

        # Store metadata for debug visualization.
        metadata["shoulder_mid"] = tuple(shoulder_mid.astype(int))
        metadata["hip_mid"] = tuple(hip_mid.astype(int))
        metadata["torso_center"] = tuple(torso_center.astype(int))
        metadata["left_shoulder"] = tuple(ls.astype(int))
        metadata["right_shoulder"] = tuple(rs.astype(int))
        metadata["left_hip"] = tuple(lh.astype(int))
        metadata["right_hip"] = tuple(rh.astype(int))
        metadata["anchor"] = (anchor_x, anchor_y)
        metadata["scaled_size"] = (target_w, target_h)
        metadata["garment_size"] = garment_rotated.shape[:2]
        metadata["shoulder_width"] = shoulder_width
        metadata["torso_height"] = torso_height

        return frame_bgr, metadata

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

    def draw_debug_overlay(self, frame: np.ndarray, metadata: Dict) -> np.ndarray:
        """Draw debug visualization showing body landmarks, dress bounds, and tuning values."""
        if not self.debug_mode or not metadata.get("shoulder_mid"):
            return frame

        h, w = frame.shape[:2]

        # Draw body skeleton.
        if metadata.get("left_shoulder") and metadata.get("right_shoulder"):
            cv2.line(frame, metadata["left_shoulder"], metadata["right_shoulder"], (200, 200, 0), 2)
        if metadata.get("left_shoulder") and metadata.get("left_hip"):
            cv2.line(frame, metadata["left_shoulder"], metadata["left_hip"], (200, 200, 0), 2)
        if metadata.get("right_shoulder") and metadata.get("right_hip"):
            cv2.line(frame, metadata["right_shoulder"], metadata["right_hip"], (200, 200, 0), 2)
        if metadata.get("left_hip") and metadata.get("right_hip"):
            cv2.line(frame, metadata["left_hip"], metadata["right_hip"], (200, 200, 0), 2)

        # Draw body landmarks.
        for key in ["left_shoulder", "right_shoulder", "left_hip", "right_hip"]:
            if metadata.get(key):
                cv2.circle(frame, metadata[key], 6, (0, 255, 255), -1)

        # Draw torso center.
        if metadata.get("torso_center"):
            cv2.circle(frame, metadata["torso_center"], 5, (0, 255, 0), -1)

        # Draw dress anchor point.
        if metadata.get("anchor"):
            cv2.circle(frame, metadata["anchor"], 8, (0, 0, 255), 2)

        # Draw dress bounding box estimation.
        if metadata.get("anchor") and metadata.get("garment_size"):
            ax, ay = metadata["anchor"]
            gh, gw = metadata["garment_size"]
            cv2.rectangle(frame, (ax, ay), (ax + gw, ay + gh), (255, 0, 0), 2)

        # Draw tuning panel.
        panel_h = 140
        cv2.rectangle(frame, (10, 10), (400, 10 + panel_h), (40, 40, 40), -1)
        cv2.rectangle(frame, (10, 10), (400, 10 + panel_h), (200, 200, 200), 1)

        y_text = 30
        cv2.putText(frame, "=== Fit Tuning (Press keys to adjust) ===", (20, y_text), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (100, 255, 100), 1)

        y_text += 25
        cv2.putText(frame, f"Width Scale:  {self.fit_width_scale:.2f}  (W/w: +/-)", (20, y_text), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

        y_text += 20
        cv2.putText(frame, f"Height Scale: {self.fit_height_scale:.2f}  (H/h: +/-)", (20, y_text), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

        y_text += 20
        cv2.putText(frame, f"Top Offset:   {self.fit_top_offset:.2f}  (T/t: +/-)", (20, y_text), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

        y_text += 20
        cv2.putText(frame, f"X Offset:     {self.fit_x_center_offset:.1f}  (X/x: +/-)", (20, y_text), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

        y_text += 20
        cv2.putText(frame, f"Y Offset:     {self.fit_y_center_offset:.1f}  (Y/y: +/-)", (20, y_text), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

        return frame

    def handle_tuning_key(self, key_code: int) -> None:
        """Adjust tuning parameters with keyboard input."""
        step = 0.05
        step_offset = 5.0

        if key_code == ord("W"):
            self.fit_width_scale += step
        elif key_code == ord("w"):
            self.fit_width_scale = max(0.5, self.fit_width_scale - step)
        elif key_code == ord("H"):
            self.fit_height_scale += step
        elif key_code == ord("h"):
            self.fit_height_scale = max(0.5, self.fit_height_scale - step)
        elif key_code == ord("T"):
            self.fit_top_offset += step
        elif key_code == ord("t"):
            self.fit_top_offset = max(0.0, self.fit_top_offset - step)
        elif key_code == ord("X"):
            self.fit_x_center_offset += step_offset
        elif key_code == ord("x"):
            self.fit_x_center_offset -= step_offset
        elif key_code == ord("Y"):
            self.fit_y_center_offset += step_offset
        elif key_code == ord("y"):
            self.fit_y_center_offset -= step_offset
        elif key_code == ord("R"):
            # Reset to defaults.
            self.fit_width_scale = 2.1
            self.fit_height_scale = 2.8
            self.fit_top_offset = 0.22
            self.fit_x_center_offset = 0.0
            self.fit_y_center_offset = 0.0
