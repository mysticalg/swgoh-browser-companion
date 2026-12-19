# Character death Wait fallback scheduler

`helper/journey_death_scheduler.py` advances the recovered CharacterFsm death
path from scaled frame updates. It requires resolved native per-unit durations,
the native PlayDeathSequence value, and an explicit zero-successful-tween-jobs
fact. It does not accept invented FINISHED/MaterializeFinished events.

This is the zero-tween fallback path, not a general PlayMaker runtime. It does
not prove that any particular original headless battle creates no tween jobs.
An intentional renderer-free engine can supply an absent/native-unloaded owner
and absent prior visual states through `renderer_free_wait_profile`; the original
Materialize branch then establishes zero jobs directly. Renderer discovery and
completion races remain guarded for loaded visual owners.

## Source-backed frame sequence

Original native build0.41.1 SHA256:
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.

- CharacterFsm global PlayDeath enters Start Death, calls death-started, then
  Check Play Death. Its PlayDeathSequence bool selects direct Dead Idle or the
  normal Play Death / Play Death Fade sequence.
- Play Death's enabled Wait references DeathDissolveWait, scaled time, and sends
  FINISHED. Fade's enabled MaterializeTweenAction and separate Wait both reference
  DeathDissolveTime and MaterializeFinished. A zero-renderer materialize path does
  not invent a completion, but the independent Wait fallback remains active.
- Wait.OnEnter E33790 reads the resolved float. A nonpositive duration sends its
  event before Finish. Positive duration resets the timer to zero.
- Wait.OnUpdate E33850 accumulates float32 scaled delta. Reaching the currently
  resolved duration calls Finish before sending the configured event.
- FsmStateAction.Finish3D88050 marks the action finished and appends it to the
  finished-action list. It does not immediately execute the next state.
- DoTransition3D76F20 writes one pending state at machine140. It drains immediately
  only when this FSM is not the current execution-stack owner (`3D77038`–`3D77052`).
- FsmState.OnUpdate3D84E20 updates the old active-action list, then checks all
  actions finished. CheckAllActionsFinished3D87450 refuses another FINISHED event
  when pendingState140 is already nonnull.
- Fsm.UpdateState3D778C0 calls old-state OnUpdate once, then drains pending changes
  with UpdateStateChanges3D76E00. Newly entered states get OnEnter and immediate
  transitions, but no additional OnUpdate in this call. New fade waits therefore
  start at zero; they do not receive the previous wait's overshoot or frame delta.

`CharacterWaitScheduler.start` performs the start callback/branch and initial
transition drain. `frame` updates one old-state timer and drains transitions only
afterward. Immediate zero-duration transitions can chain during that drain.
The caller supplies the native functional start/finish adapters and clock inputs;
the scheduler owns the timing transitions, rather than supplied finish events.

`request` applies the original unit-FSM IsPlayingDeath predicate before `start`.
It ignores repeated PlayDeath while already in a native dying/dead-idle state.
This preserves damage-inline followed by remove-last completion requests without
replaying death conditions; see [attacker ownership](journey-attack-registrations.md).

Actual cached Zam/Wampa prefab timing evidence is documented separately in
[the asset timing audit](journey-death-asset-timing.md). Generic template defaults
must not replace uninspected actor variables or unknown prefab revisions.

## Inline damage initiation

The authentic start checkpoint occurs inside ApplyAttackDamage, not at a later
end-of-ability sweep:

1. `1C499F1`–`1C499FF` stores killedBy/effectKilledBy/DEAD when previousHP>0 and
   currentHP<=0.
2. For currentHP<=0, source KILL17 executes at `1C49AB0`/`1C49AC2`, followed by
   OnUnitKilled at `1C49ADD`.
3. `1C49AF0` checks the victim's `_attackingUnits` list270. At count<=1,
   `1C49B3E` invokes IUnitFSMController.PlayDeath(slot7). At count>1, the native
   path instead plays the optional hit and emits OnUnitDeathAssistWindowStarted
   (`1C49B8E`), and must not be treated as an immediate PlayDeath.
