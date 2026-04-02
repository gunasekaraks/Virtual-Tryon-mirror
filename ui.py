from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np


class MirrorUI:
    def __init__(self, garment_names: List[str], panel_width: int = 320) -> None:
        self.garment_names = garment_names
        self.panel_width = panel_width
        self.selected_index = 0 if garment_names else -1
        self._item_boxes: Dict[int, Tuple[int, int, int, int]] = {}

    @property
    def selected_garment(self) -> Optional[str]:
        if self.selected_index < 0 or self.selected_index >= len(self.garment_names):
            return None
        return self.garment_names[self.selected_index]

    def on_mouse(self, event, x, y, _flags, _userdata) -> None:
        if event != cv2.EVENT_LBUTTONDOWN:
            return

        for idx, (x1, y1, x2, y2) in self._item_boxes.items():
            if x1 <= x <= x2 and y1 <= y <= y2:
                self.selected_index = idx
                return

    def draw(self, frame_bgr: np.ndarray, fps: float, pose_tracked: bool) -> np.ndarray:
        h, w = frame_bgr.shape[:2]
        x0 = max(0, w - self.panel_width)

        panel = frame_bgr.copy()
        cv2.rectangle(panel, (x0, 0), (w, h), (20, 20, 20), thickness=-1)
        frame_bgr = cv2.addWeighted(panel, 0.55, frame_bgr, 0.45, 0)

        cv2.putText(frame_bgr, "Virtual Try-On", (x0 + 20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
        cv2.putText(frame_bgr, f"FPS: {fps:.1f}", (x0 + 20, 75), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (180, 255, 180), 2)

        status = "Pose: LOCKED" if pose_tracked else "Pose: SEARCHING"
        status_color = (120, 240, 120) if pose_tracked else (80, 170, 255)
        cv2.putText(frame_bgr, status, (x0 + 20, 105), cv2.FONT_HERSHEY_SIMPLEX, 0.65, status_color, 2)

        cv2.putText(frame_bgr, "Select Garment", (x0 + 20, 145), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)

        self._item_boxes.clear()
        y = 170
        box_h = 56

        for idx, name in enumerate(self.garment_names):
            y1 = y + idx * (box_h + 12)
            y2 = y1 + box_h
            x1 = x0 + 16
            x2 = w - 16

            selected = idx == self.selected_index
            bg = (60, 120, 60) if selected else (50, 50, 50)
            border = (150, 255, 150) if selected else (100, 100, 100)

            cv2.rectangle(frame_bgr, (x1, y1), (x2, y2), bg, thickness=-1)
            cv2.rectangle(frame_bgr, (x1, y1), (x2, y2), border, thickness=2)

            label = f"{idx + 1}. {name}"
            cv2.putText(frame_bgr, label, (x1 + 14, y1 + 35), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

            self._item_boxes[idx] = (x1, y1, x2, y2)

        cv2.putText(frame_bgr, "Keys: [1..9] pick, [Q] quit", (x0 + 20, h - 30), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (220, 220, 220), 1)
        return frame_bgr

    def handle_key(self, key_code: int) -> None:
        if ord("1") <= key_code <= ord("9"):
            idx = key_code - ord("1")
            if idx < len(self.garment_names):
                self.selected_index = idx
