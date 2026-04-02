# Virtual Try-On Smart Mirror (Python + OpenCV + MediaPipe)

## Project Status

This repository is a work in progress and is actively being improved over time.

Planned improvements include better fit quality, more robust tracking, and a richer UI/UX.

A modular, real-time virtual try-on system for clothing retail that:
- Detects a person in front of the camera
- Tracks body pose landmarks in real time
- Overlays transparent PNG garments on the torso
- Lets users switch between multiple dresses live
- Is structured for future 3D garment pipeline extensions

## Project Structure

```text
virtual_tryon_mirror/
  assets/
    garments/
      (put transparent PNG dress files here)
  camera.py
  pose_detection.py
  garment_overlay.py
  ui.py
  main.py
  requirements.txt
  README.md
```

## Installation

1. Create and activate a virtual environment (recommended)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. Install dependencies

```powershell
pip install -r requirements.txt
```

## Add Garments

- Add transparent `.png` dress images to `assets/garments/`.
- PNG files must include an alpha channel (RGBA).
- Suggested artwork style:
  - front-facing garments
  - transparent background
  - dress roughly centered in image

Example file names:
- `red_evening_gown.png`
- `summer_dress_blue.png`
- `formal_black_dress.png`

## Run

```powershell
python main.py
```

## Controls

- Mouse click on garment panel: select garment
- Number keys `1..9`: quick selection
- `Q` or `Esc`: quit

## Real-Time Pipeline

1. `camera.py`: read webcam frames
2. `pose_detection.py`: infer pose landmarks with MediaPipe Pose
3. `garment_overlay.py`: compute torso-aligned transform and alpha blend PNG
4. `ui.py`: render garment menu + status + FPS
5. `main.py`: run the high-frequency loop

## Sample Overlay Logic (How It Works)

- Compute shoulder midpoint and hip midpoint from landmarks.
- Estimate torso scale:
  - garment width ≈ shoulder width × scale
  - garment height ≈ torso height × scale
- Rotate garment by shoulder slope angle.
- Anchor rotated garment near the upper torso.
- Alpha blend RGBA garment onto BGR camera frame.

This gives a stable 2D try-on baseline suitable for 20+ FPS on a typical laptop webcam stream.

## Preparing for Future 3D Garments

The architecture is intentionally modular:
- Replace `GarmentOverlay.apply(...)` with a 3D renderer adapter later (OpenGL/Unity/ONNX cloth model).
- Keep `PoseDetector` as the shared body-tracking provider.
- Preserve `main.py` orchestration and `ui.py` garment selection workflow.

## Performance Tips (20+ FPS)

- Use 720p camera input first.
- Keep PNG garment dimensions moderate (e.g. 800x1200 max).
- Avoid loading images inside the main loop.
- Use hardware-accelerated camera drivers when available.
