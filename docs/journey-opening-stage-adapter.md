# Native opening states31–34

`helper/journey_opening_stage.py` is an ordinary Python, static-source adapter
for the selected-actor prelude, `StartUnitTurn`, `TriggerTurnStarted`, and the
`StartPlayerUnitMove` boundary. It never executes native code, chooses an
unimplemented AI action, declares a win, or contacts an account/server.

Source: original build0.41.1 `GameAssembly.dll`, SHA256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.
The addressed metadata establishes actual interface slot order and fields;
alphabetically ordered C# signatures do not establish interface slot order.
`tools/verify_journey_opening_stage_source.py` checks the file hash, original
FSM jump entries and instruction anchors by reading/disassembling the file.
It performs **no native execution or behavioral comparison**.

## State handlers

The entries in the jump table at `19ACA10+(state−2)*4` are absolute RVAs.
They are not relative jump displacements.

| State | Handler RVA | Original action and next boundary |
|---|---|---|
|31|`19AAE01`|`IBattleLayout.PanToCurrentUnit(onFinish)`, slot17. Completion requests32.|
|32|`19AAE79`|`StartLeaderAbilitiesPhase19B10D0(onFinish)`. Completion requests33.|
|33|`19AAEB0`|Game event7 first, then completion requests34.|
|34|`19AAF14`|`StartUnitTurn19B1190`; there is **no unconditional request35**.|

The shared completion `1ADAFE0` reads the **captured source-state value**
from its display object, increments it, then calls `RequestState19A98B0`.
It does not read the machine's later current/pending state or recursively
execute the next handler. `OpeningContinuation` can remain pending while
a real leader phase executes asynchronously.

`BattleLayout.PanToCurrentUnit1235A40` compares the current unit's actual
`Definition.UnitClassC4` to commander1 at `1235A92`. A standard0 unit follows
the direct synchronous callback at `1235AA8`, without camera-pivot checks.
A commander follows the genuine `PanToCommander1235800` branch, including
owner/temporary-ownership handling. The adapter guards that branch; absent
rendering is not proof that commander camera work completed.

`StartLeaderAbilitiesPhase19B10D0` reads total `TurnCount94`. On exactly0,
it passes the actual `GameConstants.EncounterStartLeaderAbilityDelayBB0`
float; on other counts it passes0. The delay is not a newly guessed value.
It calls `PerformLeaderAbilityPhase1AE1D30` in both cases. That controller
enumerates its sorted tracker dictionary, obtains active ability contexts,
and builds a list. Only when that list is empty does `1AE22D2..22E5` call the
completion synchronously without scheduling an ability phase. Nonempty
lists take the real scheduled leader graph. The adapter requires the real
`perform_leader_phase(delay, completion)` implementation or a guard; it does
not treat leader abilities as a no-op on every later turn.

## StartUnitTurn ordering

`start_unit_turn` implements this admitted standard-character sequence:

1. `IBattleController.set_ActiveUnitStunned(false)` slot12 at `19B1290`.
2. `_endOfTurnReachedA3=false`, `CounterAttacksPendingA1=true` at
   `19B12A4/12AB`.
3. Read `IBattleAutoController.CurrentAutoStatus` slot0. Native values:
   manual0, full-auto1, basic-auto2. The guarded quality-level branch occurs
   before capturing the actor; the admitted profile has fewer than2 levels.
4. Capture the current actor at `19B1373`. If actual
   `GameConstants.BattlePvpRenderUi1EB` is true, call view slot94 with that
   actor and `autoStatus==0`. This flag is not inferred from battle type.
5. Enumerate the actual `AllUnitControllers98` in list order and call
   `ResetBonusMovesGiven1C49DC0` on **every controller**, including dead and
   recently summoned units. Counter-phase preparation's smaller subset is
   a different operation.
6. Execute complete `BattleStatController.TurnStarted1C30760` semantics.
   `StartUnitTurn` inlines the player turn-count and per-UnitDO-ID increments
   at `19B159B..1644`, then invokes nested
   `BattleStatTrackingController.TurnStarted1C31400` at `19B1669`.
7. Set actor move state READY0, AwaitingOpeningMove=true, actionsPerformed=0,
   clear the actual queued-move queue, in that order at `19B16A9..16CE`.
8. Read current `UnitDO.ActionCountMinEC` and `ActionCountMaxF0`, compute the
   signed32 bound `max−min+1`, call actual **BattleRandom** `nextInt(bound)`
   at `19B1716`, then store the budget. A fixed range still consumes
   `nextInt(1)`. Negative/overflowed bounds remain guarded. Presentation or
   target RNG must not be substituted for BattleRandom.
9. Dispatch actor-owned native `START_OF_TURN23` / protocol25 untagged, with
   null associated unit, at `19B1788`. The functional grouped dispatcher must
   finish all nested reactions before continuing.
10. Call the captured actor's
    `BattleTargetingController.CalculateAndSetCurrentTarget1C33020` with
    null optional pool/preferred-target arguments at `19B17A5`. Its returned
    nullable controller is assigned to that captured actor's `EnemyTarget258`
    at `19B17AA`. This is a real targeting/RNG boundary, not first-enemy logic.
