using UnityEngine;
using UnityEngine.UI;

namespace VirtualTryOn.Input
{
    public class WebcamFeedController : MonoBehaviour
    {
        [SerializeField] private RawImage outputImage;
        [SerializeField] private AspectRatioFitter aspectRatioFitter;
        [SerializeField] private int requestedWidth = 1280;
        [SerializeField] private int requestedHeight = 720;
        [SerializeField] private int requestedFps = 30;

        public WebCamTexture WebcamTexture { get; private set; }
        public bool IsRunning => WebcamTexture != null && WebcamTexture.isPlaying;

        private void Start()
        {
            StartCamera();
        }

        public void StartCamera()
        {
            if (WebcamTexture != null)
            {
                return;
            }

            if (WebCamTexture.devices.Length == 0)
            {
                Debug.LogError("No webcam devices found.");
                return;
            }

            string cameraName = WebCamTexture.devices[0].name;
            WebcamTexture = new WebCamTexture(cameraName, requestedWidth, requestedHeight, requestedFps);
            WebcamTexture.Play();

            if (outputImage != null)
            {
                outputImage.texture = WebcamTexture;
            }
        }

        private void Update()
        {
            if (WebcamTexture == null || !WebcamTexture.isPlaying || outputImage == null)
            {
                return;
            }

            float ratio = (float)WebcamTexture.width / Mathf.Max(1, WebcamTexture.height);
            if (aspectRatioFitter != null)
            {
                aspectRatioFitter.aspectRatio = ratio;
            }

            int orientation = -WebcamTexture.videoRotationAngle;
            outputImage.rectTransform.localEulerAngles = new Vector3(0f, 0f, orientation);

            bool mirror = WebcamTexture.videoVerticallyMirrored;
            outputImage.rectTransform.localScale = new Vector3(1f, mirror ? -1f : 1f, 1f);
        }

        public void StopCamera()
        {
            if (WebcamTexture == null)
            {
                return;
            }

            if (WebcamTexture.isPlaying)
            {
                WebcamTexture.Stop();
            }

            WebcamTexture = null;
        }

        private void OnDestroy()
        {
            StopCamera();
        }
    }
}