4. RECEIVE_CRIT9 (`1C49BAC`), victim RECENT_DAMAGE_VALUE (`1C49BEB`) and
   RECEIVED_DAMAGE13 (`1C49C46`/`1C49C74`) follow that initiation.
5. Damage.ApplyToTargets returns from ApplyAttackDamage at `13DA76C`, records
   battle damage at `13DA7FA`, records DamageApplied stats at `13DA838`, then
   calculates/applies health steal at `13DA87C` onward.

HeadlessUnitComponent.SuppressDeathSequence returns false. Native
DependenciesLoaded `1C45552`–`1C45604` and Initialize `1047530` bind
PlayDeathSequence to its inverse. No no-UI/headless bypass of these waits has
been established. Headless.PlayDeath1048AF0 only forwards the original event;
its standalone OnDeathFinished is not evidence of automatic immediate completion.

## Intentional renderer-free Materialize configuration

An absent actual FSM visual owner is a genuine native path, not an invented
completion. Materialize.OnEnter1392C40 restores previous VFX at1392DA7, resets
rendererCountA0=0, and resolves its target. At1392E6E..1392E91 a null owner or
owner.cachedPtr10=null branches directly to1393848 and FsmStateAction.Finish.
No renderer is discovered, no tween is launched and no MaterializeFinished event
is sent. The enabled separate fade Wait remains active and supplies that event.

Fresh prior VFX/line-state fields must be absent/empty. The helper refuses prior
visual entries requiring restoration. This is a deliberate empty visual-owner
configuration for the new stripped engine, not a claim that the original actor
or GameObjectHeadless proxy uses that owner in a running battle.

`tools/verify_journey_materialize_empty_native.py` executes complete original
Materialize.OnEnter and ReEnableVFX with controlled null/native-unloaded owners
and absent prior visual state: 10,000 randomized initial renderer counts, zero
mismatches. Original code always resets count0, finishes the action once and
emits no finish-event callback or renderer job. No game process is accessed.

## Post-turn presentation continuation

State40 ResolvePendingEffectCutscenes19B2C80 queries the cinematic controller's
IsEffectCutscenesPending(slot8). False calls its continuation immediately; true
stores the callback and waits for PendingEffectCutscenesFinished. An explicitly
identified BattleCinematicNoOpController returns false. NoOpBattleView alone
does not establish that controller identity. State40's NextState closure1ADAFE0
requests State41.

State41 ResetCameraPan19B9730 calls actual BattleLayout.ResetCameraPan1235B90.
It calls back immediately when cameraPanPivot80 is null, its native Unity
cachedPtr10 is null, or cameraPanned9C is false. Otherwise it starts the real pan
and waits; there is no NoOp layout implementation in the addressed assembly.

State41 uses `_battleStatus90` (core status0..3), not encounterStatus84 or turn
count98. Nonzero core status invokes callback1ADB610 and requests State14.
Zero invokes1ADB580, sets skipFrameOnNextBattleLoopUpdate108 if native
IBattleController.HeadlessMode(slot27), then requests State29. These callbacks
do not emit RoundStarted or modify action/counter flags themselves. State29
invokes RoundStarted(E0) and requests30; State30 runs ProcessUnitSpeed19B0A10.

## Validation and exact limits

Seven unit tests cover callback-visible state, float32 scaled time and pausing,
overshoot, immediate-duration chaining, suppression, repeated native requests,
renderer-free admission and unsupported tween guards.

`tools/verify_journey_death_scheduler_native.py` checks the original source hash,
then runs original Wait.OnEnter/OnUpdate and Fsm.UpdateState/UpdateStateChanges in
local isolated objects: 2,000 randomized sequences / 9,564 frames, zero
mismatches. Controlled state-update/transition hooks and clocks isolate frame
ordering. The original full visual action graph, renderer jobs and actual Unity
frame delivery are not executed by this comparison. No account calls, original
game-process access, battle submissions or live quest progress occurred.