11. Read `IBattleController.IsEraBattle` slot37 and call either
    `UpdateEraLevelDelta1D86B20` or `UpdateRelicLevelDelta1D86780`. These
    methods calculate a presentation delta and invoke view operations, rather
    than modifying combat stats. Each has an early return when its respective
    actual Units-controller enable flag is false; the adapter admits both
    flags false. Active flag/table/view branches need real implementation.
12. Read the captured actor's current HP. If positive, call
    `TriggerTurnStarted19BABE0`. If nonpositive and encounter status or
    override is terminal2/3/4, return without a new state request. Otherwise,
    actual `UnitComponentNullable.SuppressDeathSequence` slot5 determines
    request36 when false and37 when true (`19B1ACE..1ADA`). A null nullable
    component yields false in the original. Do not assume the component
    suppresses death merely because another controller is headless.

The functional statistics callback must cover the nested tracking body,
including enemy-death recording and category streak rules. Existing leaves
which count player turns or only reset enemy deaths do **not** establish that
the entire tracking callback is implemented. Such missing functionality must
raise at the integration boundary rather than silently counting as complete.

`RoundState.turn_owner` is the Python runtime's bookkeeping, not a separately
identified native FSM field. The integration must maintain that bookkeeping
at the correct actor boundary while wiring real conditions. Calling the old
whole `_begin_turn` body from a callback would double-reset flags/counters,
draw twice, or dispatch SOT twice; wire the individual supported operations.

## Trigger and real opening-move boundary

`trigger_opening_turn` follows `TriggerTurnStarted19BABE0`:

* Query auto status, then Units-module `ManualTurnEligable` slot6 **even in
  an automatic mode** (`19BAC3A`, `19BAC98`).
* Only manual0 + eligible + positive HP + not paralyzed + not fled invokes
  `StartAbilitySelectPhase19BAD80`. This path does not reset speed/overflow.
  A real manual callback can remain pending; the adapter does not auto-pick.
* All other branches set current actor speed fill to0 via the actual
  notification boundary, re-read `CurrentUnit`, reset overflow to0, then call
  `StartPlayerUnitMove19B1B60` (`19BAD30`, `19BAD3E`, `19BAD4C`, `19BAD68`).
  The re-read is retained, including if a callback changes current unit.

`start_player_opening_move` implements that move wrapper:

* `_unitMoveStartedA0=true` **before** combat-type-module slot18
  `HideCurrentUnitMessaging` and view slot40 `StartAbilityExecution`.
* After those callbacks, re-read current actor, store `_lastUnitToMove68`,
  then test positive HP, paralysis query and flee flag in native order.
* A dead/paralyzed/fled actor clears AwaitingOpeningMove at `19B1E75` and
  invokes genuine `EvaluateTurnConditions19B8340`. No forced next state is
  assumed from an inability to move.
* A capable actor calls actual context input provider `IBattleInputProvider`
  slot1 `DoMove(actor, callback)` at `19B1E35`. This provider must select and
  execute a genuine supported native opening move. Ability execution owns
  the `PerformOpeningMove1C47F36` AwaitingOpeningMove=false write.
* `StartPlayerUnitMove.b__0` at `1ADA000` is **only a notification callback**:
  on actual player ownership0, LIMIT_BREAK1 emits event6; every other native
  move type emits event5. Opponent ownership emits neither. It does not call
  `PerformOpeningMove`, roll a target or create successful damage.

Turn-priority/bonus selection is upstream of this chain, in ProcessUnitSpeed
and its actual selector/evaluator. These state handlers do not re-select an
actor, pop priority/bonus queues, or infer them from labels. Existing upstream
guards remain required. State35 is the counter phase, not unconditional
normal action selection.

## Admission, checks and remaining scope

The profile explicitly requires actual `BattleLayout`, `NoOpBattleView`,
`NoOpGameEventDispatch`, `BattleControllerCombatTypeCharacterModule`, protocol
character combat1, standard unit class0 and a never-started timer. It also
requires fewer than2 quality levels, disabled marker logging, disabled relic
and Era delta presentation, and a false attempted-lock-reset flag. These
inputs must be actual observations/configuration; lack of a renderer does
not establish them. Other configurations fail closed.

Twelve ordinary regression tests exercise callback and RNG ordering, bound1,
SOT death36/37, terminal death, async leader completion, manual gates, current
unit changes during callbacks, no premature AwaitingOpeningMove writes,
input-provider notification scope and profile rejection. Static source
verification checks81 instruction/table anchors in8 original sections.

No original-code execution comparison was performed for this adapter.
Input-provider AI, complete statistics streak logic, leader graph execution,
commander camera work, registered timer observers and extra presentation
branches are explicit functional prerequisites or guards. Tests/source
anchors do not prove an entire Journey battle, server acceptance, quest
counter advancement or rewards. There have been no account actions or
resource/crystal spending as part of this task.
