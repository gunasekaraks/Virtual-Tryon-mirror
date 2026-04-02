using UnityEngine;
using VirtualTryOn.Garments;
using VirtualTryOn.Input;
using VirtualTryOn.Tracking;

namespace VirtualTryOn.Core
{
    public class AppBootstrap : MonoBehaviour
    {
        [SerializeField] private WebcamFeedController webcamFeedController;
        [SerializeField] private PoseTrackingUdpReceiver poseTrackingReceiver;
        [SerializeField] private GarmentLoader garmentLoader;
        [SerializeField] private string defaultGarmentId;

        private void Start()
        {
            webcamFeedController?.StartCamera();
            poseTrackingReceiver?.StartReceiver();

            if (garmentLoader != null && !string.IsNullOrWhiteSpace(defaultGarmentId))
            {
                garmentLoader.LoadGarment(defaultGarmentId);
            }
        }
    }
}
