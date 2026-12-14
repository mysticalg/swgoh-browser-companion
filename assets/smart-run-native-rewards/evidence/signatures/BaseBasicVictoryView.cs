//Type is in global namespace

public class BaseBasicVictoryView : NguiView, IBattleVictoryView
{
	[CompilerGenerated]
	private sealed class <>c__DisplayClass4_0
	{
		public BaseBasicVictoryView <>4__this; //Field offset: 0x10
		public Action finishedCallback; //Field offset: 0x18
		public Action <>9__1; //Field offset: 0x20

		public <>c__DisplayClass4_0() { }

		internal void <Show>b__0() { }

		internal void <Show>b__1() { }

	}

	[SerializeField]
	private BattleCelebrationComponent _victoryCelebration; //Field offset: 0xE0
	[SerializeField]
	private float VICTORY_SHOWN_DELAY; //Field offset: 0xE8

	public BaseBasicVictoryView() { }

	public override void Hide(Action finishedCallback) { }

	public override void Initialize(BattleVictoryRenderData context) { }

	public override void Show(Action finishedCallback) { }

	protected virtual void WireWidgets() { }

}

