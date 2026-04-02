import cv2


def _backend_candidates():
    candidates = []
    for attr in ("CAP_DSHOW", "CAP_MSMF", "CAP_ANY"):
        value = getattr(cv2, attr, None)
        if value is not None:
            candidates.append(value)
    return candidates


class CameraStream:
    def __init__(self, camera_id: int = 0, width: int = 1280, height: int = 720) -> None:
        self.camera_id = camera_id
        self.width = width
        self.height = height
        self.capture = None

    def _candidate_ids(self):
        # Try requested index first, then fallback to common device IDs.
        common_ids = [0, 1, 2, 3, 4, 5]
        ids = [self.camera_id]
        ids.extend([idx for idx in common_ids if idx != self.camera_id])
        return ids

    def start(self) -> None:
        self.capture = None
        for candidate_id in self._candidate_ids():
            for backend in _backend_candidates():
                capture = cv2.VideoCapture(candidate_id, backend)
                if not capture.isOpened():
                    capture.release()
                    continue

                ok, _ = capture.read()
                if not ok:
                    capture.release()
                    continue

                self.capture = capture
                self.camera_id = candidate_id
                break

            if self.capture is not None:
                break

        if self.capture is None:
            raise RuntimeError("Unable to open camera. Check camera permissions and device index.")

        # Some Windows webcam drivers can block/hang when forcing resolution.
        # Keep the native stream settings for maximum compatibility.

    def read(self):
        if self.capture is None:
            raise RuntimeError("CameraStream.start() must be called before read().")

        ok, frame = self.capture.read()
        if not ok:
            return None

        # Mirror view for natural smart-mirror interaction.
        return cv2.flip(frame, 1)

    def stop(self) -> None:
        if self.capture is not None:
            self.capture.release()
            self.capture = None
