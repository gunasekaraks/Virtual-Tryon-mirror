using UnityEngine;

namespace VirtualTryOn.Garments
{
    public class ClothSimulationController : MonoBehaviour
    {
        [Header("Cloth Settings")]
        [SerializeField] private float damping = 0.2f;
        [SerializeField] private float stretchingStiffness = 0.6f;
        [SerializeField] private float bendingStiffness = 0.5f;
        [SerializeField] private float friction = 0.4f;

        public void Configure(GameObject garmentInstance)
        {
            if (garmentInstance == null)
            {
                return;
            }

            Cloth cloth = garmentInstance.GetComponentInChildren<Cloth>();
            if (cloth == null)
            {
                Debug.LogWarning("Garment has no Cloth component. Cloth simulation skipped.");
                return;
            }

            cloth.damping = damping;
            cloth.stretchingStiffness = stretchingStiffness;
            cloth.bendingStiffness = bendingStiffness;
            cloth.friction = friction;
            cloth.useGravity = true;
            cloth.enabled = true;
        }
    }
}
