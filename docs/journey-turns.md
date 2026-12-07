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
| `ProcessCooldowns` `19B2430` | Process the current turn owner's special contexts; turn-based counters decrement with signed32-bit arithmetic, floor0 and cap at the nonnegative signed-short maximum. Other units' cooldowns do not decrease merely because they counterattacked. Speed-based processing and the separate granted/ultimate context rules are not added by this routine. |
| `AbilityContext.SetCooldown` `1717F70` | Native counter clamp and optional cooldown-type filtering. A separate isolated harness compares this setter and the original decrement block with Python arithmetic. |

The matching public unit table's min/max action ranges are now retained in the catalogue, with original version and input SHA256 unchanged. Captured native UnitDef fields17 and18 are retained separately; absent native fields remain0. The input adapter connects these values to CombatUnit. It does not silently replace missing or multi-action metadata with1.

## Connected replay and its boundaries

`replay_native_attack_phase(..., end_turn=True)` runs the condition/cooldown tail after the normal graph and all supported deferred basic counters, in the same transaction. The ordinary phase API keeps `end_turn=False` for callers replaying separate components. The new mode requires a verified fixed-one-action range and rejects pending ordinary moves/queues, deaths, resolution signals and reinforcements. It uses recorded action states, not a fabricated successful condition count.

The supported completed component phase has no outstanding moves or queues and has started a move. Both values of the native `PreventTurnEvaluationBeforeStartMove` and `BattleCheckQueuedMovesOnTurnEnd` settings give the same tail result for that state. The implementation checks both combinations rather than choosing an unverified default. This is not a complete implementation of the configurable branches.

The caller supplies the component phase and explicit observed/test hit/counter decisions. Automatic StartUnitTurn, its ready-state random draw (including a bound1 draw), native view-idleness/destruction, status/override evaluation, multiple normal actions, assists and remaining bonus queues are still incomplete. A synchronous component replay is not evidence of those native callbacks having run in the original client.

The last trace row reports state38 and nextState39 with **roundEndExecuted=false**. `EndRound` `19B2700`, unit cleanup, round notifications, speed/reset handling, death/revive completion, next-owner selection, AI, full seeded draw order and encounter/stage progression remain to be connected. `full_encounter_ready` and criteria completion flags remain false. No battle result is serialized or submitted, and no account resources are used.

## Validation

- Thirteen offline regressions cover every normal pending-action reason; counter/end latch ordering; signed cooldown boundaries and tier selection; cooldown state observed at real special callbacks/damage; actor-only cooldown processing after a counter; unknown/multi-action range guards; atomic failure from an end-turn script; original multi-tag ability callbacks; absent tags; data retention; outstanding queues; and native two-full-turn taunt expiry using start callbacks followed by the connected end callbacks. The capital-ship onboarding ability in the tag test is an isolated graph fixture, not verified ship combat or crew stats.
- `tools/verify_journey_cooldowns_native.py` checks the installed binary hash and exact copied bytes, executes only original non-null setter/decrement paths against local dummy buffers, and never opens the game process. **60,192 setter/type-filter comparisons and10,032 decrement comparisons passed, with zero mismatches.** One shim supplies the decrement block's original RAX/RDX inputs and appends a return; null-error paths trap rather than calling an uninitialized native runtime. This verifies arithmetic/filtering, not callback timing or complete encounters.
- The current full Python suite passes371 tests. Native component comparisons and fixture tests do not establish live quest-counter, Journey-tier or reward advancement.
