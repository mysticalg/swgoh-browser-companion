# Lethal ability to encounter-end handoff

The original `UnitFSMController.get_IsIdle` at `1046DC0` checks its playing-hit
latch before exact state names `Idle-Battle`, `Dead Idle` and `Flee Idle`.
`journey_lifecycle.view_from_fsm_state` now preserves those checks using explicit
underlying FSM presence, current state name, destroyed state and hit latch.
Zero HP and a Python scheduler's callback-completed flag are not substitutes.

`CombatRuntime` death finish now also accepts a functional evaluator input
provider. It reads the provider at the genuine idle-evaluation callback, after
own DEATH and the turn-finish subscriber have run. This matters because the
native death scheduler is already in `Dead Idle` while its final bookkeeping
flag is still false. A snapshot taken before the frame was stale and delayed
the terminal encounter evaluation unnecessarily.

The lethal regression executes the original Zaalbar basic graph, actual
damage and the existing death scheduler. After two explicit resolved wait
frames, the finish callback observes `Dead Idle` before its bookkeeping flag,
sets the genuine health-derived victory status and requests State42. No extra
test-supplied reevaluation, fake FINISHED event or assigned victory is used.
The controlled wait durations and renderer profile remain fixture inputs.

`journey_update_runtime.enter_encounter_end` executes that pending ordinary
State42 handoff. Original jump-table entry `19AB050` calls SetBattleState with
44; it does not run State43, clear all speed meters or itself run EndRound.
The helper preserves current-state104: the queued update loop writes that
field, while a direct ChangeState42 does not. Pending native death callbacks,
nonterminal status, quit state and nested dispatch are guarded.

## New source map

A one-shot metadata inspection of the signed-in original process resolved
`BattleControllerPveModule.OnEncounterFinish` to `1991E30`. Only type/method/
field metadata was read; no battle method was invoked, account object dumped,
purchase made or result sent. The inspector detached afterward and is not a
runtime helper dependency. Private analysis files remain excluded from Git.

Original source at `1991E6B` checks `_timeRanOut` (offset48 hex). If false and
`_timerSource` (4C hex) equals2, it invokes timer interface slot3 through
`_battleTimer` (40 hex), then view interface slot89 through `_battleContext`
(38 hex). Other combinations return. Encounter-finish implementation must
preserve this branch; it cannot simply omit both module callbacks at States44
and47. The subsequent [encounter-cleanup binding](journey-encounter-end-runtime.md)
implements this source branch alongside real EndRound and the admitted
presentation boundaries. Timed configurations still require actual timer
operations; enabled timers are not silently discarded.

These changes do not yet execute a complete account battle, serialize/submit
its result or advance the three live Journey quest counters. Full encounter
cleanup and result construction remain required; `full_encounter_ready` stays
false and unsupported account execution remains guarded.
