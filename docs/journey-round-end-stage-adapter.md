# Nullable-current EndRound adapter

`helper/journey_round_end_stage.py` follows the retained original
EndRound19B2700 source for both ordinary State39 and encounter-ending
State44. It does not require a pending turn owner or a nonnull CurrentUnit.
It does not execute either state's continuation handler.

Source audit: GameAssembly build0.41.1, prior recorded SHA256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.
Retained disassembly is `work/analysis/DeathTurn-EndRound.asm.txt`.
This new adapter has static source evidence and ordinary Python regressions;
**no original-code execution comparison was performed for it**.

## Native order

| Source | Behavior preserved |
|---|---|
| 19B27A4 | Increment total TurnCount94 with signed32 wrap. |
| 19B27AB | Native shutdown branch differs; this adapter explicitly rejects wasShutdown=true. |
| 19B27D0..19B2833 | Owner1 increments OpponentTurnCount9C; otherwise increment PlayerTurnCount98. A null CurrentUnit also takes the player increment. |
| 19B2840..19B29B3 | Nonnull current captures UnitDO, owner and new total count; apply the round-record type filter; optionally add a record; then increment recordIndex30 even when the filter rejected logging. Null current skips all record/index work. |
| 19B29B7..19B29CB | Invoke complete RoundEnded subscribers while unitMoveStartedA0 is still its prior value. |
| 19B29CE | Set unitMoveStarted=false only after subscribers return. |
| 19B29F0..19B2AF3 | Native ship1/protocol ship2 only: iterate AllUnitControllers98 and call UnloadUnit1D7F6B0 for each UnloadOnTurnEnd22E=true. No HP/death predicate. |
| 19B2B69..19B2B9A | Re-read CurrentUnit after callbacks/unloads; if nonnull and RemoveOnTurnEnd22F=true, call RemoveUnitFromBattle1D81970. Other units' remove flags do not trigger removal here. |

The admitted priority subscriber OnRoundEnded172F5D0 completes native
END_OF_ROUND1/protocol ENDOFROUND2, then native ROUND_COUNT0/protocol
ROUNDCOUNT1. Both have null associated units. These must be separate completed
dispatches: a tracker created by the first is eligible for the second.

EndRound has no direct view, game-event, domain or timer notification call.
Such effects may arise through actual registered RoundEnded subscribers or
their conditions. Do not add a guessed generic update or silently drop
additional observers. EndRound does not clear CurrentUnit, killedBy/DEAD,
selected targets, or all logical round fields; it does not process cooldowns
or request a next FSM state.

## Explicit API

`end_round(profile, state, context, **callbacks)` uses:

- `RoundEndProfile(was_shutdown, timer_never_started, combat_type,
  round_ended_subscribers)`. The known admission is non-shutdown, never-started
  timer and the actual priority-only RoundEnded observer set. Native combat
  types are represented as protocol character1/ship2. Unknown observers and
  previously registered timer paths remain guarded.
- `RoundEndState(turn_count, player_turn_count, opponent_turn_count,
  move_started, record_index, battle_start_time)`.
- `RoundEndContext(current_unit, main_units, main_version)` and explicit
  `RoundEndUnit` owner/unload/remove inputs. CurrentUnit may be None and need
  not be a member of the main list.
- Mandatory `should_log_round()`, `read_timestamp()`,
  `add_round_record(record)`, `dispatch_condition(protocol_id, associated)`,
  `unload_unit(unit)` and `remove_unit(unit)` callbacks. They implement their
  actual supported paths or raise; merely accepting the callback is not
  proof of native effect/removal/serialization support.

If logging is allowed, the immutable RoundIncrementRecord contains captured
unit/owner/new total count, the pre-add index, signed64 timestamp-minus-start
and from_cheat=false. RecordAdded reentry may change record_index; the final
increment applies to that resulting index, as in source. This is a logical
record shape, not a complete native battle-record serializer.

The adapter re-reads CurrentUnit after conditions and ship unloads. Ship main
list identity/version changes are guarded instead of silently adopting Python
list mutation semantics. Cleanup bodies remain mandatory functional callbacks;
their actual prerequisites and side effects must be supplied by the caller.
The caller also owns transactional rollback and State39/44 continuation.

## Regression evidence and limits

`python -m unittest discover -s tests -p test_journey_round_end_stage.py`:
8 tests pass. They cover null-current player count/no record, opponent counts,
filtered-record index advancement, logging fields/timestamps, sequential
condition visibility, callback-changed CurrentUnit, ship/character cleanup
predicates, signed32 wrap, record-add reentry and unsupported observer/list
mutation guards.

These are ordinary Python regression tests informed by static source. They
do not execute original machine code, full RoundEnded effect graphs, native
record/unload/remove implementations, subsequent states, complete encounters
or live quest counters. No game-process, account or resource actions were used.
