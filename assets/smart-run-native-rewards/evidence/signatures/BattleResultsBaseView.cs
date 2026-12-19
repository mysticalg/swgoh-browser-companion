//Type is in global namespace

public abstract class BattleResultsBaseView : NguiView
{
	[CompilerGenerated]
	private Action BattleVictoryContinue; //Field offset: 0xE0
	[CompilerGenerated]
	private Action<Object> OnRewardItemDetails; //Field offset: 0xE8
	[Header("Animations")]
	[SerializeField]
	protected Cutscene _rewardsTitleCutscene; //Field offset: 0xF0
	[SerializeField]
	protected SmartButton _continueButton; //Field offset: 0xF8
	[SerializeField]
	protected GameObject _buttonsContainer; //Field offset: 0x100
	[SerializeField]
	protected UILocalizedLabel _messageLabel; //Field offset: 0x108

	public event Action BattleVictoryContinue
	{
		[CompilerGenerated]
		 add { } //Length: 145
		[CompilerGenerated]
		 remove { } //Length: 145
	}

	public event Action<Object> OnRewardItemDetails
	{
		[CompilerGenerated]
		 add { } //Length: 159
		[CompilerGenerated]
		 remove { } //Length: 159
	}

	protected BattleResultsBaseView() { }

	[CompilerGenerated]
	public void add_BattleVictoryContinue(Action value) { }

	[CompilerGenerated]
	public void add_OnRewardItemDetails(Action<Object> value) { }

	protected override void Enabled() { }

	protected void FireOnRewardItemDetails(object itemData) { }

	public virtual void OnBackClick() { }

	protected override void OnButtonClick() { }

	protected virtual void OnEnable() { }

	[CompilerGenerated]
	public void remove_BattleVictoryContinue(Action value) { }

	[CompilerGenerated]
	public void remove_OnRewardItemDetails(Action<Object> value) { }

	public override void SetData(IEnumerable<ItemTileRenderData> items) { }

	public void SetMessage(string locKey) { }

	public override void SetRankChangeLabel(int playerNewRank, int playerOldRank) { }

	public override void UpdateSoldMod(string modId) { }

	protected virtual void WireWidgets() { }

}

