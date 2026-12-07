# Ordinary character death callback adapter

The adapter in `helper/journey_death_callbacks.py` implements the functional
callback sequence at supplied native death-start/dead-idle boundaries. It does
not schedule `PlayDeath`, manufacture an animation-completion event, revive a
unit, remove its death latch, complete a stage, or submit a battle result.

## Connected runtime

`CombatRuntime.configure_native_headless_death_callbacks` now admits this
profile with actual native main-list membership and explicit per-unit flags.
Character death events and the timed wait driver execute statistics, grouped
reactions, own DEATH, the finished-turn subscriber and the idle evaluator
inside one transaction. Failed callbacks roll back state, trace and random
state together. The nested evaluator no longer replaces object identities
while the surrounding death state is being mutated.

Completed ordinary deaths can remain in the controller lists while speed,
turn-start, cooldowns and round-end notifications continue. Merely replaying
the condition-only checkpoints does not unlock this continuation. Native
StartUnitTurn records the previous turn's maximum enemy deaths before resetting
the current-turn count; total per-unit deaths remain intact.

`advance_native_turn_tail` executes requested States38/39, then synchronous
States40/41 only with an explicit `BattleCinematicNoOpController` and current
`BattleLayout` camera observations. A panned live camera remains asynchronous.
State41 reads core status: an ended core requests14; an ongoing headless core
sets the native skip-next-update flag and requests29. It does not directly
start another unit turn. Last-enemy death can request immediate42 during idle
evaluation before the earlier pending37 runs; the runtime respects that order.

These integrations remain offline and explicitly driven. Whole-battle automatic
scheduling, other death profiles, stage loading/result records and genuine
server quest-counter advancement remain separate requirements.

## Admission

Build0.41.1, original `GameAssembly.dll` SHA256:
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.

`CallbackMode` requires all of these explicit native inputs:

- `factory_flags` contains HEADLESS1 and excludes ENABLE_GAME_EVENTS16.
- Unit modules are `BattleUnitControllerPvePlayerModule` and
  `BattleUnitControllerPveOpponentModule`.
- Protocol combat type is CHARACTER1 (native `CombatTypeEnum.CHARACTER=0`).
- View is `NoOpBattleView`, component is `HeadlessUnitComponent`, and GO proxy
  is `GameObjectHeadless`.
- No additional death-start/death-finished subscribers.
- Native summoned/transformed flags are both false.

These names are a caller-supplied admission contract, not discovery of the
running original context. HEADLESS alone is insufficient to prove view type.
The factory selects a no-op game-event dispatcher for headless/simulation
without ENABLE_GAME_EVENTS at `184950B`–`184952F`. Actual NoOpBattleView
construction is in simulation-module character/ship view loaders
`1996330`/`19963E0`, calling its constructor at `19963B8`/`1996468`.
The implementation therefore explicitly validates the supplied view profile.

## Complete sequence at the admitted boundaries

