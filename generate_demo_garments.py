import os

import cv2
import numpy as np


def make_garment(path: str, body_color_bgr: tuple[int, int, int], accent_color_bgr: tuple[int, int, int]) -> None:
    h, w = 1200, 800
    canvas = np.zeros((h, w, 4), dtype=np.uint8)

    # Dress silhouette polygon.
    pts = np.array(
        [
            [260, 180],
            [540, 180],
            [600, 350],
            [700, 980],
            [100, 980],
            [200, 350],
        ],
        dtype=np.int32,
    )

    cv2.fillPoly(canvas, [pts], (*body_color_bgr, 230))

    # Neck cutout.
    cv2.ellipse(canvas, (400, 210), (80, 45), 0, 0, 360, (0, 0, 0, 0), -1)

    # Waist belt.
    cv2.rectangle(canvas, (200, 450), (600, 500), (*accent_color_bgr, 240), -1)

    # Decorative vertical stripes.
    for x in range(240, 561, 80):
        cv2.line(canvas, (x, 520), (x, 950), (*accent_color_bgr, 180), 12)

    # Soft edge smoothing for nicer alpha boundaries.
    alpha = canvas[:, :, 3]
    alpha = cv2.GaussianBlur(alpha, (5, 5), 0)
    canvas[:, :, 3] = alpha

    cv2.imwrite(path, canvas)


def main() -> None:
    out_dir = os.path.join("assets", "garments")
    os.makedirs(out_dir, exist_ok=True)

    make_garment(os.path.join(out_dir, "ruby_evening_dress.png"), (45, 45, 195), (210, 210, 255))
    make_garment(os.path.join(out_dir, "emerald_gown.png"), (60, 145, 70), (180, 240, 190))
    make_garment(os.path.join(out_dir, "midnight_formal.png"), (35, 35, 35), (170, 190, 210))

    print("Generated demo garments in assets/garments")


if __name__ == "__main__":
    main()
