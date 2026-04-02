# Unity Virtual Try-On System

Industry-style modular architecture for real-time virtual try-on using Unity, MediaPipe/OpenPose pose data, 3D avatar anchoring, garment loading, and cloth physics.

## 1) Project Structure

```text
UnityVirtualTryOn/
  Assets/
    Scripts/
      Core/
        AppBootstrap.cs
      Input/
        WebcamFeedController.cs
      Tracking/
        PoseDataModels.cs
        PoseTrackingUdpReceiver.cs
      Avatar/
        AvatarRigController.cs
      Garments/
        GarmentDefinition.cs
        GarmentLoader.cs
        ClothSimulationController.cs
      UI/
        TryOnUIController.cs
    StreamingAssets/
  Tools/
    mediapipe_udp_bridge.py
  README.md
```

## 2) Unity Scene Setup

1. Create a Canvas for touchscreen UI.
2. Add RawImage for webcam preview.
3. Add a 3D avatar rig in scene.
4. Add empty GameObjects for:
   - leftShoulderTarget
   - rightShoulderTarget
   - leftHipTarget
   - rightHipTarget
   - torsoCenterTarget
   - garmentAttachPoint
5. Create a root object named `AppRoot` and attach:
   - `AppBootstrap`
   - `WebcamFeedController`
   - `PoseTrackingUdpReceiver`
   - `AvatarRigController`
   - `GarmentLoader`
   - `ClothSimulationController`
   - `TryOnUIController`

Wire all references in the Inspector.

## 3) Script Responsibilities

- `WebcamFeedController`: webcam capture and screen rendering.
- `PoseTrackingUdpReceiver`: receives body landmarks from MediaPipe/OpenPose over UDP.
- `AvatarRigController`: converts normalized landmarks to world-space tracking targets.
- `GarmentLoader`: loads and swaps garments from definitions.
- `ClothSimulationController`: configures Unity Cloth parameters on garment instances.
- `TryOnUIController`: builds UI buttons and handles garment selection.
- `AppBootstrap`: starts camera, starts tracking, and loads default garment.

## 4) Importing MediaPipe Pose Data Into Unity

### Data Contract
Unity expects JSON packets in this format:

```json
{
  "frame": {
    "timestampMs": 1712040000000,
    "landmarks": [
      {"name":"left_shoulder","x":0.45,"y":0.32,"z":-0.12,"visibility":0.98},
      {"name":"right_shoulder","x":0.57,"y":0.33,"z":-0.10,"visibility":0.97}
    ]
  }
}
```

### Bridge Options
- MediaPipe: run `Tools/mediapipe_udp_bridge.py` to stream pose data to Unity UDP port 5055.
- OpenPose: create the same JSON shape and send to UDP port 5055.

### Run Flow
1. Open Unity scene and click Play.
2. Start Python bridge script.
3. Move in front of webcam and verify target transforms update.
4. Select garments from touchscreen UI.

## 5) Garment Setup and Cloth

1. Import garment FBX/GLB model.
2. Ensure skinning weights align with avatar torso/arms.
3. Add Cloth component to garment mesh renderer.
4. Add capsule colliders around avatar chest/waist to avoid penetration.
5. Create `GarmentDefinition` assets and assign prefabs.
6. Register definitions in `GarmentLoader` list.

## 6) Real-Time Performance Optimization Tips

- Keep pose transport lightweight:
  - Send only required landmarks.
  - Use UDP packets under MTU limit.
- Reduce per-frame allocations:
  - Reuse objects in tracking and rig scripts.
  - Avoid string-heavy logging in Update.
- Optimize cloth:
  - Lower solver frequency for low-end devices.
  - Use fewer cloth vertices and strategic constraints.
- Avatar and rendering:
  - Use LOD groups for garments.
  - Use GPU instancing where possible.
  - Bake static lighting for non-character objects.
- Frame pacing:
  - Set target frame rate to 30 or 60.
  - Use fixed timestep tuned for physics stability.

## 7) Notes For Production-Grade Expansion

- Replace UDP JSON with binary protocol (FlatBuffers/Protobuf) for lower latency.
- Add network timestamp sync for multi-device calibration.
- Add body segmentation mask for better occlusion.
- Add garment size recommendation pipeline from anthropometric measurements.
- Add fallback to kinematic cloth when physics budget is exceeded.
