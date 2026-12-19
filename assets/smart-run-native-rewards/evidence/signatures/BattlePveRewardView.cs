//Type is in global namespace

public class BattlePveRewardView : BattleResultsBaseView
{
	[CompilerGenerated]
	private sealed class <>c__DisplayClass41_0
	{
		public BattlePveRewardView <>4__this; //Field offset: 0x10
		public GameObject obj; //Field offset: 0x18
		public int scrollTo; //Field offset: 0x20

		public <>c__DisplayClass41_0() { }

		internal void <AnimateItemTile>b__0() { }

	}

	[CompilerGenerated]
	private sealed class <>c__DisplayClass42_0
	{
		public Action finishedCallback; //Field offset: 0x10
		public BattlePveRewardView <>4__this; //Field offset: 0x18

		public <>c__DisplayClass42_0() { }

		internal void <ScrollAbsolute>b__0() { }

		internal Vector2 <ScrollAbsolute>b__1() { }

		internal void <ScrollAbsolute>b__2(Vector2 newClipOffset) { }

		internal void <ScrollAbsolute>b__3() { }

	}

	[CompilerGenerated]
	private sealed class <>c__DisplayClass43_0
	{
		public BattlePveRewardView <>4__this; //Field offset: 0x10
		public Action finishedCallback; //Field offset: 0x18

		public <>c__DisplayClass43_0() { }

		internal void <ScrollToElement>b__0() { }

	}

	[CompilerGenerated]
	private sealed class <>c__DisplayClass48_0
	{
		public BattlePveRewardView <>4__this; //Field offset: 0x10
		public int index; //Field offset: 0x18

		public <>c__DisplayClass48_0() { }

		internal void <InitializeItem>b__0(object dataObject) { }

	}

	private enum RewardItemAnimationState : int
	{
		NOT_STARTED = 0,
		PLAYING = 1,
		SUBSET_FINISHED = 2,
		FINISHED = 3,
	}

	private class ScrollingAnimation
	{
		public float time; //Field offset: 0x10
		public Nullable<Single> relativeScroll; //Field offset: 0x14
		public Nullable<Int32> elementIndex; //Field offset: 0x1C
		public Sequence scrollingSequence; //Field offset: 0x28

		public ScrollingAnimation(float time, float relativeScroll) { }

		public ScrollingAnimation(float time, int elementIndex) { }

	}

	[CompilerGenerated]
	private Action OnUseMultiGrindTicket; //Field offset: 0x110
	[SerializeField]
	protected UIGrid _rewardGrid; //Field offset: 0x118
	[SerializeField]
	protected UIScrollView _scrollView; //Field offset: 0x120
	[SerializeField]
	private GameObject _rewardListPrefab; //Field offset: 0x128
	[SerializeField]
	private Vector3 _rewardItemStartScale; //Field offset: 0x130
	[SerializeField]
	private Vector3 _rewardItemEndScale; //Field offset: 0x13C
	[SerializeField]
	private float _rewardItemStartAlpha; //Field offset: 0x148
	[SerializeField]
	private float _rewardItemEndAlpha; //Field offset: 0x14C
	[SerializeField]
	private GameObject _rewardItemVFXEffectPrefab; //Field offset: 0x150
	[SerializeField]
	private AnimationCurve _rewardItemScaleAnimCurve; //Field offset: 0x158
	[SerializeField]
	private float _rewardItemAnimationTime; //Field offset: 0x160
	[SerializeField]
	private float _rewardItemScrollTime; //Field offset: 0x164
	[SerializeField]
	private GameObject _scrim; //Field offset: 0x168
	[SerializeField]
	private UILocalizedLabel _titleLabel; //Field offset: 0x170
	[SerializeField]
	private UILocalizedLabel _descriptionLabel; //Field offset: 0x178
	[SerializeField]
	private SmartButton _grindTicketButton; //Field offset: 0x180
	[SerializeField]
	private UICollapseInactive _grindTicketButtonContainer; //Field offset: 0x188
	[SerializeField]
	private float _modSoldAlpha; //Field offset: 0x190
	[Header("Ranking Header")]
	[SerializeField]
	private GameObject _rankingContainer; //Field offset: 0x198
	[SerializeField]
	private UILabel _rankingLabel; //Field offset: 0x1A0
	private List<ItemTileRenderData> _rewardListData; //Field offset: 0x1A8
	private ScrollingAnimation _scrollingAnimation; //Field offset: 0x1B0
	private AsyncJobTracker _rewardItemAnimationsPendingReadyTracker; //Field offset: 0x1B8
	private int _numItemTilesNeedAnimating; //Field offset: 0x1C0
	private int _numItemTilesAnimated; //Field offset: 0x1C4
	private HashSet<GameObject> _itemTilesReadyToShow; //Field offset: 0x1C8
	private RewardItemAnimationState _animationState; //Field offset: 0x1D0
	private HashSet<Int32> _animatedIndices; //Field offset: 0x1D8
	private List<GameObject> _createdVfx; //Field offset: 0x1E0
	private Tween _enableButtonsTween; //Field offset: 0x1E8
	private List<Tween> _animateItemTileTweens; //Field offset: 0x1F0
	private bool _cutSceneStopped; //Field offset: 0x1F8

	public event Action OnUseMultiGrindTicket
	{
		[CompilerGenerated]
		 add { } //Length: 145
		[CompilerGenerated]
		 remove { } //Length: 145
	}

	public BattlePveRewardView() { }

	[CompilerGenerated]
	private void <AnimateRewardItems>b__40_0() { }

	[CompilerGenerated]
	public void add_OnUseMultiGrindTicket(Action value) { }

	private void AnimateItemTile(GameObject obj, float time, int scrollTo = -1) { }

	private void AnimateRewardItems() { }

	private void DestroyVfx() { }

	protected virtual void Enabled() { }

	public void EnableGrindTicketButton(bool enableEconomyEvent) { }

	private Nullable<Vector3> GetRewardCoordinates(GameObject rewardGO, out Nullable<Rect>& bounds) { }

	public virtual Nullable<Vector3> GetScreenCoordinatesForTag(string tag, out Nullable<Rect>& bounds) { }

	private void HandleOnUseMultiGrindTicket() { }

	private void InitializeItem(GameObject obj, int index) { }

	protected virtual void OnButtonClick() { }

	private void OnItemTileReadyToShow(object context, GameObject gameObj) { }

	protected virtual void OnRelease() { }

	private void OnRewardItemClick(int index) { }

	private void PrepareUIAfterAnimationStart() { }

	[CompilerGenerated]
	public void remove_OnUseMultiGrindTicket(Action value) { }

	public void ResetRewardsGrid() { }

	private void RewardsTitleCutsceneFinished(object sender, CutsceneEventArgs e) { }

	private Sequence ScrollAbsolute(float amount, float time, Action finishedCallback) { }

	public void ScrollToElement(int index, float time = 0, Action finishedCallback = null) { }

	public virtual void SetData(IEnumerable<ItemTileRenderData> items) { }

	public void SetDescriptionText(string text) { }

	public void SetScrimActive(bool active) { }

	public void SetTitleText(string text) { }

	public void ShowRankingText(string text) { }

	public virtual void UpdateSoldMod(string modId) { }

	protected virtual void WireWidgets() { }

}

