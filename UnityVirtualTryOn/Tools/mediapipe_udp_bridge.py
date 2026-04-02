import json
import socket
import time
import importlib

import cv2
import mediapipe as mp

try:
    MP_POSE = mp.solutions.pose
except AttributeError:
    # Some MediaPipe builds do not expose `solutions` at top-level.
    MP_POSE = importlib.import_module("mediapipe.python.solutions.pose")


UDP_HOST = "127.0.0.1"
UDP_PORT = 5055
CAMERA_INDEX = 0


def main() -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_DSHOW)

    if not cap.isOpened():
        raise RuntimeError("Unable to open camera")

    pose = MP_POSE.Pose(
        static_image_mode=False,
        model_complexity=1,
        min_detection_confidence=0.6,
        min_tracking_confidence=0.6,
        smooth_landmarks=True,
    )

    pose_landmark = MP_POSE.PoseLandmark
    landmark_map = {
        pose_landmark.LEFT_SHOULDER: "left_shoulder",
        pose_landmark.RIGHT_SHOULDER: "right_shoulder",
        pose_landmark.LEFT_HIP: "left_hip",
        pose_landmark.RIGHT_HIP: "right_hip",
        pose_landmark.LEFT_ELBOW: "left_elbow",
        pose_landmark.RIGHT_ELBOW: "right_elbow",
        pose_landmark.LEFT_WRIST: "left_wrist",
        pose_landmark.RIGHT_WRIST: "right_wrist",
    }

    try:
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                continue

            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = pose.process(rgb)

            payload = {
                "frame": {
                    "timestampMs": int(time.time() * 1000),
                    "landmarks": [],
                }
            }

            if result.pose_landmarks:
                lm = result.pose_landmarks.landmark
                for key, name in landmark_map.items():
                    item = lm[key.value]
                    payload["frame"]["landmarks"].append(
                        {
                            "name": name,
                            "x": float(item.x),
                            "y": float(item.y),
                            "z": float(item.z),
                            "visibility": float(item.visibility),
                        }
                    )

            message = json.dumps(payload).encode("utf-8")
            sock.sendto(message, (UDP_HOST, UDP_PORT))

            cv2.imshow("MediaPipe Bridge", frame)
            if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                break

    finally:
        pose.close()
        cap.release()
        sock.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
