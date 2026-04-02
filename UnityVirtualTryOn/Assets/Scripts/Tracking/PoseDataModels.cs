using System;
using System.Collections.Generic;
using UnityEngine;

namespace VirtualTryOn.Tracking
{
    [Serializable]
    public class PoseLandmark
    {
        public string name;
        public float x;
        public float y;
        public float z;
        public float visibility;
    }

    [Serializable]
    public class PoseFrame
    {
        public long timestampMs;
        public List<PoseLandmark> landmarks = new List<PoseLandmark>();
    }

    [Serializable]
    public class PoseFrameWrapper
    {
        public PoseFrame frame;
    }

    public class PoseFrameRuntime
    {
        public readonly Dictionary<string, PoseLandmark> LandmarkMap = new Dictionary<string, PoseLandmark>(StringComparer.OrdinalIgnoreCase);
        public long TimestampMs;

        public void UpdateFrom(PoseFrame frame)
        {
            LandmarkMap.Clear();
            if (frame == null)
            {
                return;
            }

            TimestampMs = frame.timestampMs;
            if (frame.landmarks == null)
            {
                return;
            }

            for (int i = 0; i < frame.landmarks.Count; i++)
            {
                PoseLandmark landmark = frame.landmarks[i];
                if (landmark != null && !string.IsNullOrWhiteSpace(landmark.name))
                {
                    LandmarkMap[landmark.name] = landmark;
                }
            }
        }

        public bool TryGet(string key, out PoseLandmark landmark)
        {
            return LandmarkMap.TryGetValue(key, out landmark);
        }
    }
}
