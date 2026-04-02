using System.Collections.Generic;
using UnityEngine;
using VirtualTryOn.Tracking;

namespace VirtualTryOn.Avatar
{
    public class AvatarRigController : MonoBehaviour
    {
        [Header("Pose Source")]
        [SerializeField] private PoseTrackingUdpReceiver poseReceiver;

        [Header("Rig Targets")]
        [SerializeField] private Transform leftShoulderTarget;
        [SerializeField] private Transform rightShoulderTarget;
        [SerializeField] private Transform leftHipTarget;
        [SerializeField] private Transform rightHipTarget;
        [SerializeField] private Transform torsoCenterTarget;

        [Header("World Mapping")]
        [SerializeField] private Vector3 frameCenterOffset = new Vector3(0f, 1.2f, 2.5f);
        [SerializeField] private float scaleX = 1.4f;
        [SerializeField] private float scaleY = 1.8f;
        [SerializeField] private float scaleZ = 1.0f;
        [SerializeField] private float smoothTime = 0.05f;

        private readonly Dictionary<Transform, Vector3> _velocityMap = new Dictionary<Transform, Vector3>();

        private void LateUpdate()
        {
            if (poseReceiver == null || !poseReceiver.HasRecentFrame)
            {
                return;
            }

            PoseFrameRuntime frame = poseReceiver.CurrentFrame;
            UpdateLandmarkTarget(frame, "left_shoulder", leftShoulderTarget);
            UpdateLandmarkTarget(frame, "right_shoulder", rightShoulderTarget);
            UpdateLandmarkTarget(frame, "left_hip", leftHipTarget);
            UpdateLandmarkTarget(frame, "right_hip", rightHipTarget);

            if (torsoCenterTarget != null &&
                leftShoulderTarget != null &&
                rightShoulderTarget != null &&
                leftHipTarget != null &&
                rightHipTarget != null)
            {
                Vector3 shoulderMid = 0.5f * (leftShoulderTarget.position + rightShoulderTarget.position);
                Vector3 hipMid = 0.5f * (leftHipTarget.position + rightHipTarget.position);
                torsoCenterTarget.position = 0.5f * (shoulderMid + hipMid);
                torsoCenterTarget.rotation = Quaternion.LookRotation(Vector3.forward, (shoulderMid - hipMid).normalized);
            }
        }

        private void UpdateLandmarkTarget(PoseFrameRuntime frame, string key, Transform target)
        {
            if (target == null)
            {
                return;
            }

            if (!frame.TryGet(key, out PoseLandmark lm) || lm.visibility < 0.45f)
            {
                return;
            }

            Vector3 world = ToWorld(lm);
            if (!_velocityMap.ContainsKey(target))
            {
                _velocityMap[target] = Vector3.zero;
            }

            target.position = Vector3.SmoothDamp(target.position, world, ref _velocityMap[target], smoothTime);
        }

        private Vector3 ToWorld(PoseLandmark lm)
        {
            float x = (lm.x - 0.5f) * scaleX;
            float y = (1f - lm.y - 0.5f) * scaleY;
            float z = lm.z * scaleZ;
            return frameCenterOffset + new Vector3(x, y, z);
        }
    }
}
