# Character death timing from original assets

Read-only inspection of the installed template and cached Zam Wesell/Wampa
prefabs establishes named timing inputs. It does not establish PlayMaker's
runtime update/event order or automatically complete a battle.

## Original template

`SWGoH_Data/resources.assets`, pathId21123, `CharacterFsm`:

- Source SHA256: `83f0811ad9222b45c80dcdbd022dbea468d106127a62a68efea34fe3ebb121b2`.
- Object SHA256: `8e2f280b0c196de7340a08c948bf2c6d71e79f936cc7e217bbb90febee3ec0b5`.
- `manualUpdate=false`, `RestartOnEnable=true`, `ResetVariablesOnEnable=false`,
  `keepDelayedEventsOnStateExit=false`.
- `DeathDissolveWait` float32 default is `0.15000000596046448`.
- `DeathDissolveTime` float32 default is `0.699999988079071`.
- `PlayDeathSequence` bool default is true.

| State | Active action and exact binding | Transition |
|---|---|---|
| Start Death | UnitFsmAction actionType0 | FINISHED → Check Play Death |
| Check Play Death | BoolTest named PlayDeathSequence; everyFrame=false | true → Play Death, false → Dead Idle |
| Play Death | Wait named DeathDissolveWait; realTime=false | FINISHED → Play Death Fade |
| Play Death Fade | MaterializeTweenAction Duration named DeathDissolveTime; Delay=0, HologramDuration=0; plus independent Wait named DeathDissolveTime, realTime=false | Both use MaterializeFinished → Dead Idle |
| Dead Idle | UnitFsmAction actionType1 | Death-finished callback |

Both fade actions are enabled and the state is not a sequence. The Wait is
therefore a source-backed alternate producer of MaterializeFinished; renderer
completion is not the sole producer in this template. Whether a same-frame
event interrupts subsequent action entry must follow the actual PlayMaker
scheduler rather than being inferred from this asset.

The v1 action serialization includes the Wait's named float/default in
Play Death `byteData[0:22]` and fade `byteData[59:81]`. Their finish events
are `[22:30]` and `[81:100]`; realTime bytes are30 and100 respectively.
Fade MaterializeTweenAction Duration is `byteData[4:26]` and names the same
DeathDissolveTime variable.

## Actual cached unit prefabs

Cache root: `%USERPROFILE%/AppData/LocalLow/Unity/Electronic Arts_SWGoH`.
Each revision below is its `__data` file; these are directly decoded using
their embedded Unity typetrees, not the repaired resources.assets decoder.

| Prefab/revision | File SHA256 |
|---|---|
| char_zamwesell_pre/6deead59220605000000000000000000 | `014cc80696e066d4bbc6ab8c82ce21fb5f9eea93992f56fe2ab334a9ebdc274e` |
| char_zamwesell_pre/ae9da18a2e0405000000000000000000 | `bfe613f25323c2b6f8577678b206b45133604188d009f6533d8ad3b2a0876942` |
| char_wampa_pre/7b956e9ef13d04000000000000000000 | `bb9a0b69f7ceb05c78f7c9ad28baa6ee643efec5fb5f2ef9128436de0994f955` |
| char_wampa_pre/9b9c6fa63f3c04000000000000000000 | `faa7d364a7309af70ce09a198eb3b58a7c6d280b571980c555fcc4f33dd58db2` |

All four revisions agree:

- Actor FSM `DeathDissolveWait=.15000000596046448`,
  `DeathDissolveTime=.699999988079071`, `PlayDeathSequence=true`.
- Actor `fsmTemplate` references embedded CharacterFsm path8810988801860962172.
- Zam actor FSM pathId=-6805261821968122803;
  Wampa actor FSM pathId=-4549486823360340838.
- Zam UnitComponent pathId7443443490409496955 and Wampa
  pathId4952334341341451202 both serialize `_suppressDeathSequence=false`.

The actor FSM is dataVersion2, while the embedded template is version1.
Actor parameters use typed arrays: Play Death fsmFloatParams[0] references
DeathDissolveWait, stringParams[0]=FINISHED, byteData[0]=realTime=false.
Fade fsmFloatParams[0] and[3] reference DeathDissolveTime, [1]/[2] are zero,
stringParams[0]/[1]=MaterializeFinished, byteData[4]=realTime=false.
Byte equality between actor/template parameter serialization is not required.

Structured private evidence is retained at
`work/analysis/death-prefab-timing-evidence.json`, including source paths,
hashes, actor/template variables, suppression values and relevant actions.
No claim is made about which cached revision a live asset catalogue selects;
both inspected revisions agree. Other characters may override named values
and need their own prefab/profile evidence before inheriting these inputs.

## Suppression binding

Native DependenciesLoaded `1C45552`–`1C45572` obtains
IUnitComponent.SuppressDeathSequence(slot5). At `1C45601` it negates that
value and `1C45604` writes PlayDeathSequence. The string reference at
`1C455EC` is encoded literal `A0007541`, verified from original metadata as
`PlayDeathSequence`. UnitFSMController.Initialize repeats this exact named
assignment at `10475A5`/`10475B9`/`10475BD`.

HeadlessUnitComponent.SuppressDeathSequence `C4F200` returns false. Thus
this binding supplies PlayDeathSequence=true for the headless component;
no automatic noUI suppression of death waits is supported by this evidence.
The separate CharacterFsm false branch is real, but requires an actual true
suppression input or verified later variable mutation.

## Guarded profile API and renderer boundary

`helper/journey_character_death_profile.py` exposes
`profile_for(actual_prefab_identifier, captured_source_sha256)`. It accepts
the original four exact prefab/hash pairs above. The registry and runtime binding
API have since been extended with BB-8 and TK Stormtrooper revisions; see
[journey-death-asset-bindings.md](journey-death-asset-bindings.md). The immutable result contains
exact float32 timing, play_sequence=true, real_time=false, suppression and
original object IDs. Four regression tests check known revisions, bit-exact
floats, mismatched identities and immutable/limited evidence. Unknown prefab
revisions require inspection rather than a default timing guess.

The profile does not establish zero Materialize tween jobs. Native
UnitFSMController.Initialize finds RootGameObject using literalA0007FAD at
10474CE, obtains its actual MonoBehaviour GameObject at10474DD..10474E5,
and stores that object into the FSM variable at10474FA. Fade's Target is
OwnerDefaultOption.UseOwner0; Materialize.OnEnter1392DCC..1392DD9 resolves
the PlayMaker FSM owner using3D6D6C0. Neither path reads
GameObjectHeadless.GameObject. A null headless proxy therefore does not
prove the loaded actor owner has no renderers or that no renderer job can
win the race against the Wait. Actual successful launch counts, or a
separately verified absent-renderer path, remain necessary for that gate.
