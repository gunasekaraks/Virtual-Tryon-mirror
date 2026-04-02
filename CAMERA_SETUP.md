# Camera Setup Guide

## Connecting an External Webcam

This Virtual Try-On system supports multiple cameras. Use an external webcam instead of your laptop's built-in camera.

## Quick Start (Easiest)

Run the interactive launcher to auto-detect and select your camera:

```powershell
python launch.py
```

You will be prompted to:
1. See all connected cameras
2. Choose which one to use
3. Select which version of the app to run

## Manual Camera Selection

If the launcher doesn't work, use command-line arguments:

### List all cameras
```powershell
python camera_manager.py
```

This will show something like:
```
Available Cameras:
--------------------------------------------------
  Index 0: Camera 0 (Backend: DSHOW)
  Index 1: Camera 1 (Backend: DSHOW)
--------------------------------------------------
```

### Run app with specific camera

**Standard Version:**
```powershell
python main.py 1
```

**Auto-Fit Version (Recommended):**
```powershell
python main_autofit.py 1
```

**Advanced Manual Tuning:**
```powershell
python main_advanced_fit.py 1
```

Replace `1` with your camera index from the list above.

## Troubleshooting

### No cameras detected
- Ensure your external webcam is plugged in
- Try restarting the app
- Check Device Manager to confirm camera is recognized

### Using the wrong camera
- Run `python camera_manager.py` to list all cameras
- Try index 0, 1, 2, etc. until you find the right one
- The external camera is usually index 1 (index 0 is built-in laptop camera)

### Camera shows but has poor quality
- Ensure good lighting in front of the camera
- Check that the camera lens is clean
- Move closer to the camera (within 6 feet)

## Camera Index Reference

- **Index 0**: Usually the laptop built-in camera
- **Index 1**: First external USB camera
- **Index 2**: Second external USB camera (if connected)
- And so on...

If you have only an external camera and want to disable the built-in, try index 1.
