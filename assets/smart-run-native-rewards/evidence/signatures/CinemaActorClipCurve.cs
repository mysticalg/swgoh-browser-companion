namespace CinemaDirector;

[CutsceneItem("Curve Clip", "Actor Curve Clip", new Il2CppTypeDefinition[namespace='CinemaDirector', name='CutsceneItemGenre', parentType=System.Int32, assembly=Il2CppImageDefinition[Name=Assembly-CSharp.dll]][] {3})]
public class CinemaActorClipCurve : CinemaClipCurve, IRevertable
{
	[SerializeField]
	private RevertMode editorRevertMode; //Field offset: 0x38
	[SerializeField]
	private RevertMode runtimeRevertMode; //Field offset: 0x3C

	public GameObject Actor
	{
		 get { } //Length: 660
	}

	public override RevertMode EditorRevertMode
	{
		 get { } //Length: 4
		 set { } //Length: 4
	}

	public override RevertMode RuntimeRevertMode
	{
		 get { } //Length: 4
		 set { } //Length: 4
	}

	public CinemaActorClipCurve() { }

	public override RevertInfo[] CacheState() { }

	public GameObject get_Actor() { }

	public override RevertMode get_EditorRevertMode() { }

	public override RevertMode get_RuntimeRevertMode() { }

	public object GetCurrentValue(Component component, string propertyName, bool isProperty) { }

	public virtual void Initialize() { }

	protected virtual bool initializeClipCurves(MemberClipCurveData data, Component component) { }

	internal void Reset() { }

	public void SampleTime(float time) { }

	public override void set_EditorRevertMode(RevertMode value) { }

	public override void set_RuntimeRevertMode(RevertMode value) { }

}

