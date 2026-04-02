using UnityEngine;

namespace VirtualTryOn.Garments
{
    [CreateAssetMenu(menuName = "VirtualTryOn/GarmentDefinition", fileName = "GarmentDefinition")]
    public class GarmentDefinition : ScriptableObject
    {
        public string garmentId;
        public string displayName;
        public GameObject garmentPrefab;
        public Vector3 localPositionOffset;
        public Vector3 localRotationOffset;
        public Vector3 localScale = Vector3.one;
    }
}
