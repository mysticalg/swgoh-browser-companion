//Type is in global namespace

public class BattleCelebrationComponent : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class <>c__DisplayClass4_0
	{
		public Action finishedCallback; //Field offset: 0x10

		public <>c__DisplayClass4_0() { }

		internal void <ShowCelebration>b__0() { }

	}

	[CompilerGenerated]
	private sealed class <>c__DisplayClass5_0
	{
		public BattleCelebrationComponent <>4__this; //Field offset: 0x10
		public Action finishedCallback; //Field offset: 0x18

		public <>c__DisplayClass5_0() { }

		internal void <HideCelebration>b__0() { }

	}

	[FormerlySerializedAs("_drawCelebrationShowTween")]
	[SerializeField]
	private NguiTweenGroup _celebrationShowTween; //Field offset: 0x20
	[FormerlySerializedAs("_drawCelebrationHideTween")]
	[SerializeField]
	private NguiTweenGroup _celebrationHideTween; //Field offset: 0x28
	[FormerlySerializedAs("_drawCelebrationVFX")]
	[SerializeField]
	private ParticleSystem _celebrationVFX; //Field offset: 0x30

	public BattleCelebrationComponent() { }

	public void HideCelebration(Action finishedCallback) { }

	public void Initialize() { }

	public void ShowCelebration(Action finishedCallback) { }

}

