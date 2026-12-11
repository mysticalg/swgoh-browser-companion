# Native turn-tail replay

Full Journey completion remains unfinished. This work connects the end-of-turn condition and turn-based cooldown processing to a successfully replayed normal move and deferred counter phase. It does not make the account helper capable of authentic automatic Journey clears.

## Source-backed behavior

Source: installed0.41.1 `GameAssembly.dll`, SHA256 `be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`. Protocol condition numbers are used in the interpreter; internal native enums are translated explicitly.

| Native method / RVA | Reproduced behavior |
| --- | --- |
| `PerformMove` `1C481B0`, increment at `1C482DA`; finished callback `1D7A260` | Track actions performed and READY/PERFORMING/HAS_PERFORMED states while replaying moves. These records are part of the transaction and roll back with effects and criteria. This does not reproduce every availability, UI or animation callback in the surrounding method. |
| `PerformMove` `1C485A6`–`1C48636`; `AttackFinished` `1C491E0` | Start/end basic, special and general move conditions carry every native descriptive ability tag. When tags are nonempty, the associated unit is the owner, independently of the selected enemy. Empty tag lists do not invent an ability-ID tag. |
| `PerformMove` `1C4863B`–`1C48672` | Start a special's cooldown after its start callbacks and before effects execute. Basic execution does not restart its cooldown. |
| `PrepareForCounterAttacks` `1C49D50` | Reset action counters, maximum actions and move state before deferred counters, except recently summoned units. Do not clear the recorded counter targets as though they were the ordinary move queue. |
| `CanPerformAdditionalActions` `1C46D50` | A unit has more normal actions only when performed < maximum, HP >0, not paralyzed and not fled. A unit already performing a move remains pending even if its HP is now zero. |
| `EvaluateTurnConditions` `19B8340`, in-progress idle-view branch | Wait for additional actions, performing moves and—when configured—queued moves. Pending counters select state35 before end of turn. Otherwise, if the end latch is unset, emit END_OF_TURN (internal33/protocol32), set the latch and select state38, ProcessCooldowns. |
| `ProcessCooldowns` `19B2430` | Process the current turn owner's special contexts, then unique contexts tagged uniqueability_cooldown; turn-based counters decrement with signed32-bit arithmetic, floor0 and cap at the nonnegative signed-short maximum. Other units' cooldowns do not decrease merely because they counterattacked. Speed-based processing and the separate granted/ultimate context rules are not added by this routine. |
| `AbilityContext.SetCooldown` `1717F70` | Native counter clamp and optional cooldown-type filtering. A separate isolated harness compares this setter and the original decrement block with Python arithmetic. |

The matching public unit table's min/max action ranges are now retained in the catalogue, with original version and input SHA256 unchanged. Captured native UnitDef fields17 and18 are retained separately; absent native fields remain0. The input adapter connects these values to CombatUnit. It does not silently replace missing or multi-action metadata with1.

## Connected replay and its boundaries

`replay_native_attack_phase(..., end_turn=True)` runs the condition/cooldown tail after the normal graph and all supported deferred basic counters, in the same transaction. The ordinary phase API keeps `end_turn=False` for callers replaying separate components. The new mode requires a verified fixed-one-action range and rejects pending ordinary moves/queues, deaths, resolution signals and reinforcements. It uses recorded action states, not a fabricated successful condition count.

The supported completed component phase has no outstanding moves or queues and has started a move. Both values of the native `PreventTurnEvaluationBeforeStartMove` and `BattleCheckQueuedMovesOnTurnEnd` settings give the same tail result for that state. The implementation checks both combinations rather than choosing an unverified default. This is not a complete implementation of the configurable branches.

The caller supplies the component phase and explicit observed/test hit/counter decisions. [Turn-start continuation](journey-turn-start.md) now connects ready-state initialization, an explicit action draw (including bound1), start conditions, accepted opening meter reset and a guarded stun skip. Automatic owner/action selection, remaining StartUnitTurn tracking/view callbacks, view-idleness/destruction, status/override evaluation, multiple normal actions, assists and remaining bonus queues are still incomplete. A synchronous component replay is not evidence of those native callbacks having run in the original client.

The default turn tail reports state38 and nextState39 with **roundEndExecuted=false**. Optional `end_round=True` now connects the guarded round continuation described below. Unit cleanup, timers, speed/reset handling, death/revive completion, next-owner selection, AI, full seeded draw order and encounter/stage progression remain incomplete. `full_encounter_ready` and criteria completion flags remain false. No battle result is serialized or submitted, and no account resources are used.

## Round continuation

`EndRound` (`19B2700`) increments total and acting-side turn counts before invoking the RoundEnded subscriber. `BattleConditionPriorityController.OnRoundEnded` (`172F5D0`) performs protocol2 END_OF_ROUND and then protocol1 ROUNDCOUNT in **separate** grouped priority passes. Handlers created in the first pass participate in the second. The connected continuation reproduces this order and resets the move-start/round-start latches afterward. It guards unsupported unload/remove flags and pending deaths instead of pretending cleanup occurred.

`replay_native_attack_phase(...,end_turn=True,end_round=True)` includes this continuation in the attack transaction. `finish_round()` can instead finish a previously replayed turn tail. Further moves/lifecycle calls cannot bypass a pending round. Failures roll back counters, effects, criteria and round state together.

