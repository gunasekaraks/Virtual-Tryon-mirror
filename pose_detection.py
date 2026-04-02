import os
import urllib.request
from typing import Dict, Optional, Tuple

import cv2
import mediapipe as mp

POSE_LANDMARK_INDEX = {
    "left_shoulder": 11,
    "right_shoulder": 12,
    "left_elbow": 13,
    "right_elbow": 14,
    "left_wrist": 15,
    "right_wrist": 16,
    "left_hip": 23,
    "right_hip": 24,
}

DEFAULT_POSE_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/"
    "pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task"
)


def _download_pose_model(target_path: str) -> str:
    os.makedirs(os.path.dirname(target_path), exist_ok=True)
    if not os.path.exists(target_path):
        urllib.request.urlretrieve(DEFAULT_POSE_MODEL_URL, target_path)
    return target_path


class PoseDetector:
    def __init__(
        self,
        min_detection_confidence: float = 0.6,
        min_tracking_confidence: float = 0.6,
        model_complexity: int = 1,
    ) -> None:
        self._use_legacy = hasattr(mp, "solutions") and hasattr(mp.solutions, "pose")
        self._use_tasks = False

        if self._use_legacy:
            self.mp_pose = mp.solutions.pose
            self.pose = self.mp_pose.Pose(
                static_image_mode=False,
                model_complexity=model_complexity,
                min_detection_confidence=min_detection_confidence,
                min_tracking_confidence=min_tracking_confidence,
                smooth_landmarks=True,
            )
            return

        self._init_tasks_detector(min_detection_confidence, min_tracking_confidence)

    def _init_tasks_detector(self, min_detection_confidence: float, min_tracking_confidence: float) -> None:
        self._use_tasks = True
        from mediapipe.tasks import python as mp_tasks
        from mediapipe.tasks.python import vision as mp_vision

        base_dir = os.path.dirname(os.path.abspath(__file__))
        model_path = _download_pose_model(os.path.join(base_dir, "assets", "models", "pose_landmarker_lite.task"))

        options = mp_vision.PoseLandmarkerOptions(
            base_options=mp_tasks.BaseOptions(model_asset_path=model_path),
            running_mode=mp_vision.RunningMode.VIDEO,
            num_poses=1,
            min_pose_detection_confidence=min_detection_confidence,
            min_pose_presence_confidence=min_tracking_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )
        self.pose = mp_vision.PoseLandmarker.create_from_options(options)
        self._frame_timestamp_ms = 0

    def detect(self, frame_bgr) -> Dict[str, Tuple[int, int]]:
        if self._use_tasks:
            return self._detect_tasks(frame_bgr)

        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        result = self.pose.process(frame_rgb)

        if not result.pose_landmarks:
            return {}

        h, w = frame_bgr.shape[:2]
        landmarks = result.pose_landmarks.landmark

        keypoints = {
            "left_shoulder": self._to_pixel(landmarks[self.mp_pose.PoseLandmark.LEFT_SHOULDER.value], w, h),
            "right_shoulder": self._to_pixel(landmarks[self.mp_pose.PoseLandmark.RIGHT_SHOULDER.value], w, h),
            "left_hip": self._to_pixel(landmarks[self.mp_pose.PoseLandmark.LEFT_HIP.value], w, h),
            "right_hip": self._to_pixel(landmarks[self.mp_pose.PoseLandmark.RIGHT_HIP.value], w, h),
            "left_elbow": self._to_pixel(landmarks[self.mp_pose.PoseLandmark.LEFT_ELBOW.value], w, h),
            "right_elbow": self._to_pixel(landmarks[self.mp_pose.PoseLandmark.RIGHT_ELBOW.value], w, h),
            "left_wrist": self._to_pixel(landmarks[self.mp_pose.PoseLandmark.LEFT_WRIST.value], w, h),
            "right_wrist": self._to_pixel(landmarks[self.mp_pose.PoseLandmark.RIGHT_WRIST.value], w, h),
        }

        required = ["left_shoulder", "right_shoulder", "left_hip", "right_hip"]
        if not all(k in keypoints for k in required):
            return {}

        return keypoints

    def _detect_tasks(self, frame_bgr) -> Dict[str, Tuple[int, int]]:
        h, w = frame_bgr.shape[:2]
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)

        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
        self._frame_timestamp_ms += 33
        result = self.pose.detect_for_video(mp_image, self._frame_timestamp_ms)

        if not result.pose_landmarks:
            return {}

        landmarks = result.pose_landmarks[0]
        keypoints = {}
        for name, idx in POSE_LANDMARK_INDEX.items():
            if idx >= len(landmarks):
                keypoints[name] = None
                continue
            keypoints[name] = self._tasks_to_pixel(landmarks[idx], w, h)

        required = ["left_shoulder", "right_shoulder", "left_hip", "right_hip"]
        if not all(keypoints.get(k) is not None for k in required):
            return {}

        return keypoints

    @staticmethod
    def _to_pixel(landmark, width: int, height: int) -> Optional[Tuple[int, int]]:
        # Visibility threshold avoids unstable points when user exits the frame.
        if landmark.visibility < 0.45:
            return None

        x = int(landmark.x * width)
        y = int(landmark.y * height)
        return x, y

    @staticmethod
    def _tasks_to_pixel(landmark, width: int, height: int) -> Optional[Tuple[int, int]]:
        visibility = getattr(landmark, "visibility", 1.0)
        presence = getattr(landmark, "presence", 1.0)
        if visibility < 0.45 or presence < 0.45:
            return None

        x = int(landmark.x * width)
        y = int(landmark.y * height)
        return x, y

    def close(self) -> None:
        if hasattr(self.pose, "close"):
            self.pose.close()