| Phase | Original native evidence | Functional behavior |
|---|---|---|
| Start event | `UnitDeathStarted1C504F0`, `1C505C9`–`1C50623` | Owner0 sends GameEvent147; owner1 sends148. Native no-op dispatch is admitted; real dispatcher listeners are not classified as harmless. |
| Start view cleanup | `1C50628`–`1C50704` | Optional ship commander portraits; then ClearUnitMessageReticle(slot54) and ClearUnitKeyboardBadge(slot44). Admitted view implements these as no-ops. |
| Start subscribers | AssignSquad `1D7F02B`/`1D7F046` | `Units.OnUnitDied1D803D0` subscribes to started, not finished. Its optional onboarding branch sends telemetry only (`1941350`); then its UnitDied event invokes subscribers. |
| Death statistics | InitializeBattleControllers `19AE0C0`, Stat.Initialize `1C2F3DF`/`1C2F409` | Statistics subscribe before priority. Opponent-owner1 increments current enemy deaths and that unit's DeathCount with signed32 wrap. Player-owner0 is ignored. |
| Grouped reactions | InitializeBattleControllers `19AE0E6`, Priority.Initialize `172E7E8`/`172E812` | Invoke grouped death conditions after statistics. Actual membership-based grouping remains the combat engine's callback; this adapter does not substitute side-label grouping. |
| Finish entry | Headless.OnDeathFinished `1048BD0` | Native headless state becomes2 before callbacks. This method's invocation is not inferred by the adapter. |
| Unit module OnDie | UnitDeathFinished `1C50360`–`1C5036C` | PvE player `1D7AC90` calls UpdateSelectedOpponentParalysisState(slot58). PvE opponent `1D7A880` conditionally HideOpponentPanel(slot42). Both are no-ops for admitted view. |
| GO deactivation | `1C50371`–`1C503E1` | HeadlessUnitComponent.SuppressDeathSequence `C4F200` returns false. Thus native GO.SetActive(false) occurs before own DEATH, including when already inactive. |
| Own DEATH | `1C5042F`–`1C50467` | Dispatch own DEATH with killer/effect or undirected variant. Preserve reentry and possible reaction mutations. |
| Finish subscriber | `1C50467`–`1C5047B` | Invoke BattleFsm.UnitDeathFinished19BAB80 after own DEATH; it may request State37 for a dead current opening actor. |
| Idle evaluation | `1048C24`–`1048C34`, normal FSM `1047F21`–`1047F31` | UnitSetToIdleState1C502E0 immediately calls EvaluateTurnConditions19B8340. This occurs after the finished subscriber and before summon cleanup. |
| Summon cleanup | `1048C40`–`1048C55`, normal FSM `1047F3D`–`1047F4D` | UnloadSummonIfApplicable1C50490 is a no-op for admitted non-summoned units. Reactions that change that precondition remain unsupported. |

GameObjectHeadless.SetActive1BA5EA0 writes its active byte before notifying
OnSetActive. The headless FSM OnUnitSetActive1048D30 has no state mutation for
false (`1048E02`–`1048E0E`). Therefore the adapter's unconditional active=false
write is source-backed for this exact object profile.

`DeathStatistics.turn_started()` implements the inline max/reset at
`1C315B1`–`1C315C2`. StartUnitTurn calls that tracking function at `19B1669`,
before actor readiness/action-count setup `19B16A9` and SOT25 `19B1788`.
It updates MostEnemyDeathsPerTurn and resets only the current-turn count;
per-unit total DeathCounts remain. `finalize()` implements the same operation
from RecordEnemyDeathsFromPreviousTurn/FinalizeStats1C31B80. Do not reset this
counter from EndRound or from each individual death.

Ordinary completed dead characters remain in native main lists at EndRound
unless the independent RemoveOnTurnEnd flag applies. Completion of these
callbacks is not permission to clear killedBy, effectKilledBy, or DEAD.

## Validation and remaining boundaries

`python -m unittest discover -s tests -p test_journey_death_callbacks.py`:
7 tests cover observer order, deactivation visibility, partial failure,
duplicate/invalid phase refusal, exact mode restrictions, signed32 statistics
and next-turn/finalization reset.

`python tools/verify_journey_death_callbacks_native.py`: 10,000 randomized
cases, zero mismatches. The source hash is checked before original code runs
in a separate local Python process. Original full UnitDeathStarted,
UnitDeathFinished, Headless.OnDeathFinished, UnitSetToIdleState,
UnloadSummonIfApplicable, StatController.UnitDied and record-deaths functions
are copied into local executable memory. Interfaces, generic metadata,
dictionary lookup/allocation and external observers are controlled. Both
owners, both active states, killer/no-killer, existing/missing statistics rows,
signed32 counts and callback-visible writes are exercised. Initialization
binding instructions independently verify statistics-before-priority order.

This does not execute the game's real effect reactions or FSM evaluator;
those are supplied observers. It does not prove native factory construction
selected the supplied profile, automatic PlayDeath completion, whole-turn or
stage progression, all Journey encounters, or live quest-counter advancement.

No synchronous headless PlayDeath shortcut was found: native1048AF0 forwards
the original PlayMaker death event but neither invokes start/finish nor
schedules the `_deathToken` in that function. The presence of a standalone
OnDeathFinished method does not establish that it is invoked automatically.
Keep actual character-FSM events/waits or another verified scheduler as the
driver. Ship/reinforcement, summoned/transformed, extra subscribers, real view
and real GameEventDispatch paths remain outside this adapter.
