#!/usr/bin/env python
"""Interactive camera selector and app launcher."""

import subprocess
import sys

from camera_manager import list_available_cameras


def main() -> None:
    print("=" * 60)
    print("Virtual Try-On Smart Mirror - Camera Selector")
    print("=" * 60)

    cameras = list_available_cameras()

    if not cameras:
        print("\nERROR: No cameras found on this system.")
        sys.exit(1)

    print(f"\nFound {len(cameras)} camera(s):")
    print("-" * 60)

    for idx in sorted(cameras.keys()):
        print(f"  {idx}: {cameras[idx]['name']} (Backend: {cameras[idx]['backend']})")

    print("-" * 60)

    if len(cameras) == 1:
        selected = list(cameras.keys())[0]
        print(f"\nOnly one camera found. Using camera {selected}.")
    else:
        while True:
            user_input = input(f"\nSelect camera index (0-{max(cameras.keys())}): ").strip()
            try:
                selected = int(user_input)
                if selected in cameras:
                    break
                else:
                    print(f"Invalid camera index. Available: {sorted(cameras.keys())}")
            except ValueError:
                print("Please enter a valid number.")

    print("\nSelect which version to run:")
    print("  1. Auto-Fit (Recommended - dress fits automatically)")
    print("  2. Standard (Basic version)")
    print("  3. Advanced (Manual tuning available)")

    while True:
        choice = input("\nEnter choice (1-3): ").strip()
        if choice in ("1", "2", "3"):
            break
        print("Please enter 1, 2, or 3.")

    if choice == "1":
        script = "main_autofit.py"
        mode = "Auto-Fit"
    elif choice == "2":
        script = "main.py"
        mode = "Standard"
    else:
        script = "main_advanced_fit.py"
        mode = "Advanced"

    print(f"\nStarting {mode} mode with camera {selected}...")
    print("=" * 60)

    subprocess.run([sys.executable, script, str(selected)])


if __name__ == "__main__":
    main()
