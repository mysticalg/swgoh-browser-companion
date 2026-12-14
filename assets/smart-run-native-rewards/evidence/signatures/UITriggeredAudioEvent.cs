//Type is in global namespace

public class UITriggeredAudioEvent : MonoBehaviour
{
	private enum UIEventType : int
	{
		ON_CLICK = 0,
		ON_DRAG_OVER = 1,
		ON_DRAG_OUT = 2,
		ON_ENABLED = 3,
		ON_DISABLED = 4,
		ON_DRAG = 5,
		ON_LONG_PRESS = 6,
	}

	[SerializeField]
	private UIEventType _triggerEvent; //Field offset: 0x20
	[SerializeField]
	private string _audioEventKey; //Field offset: 0x28
	private AudioSystem _audioSystem; //Field offset: 0x30
	private bool _isDraggingOver; //Field offset: 0x38

	public string AudioEventKey
	{
		 get { } //Length: 5
		 set { } //Length: 5
	}

	private bool CanPlay
	{
		private get { } //Length: 426
	}

	public UITriggeredAudioEvent() { }

	public string get_AudioEventKey() { }

	private bool get_CanPlay() { }

	private void OnClick() { }

	private void OnDisable() { }

	private void OnDrag(Vector2 delta) { }

	private void OnDragOut(GameObject draggedObject) { }

	private void OnDragOver(GameObject draggedObject) { }

	private void OnEnable() { }

	private void OnLongPress() { }

	private void PlayAudioEvent() { }

	public void set_AudioEventKey(string value) { }

	private void Start() { }

}

