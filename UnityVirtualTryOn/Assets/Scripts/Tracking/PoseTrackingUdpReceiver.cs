using System;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Threading;
using UnityEngine;

namespace VirtualTryOn.Tracking
{
    public class PoseTrackingUdpReceiver : MonoBehaviour
    {
        [Header("UDP Settings")]
        [SerializeField] private int listenPort = 5055;
        [SerializeField] private bool autoStart = true;

        [Header("Diagnostics")]
        [SerializeField] private bool logPackets = false;

        public PoseFrameRuntime CurrentFrame { get; } = new PoseFrameRuntime();
        public bool HasRecentFrame => Time.realtimeSinceStartup - _lastFrameTime < 0.2f;

        private UdpClient _udpClient;
        private Thread _receiveThread;
        private volatile bool _running;
        private readonly object _frameLock = new object();
        private string _latestJson;
        private float _lastFrameTime;

        private void Start()
        {
            if (autoStart)
            {
                StartReceiver();
            }
        }

        public void StartReceiver()
        {
            if (_running)
            {
                return;
            }

            _udpClient = new UdpClient(listenPort);
            _running = true;
            _receiveThread = new Thread(ReceiveLoop) { IsBackground = true };
            _receiveThread.Start();
        }

        public void StopReceiver()
        {
            _running = false;

            try
            {
                _udpClient?.Close();
            }
            catch (Exception)
            {
            }

            _udpClient = null;

            if (_receiveThread != null && _receiveThread.IsAlive)
            {
                _receiveThread.Join(250);
            }

            _receiveThread = null;
        }

        private void ReceiveLoop()
        {
            IPEndPoint remoteEndPoint = new IPEndPoint(IPAddress.Any, listenPort);

            while (_running)
            {
                try
                {
                    byte[] data = _udpClient.Receive(ref remoteEndPoint);
                    string json = Encoding.UTF8.GetString(data);

                    lock (_frameLock)
                    {
                        _latestJson = json;
                    }

                    if (logPackets)
                    {
                        Debug.Log($"Pose packet bytes: {data.Length}");
                    }
                }
                catch (SocketException)
                {
                    if (_running)
                    {
                        Debug.LogWarning("Pose UDP socket interrupted. Retrying...");
                    }
                }
                catch (ObjectDisposedException)
                {
                    break;
                }
                catch (Exception ex)
                {
                    Debug.LogWarning($"Pose UDP receive error: {ex.Message}");
                }
            }
        }

        private void Update()
        {
            string json = null;

            lock (_frameLock)
            {
                if (!string.IsNullOrEmpty(_latestJson))
                {
                    json = _latestJson;
                    _latestJson = null;
                }
            }

            if (string.IsNullOrEmpty(json))
            {
                return;
            }

            try
            {
                PoseFrameWrapper wrapper = JsonUtility.FromJson<PoseFrameWrapper>(json);
                if (wrapper == null || wrapper.frame == null)
                {
                    return;
                }

                CurrentFrame.UpdateFrom(wrapper.frame);
                _lastFrameTime = Time.realtimeSinceStartup;
            }
            catch (Exception ex)
            {
                Debug.LogWarning($"Pose JSON parse failed: {ex.Message}");
            }
        }

        private void OnDestroy()
        {
            StopReceiver();
        }
    }
}
