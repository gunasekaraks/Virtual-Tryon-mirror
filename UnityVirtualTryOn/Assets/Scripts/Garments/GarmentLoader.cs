using System.Collections.Generic;
using UnityEngine;

namespace VirtualTryOn.Garments
{
    public class GarmentLoader : MonoBehaviour
    {
        [SerializeField] private Transform garmentAttachPoint;
        [SerializeField] private ClothSimulationController clothSimulationController;
        [SerializeField] private List<GarmentDefinition> garments = new List<GarmentDefinition>();

        public IReadOnlyList<GarmentDefinition> Garments => garments;
        public GarmentDefinition ActiveGarment { get; private set; }

        private GameObject _currentGarmentInstance;

        public bool LoadGarment(string garmentId)
        {
            GarmentDefinition definition = garments.Find(g => g != null && g.garmentId == garmentId);
            if (definition == null)
            {
                Debug.LogWarning($"Garment ID not found: {garmentId}");
                return false;
            }

            return LoadGarment(definition);
        }

        public bool LoadGarment(GarmentDefinition definition)
        {
            if (definition == null || definition.garmentPrefab == null)
            {
                Debug.LogWarning("Invalid garment definition or prefab.");
                return false;
            }

            if (garmentAttachPoint == null)
            {
                Debug.LogError("Garment attach point is missing.");
                return false;
            }

            if (_currentGarmentInstance != null)
            {
                Destroy(_currentGarmentInstance);
            }

            _currentGarmentInstance = Instantiate(definition.garmentPrefab, garmentAttachPoint);
            _currentGarmentInstance.transform.localPosition = definition.localPositionOffset;
            _currentGarmentInstance.transform.localEulerAngles = definition.localRotationOffset;
            _currentGarmentInstance.transform.localScale = definition.localScale;

            ActiveGarment = definition;
            clothSimulationController?.Configure(_currentGarmentInstance);

            return true;
        }
    }
}
