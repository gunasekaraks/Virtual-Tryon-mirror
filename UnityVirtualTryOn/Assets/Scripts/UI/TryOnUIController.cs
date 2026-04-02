using UnityEngine;
using UnityEngine.UI;
using VirtualTryOn.Garments;

namespace VirtualTryOn.UI
{
    public class TryOnUIController : MonoBehaviour
    {
        [SerializeField] private GarmentLoader garmentLoader;
        [SerializeField] private Transform buttonContainer;
        [SerializeField] private Button buttonPrefab;

        private void Start()
        {
            BuildButtons();
        }

        private void BuildButtons()
        {
            if (garmentLoader == null || buttonContainer == null || buttonPrefab == null)
            {
                Debug.LogWarning("UI setup incomplete. Cannot build garment buttons.");
                return;
            }

            for (int i = 0; i < garmentLoader.Garments.Count; i++)
            {
                GarmentDefinition garment = garmentLoader.Garments[i];
                if (garment == null)
                {
                    continue;
                }

                Button button = Instantiate(buttonPrefab, buttonContainer);
                Text label = button.GetComponentInChildren<Text>();
                if (label != null)
                {
                    label.text = string.IsNullOrWhiteSpace(garment.displayName) ? garment.garmentId : garment.displayName;
                }

                string selectedId = garment.garmentId;
                button.onClick.AddListener(() => OnGarmentSelected(selectedId));
            }
        }

        public void OnGarmentSelected(string garmentId)
        {
            if (!garmentLoader.LoadGarment(garmentId))
            {
                Debug.LogWarning($"Unable to load garment: {garmentId}");
            }
        }
    }
}
