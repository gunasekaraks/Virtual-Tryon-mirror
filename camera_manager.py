import cv2


def _candidate_backends():
    backends = []
    for attr in ("CAP_DSHOW", "CAP_MSMF", "CAP_ANY"):
        value = getattr(cv2, attr, None)
        if value is not None:
            backends.append((attr, value))
    return backends


def list_available_cameras(max_index: int = 10) -> dict:
    """Scan for available camera devices and return their indices and basic info."""
    available = {}

    for idx in range(max_index):
        for backend_name, backend in _candidate_backends():
            cap = cv2.VideoCapture(idx, backend)
            try:
                if not cap.isOpened():
                    continue

                ok, _ = cap.read()
                if not ok:
                    continue

                available[idx] = {"name": f"Camera {idx}", "backend": backend_name}
                break
            finally:
                cap.release()

    return available


def print_available_cameras() -> None:
    """Print all available cameras to console."""
    cameras = list_available_cameras()

    if not cameras:
        print("No cameras found.")
        return

    print("Available Cameras:")
    print("-" * 50)
    for idx, info in cameras.items():
        print(f"  Index {idx}: {info['name']} (Backend: {info['backend']})")
    print("-" * 50)


def get_camera_index(user_choice: int = None) -> int:
    """Return the camera index to use. If user_choice is None, use the first available."""
    cameras = list_available_cameras()

    if not cameras:
        raise RuntimeError("No cameras found on this system.")

    if user_choice is not None:
        if user_choice in cameras:
            return user_choice
        else:
            print(f"Camera index {user_choice} not found. Available: {list(cameras.keys())}")
            return list(cameras.keys())[0]

    return list(cameras.keys())[0]


if __name__ == "__main__":
    print_available_cameras()