`start_round()` reproduces the priority controller's protocol3 notification (`OnRoundStarted`, `172F5C0`) with duplicate-start guards. It does **not** implement full StartUnitTurn, the CountDownHeadlessTimer subscriber or automatic owner selection; its trace explicitly reports timerExecuted=false. Local script resolution signals do not serialize or submit wins.

Single-tag unavoidable dispels may carry native UNRESISTABLE metadata. This admits the unchanged native Jedi one-up delayed dispeller used by the round regression. Resistible, multitag and cross-type paths remain guarded.

## Validation

- Thirteen offline regressions cover every normal pending-action reason; counter/end latch ordering; signed cooldown boundaries and tier selection; cooldown state observed at real special callbacks/damage; actor-only cooldown processing after a counter; unknown/multi-action range guards; atomic failure from an end-turn script; original multi-tag ability callbacks; absent tags; data retention; outstanding queues; and native two-full-turn taunt expiry using start callbacks followed by the connected end callbacks. The capital-ship onboarding ability in the tag test is an isolated graph fixture, not verified ship combat or crew stats.
- `tools/verify_journey_cooldowns_native.py` checks the installed binary hash and exact copied bytes, executes only original non-null setter/decrement paths against local dummy buffers, and never opens the game process. **60,192 setter/type-filter comparisons and10,032 decrement comparisons passed, with zero mismatches.** One shim supplies the decrement block's original RAX/RDX inputs and appends a return; null-error paths trap rather than calling an uninitialized native runtime. This verifies arithmetic/filtering, not callback timing or complete encounters.
- Twelve round regressions cover separate priority passes and newly installed handlers, unchanged native delayed dispelling, acting-side counts, duplicate starts, pending-round barriers, atomic failure, script resolution signals, signed32-bit counter overflow and unsupported death/cleanup flags.
- Eleven additional [turn-start regressions](journey-turn-start.md) connect the ready state and normal/stunned opening paths to these continuations. Native component comparisons and fixture tests do not establish live quest-counter, Journey-tier or reward advancement.


## Shared queued combat dispatcher

journey_combat_update.advance_combat_update now binds the production queued
update pump to ordinary states29..41: round start, speed selection, opening
prelude/input, real opponent AI selection/execution, deferred counters,
turn cooldowns, native round recording/cleanup and cutscene/camera boundaries.
The actual headless frame-skip branch yields between turns; no sleep or invented
animation completion is inserted. Unsupported terminal/death stages still stop.

Opening target acquisition uses each acting side's dedicated native target RNG,
actual main-controller membership, captured current target, and configured tactic.
Weighted selection requires real weight definitions and category/health queries,
even for a singleton pool. The old test-local fixed RNG is not used. Opponent AI
can then refine the target; that write updates native_opening_targets before its
ability/evaluator runs, not after damage. The current-target checkpoint must
agree with the opening controller capture.

All configuration remains explicit: source-validated speed/opening/round/boundary
profiles, current evaluator, actual round-start subscriber list, record observer,
leader contexts/callbacks, and a functional player move policy. There is no
invented default player basic or fabricated empty timer/record subscription.
NPCs use retained native constructor contexts or an explicit complete capture;
unknown special rules/AI configuration remain guarded by the existing selector.

Validation: 72 focused update, speed, opening, opponent execution, NPC/input,
round and reload checks passed. The shared dispatcher completed two real local
nonlethal ability turns with speed-selected actors, player damage, native NPC
choice, opponent damage, cooldowns, round count/record-index updates and genuine
frame yields. Missing context provenance, record state, player policy, weight
data, unknown subscribers or terminal State44 roll back the entire attempted
update including damage and all RNG streams. No account resources were spent.
This establishes a connected offline ordinary-turn loop, not original-client
parity, live quest advancement or complete encounter/stage/result automation.


## Connected encounter-end boundary

The shared dispatcher can now consume an actual pending immediate State42 via
the existing native encounter-end handler, then dispatch44 (round cleanup and
PvE OnEncounterFinish),45 (no-op cinematic) and46 (synchronous camera branch).
An explicit terminal status/override and real PvE finish profile are required.
An active encounter timer still needs its actual StopTimer callback; pending
death callbacks and asynchronous camera completion remain guarded. A suspended
update cannot consume the pending immediate encounter-end state.

The queued pump accepts explicit stop_before_states inspection checkpoints.
It leaves that native queued state untouched and reports inspectionBoundary,
without claiming a native frame yield or marking the battle finished. The
connected lethal integration stops before47, whose encounter/stage selection
is not implemented. Without an admitted inspection boundary, unknown stages
still fail and roll back the attempted update. The immediate handler and the
queued suffix share one outer runtime transaction.

Validation: 59 focused queued-update, encounter-end, lethal/death, opponent,
opening, speed, round and reload checks passed. An actual original lethal basic
graph plus completed native death callbacks produced pending State42/status2;
the shared update then executed44/45/46, performed real modeled round counters
and cleanup, and retained47 for inspection. Late panned-camera failure preserved
the original terminal machine, counters and trace. These are offline source-backed
model integrations, not a live encounter clear, battle result, quest-counter
advance or reward claim. No account resources were spent.
