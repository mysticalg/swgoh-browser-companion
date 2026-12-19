//Type is in global namespace

public class BattlePveVictoryView : NguiView, IBattleVictoryView
{
	[SerializeField]
	private Cutscene _victoryMainCutscene; //Field offset: 0xE0
	[SerializeField]
	private Cutscene[] _victoryStarTierCutscene; //Field offset: 0xE8
	private Action _onVictoryCelebrationShown; //Field offset: 0xF0
	private Action _onVictoryCelebrationHidden; //Field offset: 0xF8
	private BattleVictoryRenderData _context; //Field offset: 0x100

	public BattlePveVictoryView() { }

	[CompilerGenerated]
	private void <ShowVictoryStarCelebrationSequence>b__9_0(object o, CutsceneEventArgs args) { }

	private override void IBattleVictoryView.Hide(Action finishedCallback) { }

	private override void IBattleVictoryView.Initialize(BattleVictoryRenderData context) { }

	private override void IBattleVictoryView.Show(Action finishedCallback) { }

	private void ShowVictoryStarCelebrationSequence() { }

	private void VictoryCelebrationHidden() { }

	private void VictoryCelebrationShown() { }

}

