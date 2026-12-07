# Native Journey turn-start continuation

This connects ready-state/action-budget initialization and start-of-turn
conditions to the existing normal move, deferred-counter, cooldown and round
continuations. Full Journey encounter readiness remains false. Owner, action
draw and move decisions are still explicit observed/test inputs; the helper
does not submit results from this engine.

Source: installed0.41.1 `GameAssembly.dll`, SHA256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.

| Native source | Connected behavior |
| --- | --- |
| `BattleFsmController.StartUnitTurn` `19B12A4/19B12AB` | Clear end-of-turn latch and mark counters pending before unit turn initialization. |
| `StartUnitTurn` `19B1420`–`19B1477`; `ResetBonusMovesCounter` `1C49DC0` | Clear the bonus-move dictionary for every registered unit. This is separate from action counts and counter-target queues. |
| `StartUnitTurn` `19B16A9`–`19B171D`; `SetReadyToMove` `1C46C30` | Actor becomes READY, AwaitingOpeningMove=true, actions=0 and ordinary queued moves empty. Draw `nextInt(int32(max-min+1))` and add the minimum with native signed32 arithmetic. Fixed ranges still need their bound1 draw. Other units' action counts/queues are preserved here. |
| `StartUnitTurn` `19B1788` | Fire owner-scoped protocol25 START_OF_TURN after that ready state and action draw. Existing native trigger/expiration priority logic observes the initialized state. |
| `TriggerTurnStarted` `19BAD30`–`19BAD50`; `ManualAbilityPlayerConfirmed` `19BAAC4`–`19BAAE0` and `PlayerManualAbilityHandleConfirm` | Accepted nonmanual/manual move entry resets only the actor's speed fill and overflow. `SetSpeedFill` `1C51FF0` writes the fill and notifies the view; it does not clamp it or fire a combat-condition callback. |
| `StartPlayerUnitMove` `19B1C1E` | Set the move-start latch before ability callbacks. **Correction:** `UnitMoveStart` `19BAB70` only zeros the native turn timer; it does not set this latch. A standalone ability component no longer pretends to execute the FSM move-entry boundary. |
| `PerformOpeningMove` `1C47F36` | Clear AwaitingOpeningMove before the normal ability graph. |
| `StartPlayerUnitMove` `19B1D30`–`19B1D65`, `19B1E75` | A living stunned actor skips the ability, clears the opening latch and proceeds through the no-action counter/end-of-turn path. Current support guards deaths, fleeing, pending queues and unsupported action ranges. |

`start_round()` followed by `begin_turn(owner,action_offset,decisions)` now
initializes the recorded native unit turn. `replay_native_attack_phase` consumes
that opening state and may run the connected end tail and round. It does not
overwrite the initialized budget or allow another unit's normal phase to
replace the active actor. Duplicate starts, duplicate opening phases and manual
start-event/component bypasses while this turn is active are rejected.

If the phase was deliberately replayed without its end tail, `finish_turn()`
then `finish_round()` supplies those continuations. `skip_stunned_turn()`
handles the supported no-ability branch and can optionally finish its round.
The actor's original full-turn stun expires through the normal25/32 condition
pair; no ability-use or damage count is fabricated for the skip. Transactions
roll back ready state, counters, effects, damage and criteria together on a
missing decision or unsupported callback.

## Validation and remaining work

Eleven offline regressions cover initialized state seen by callbacks, clearing all
bonus counters, preserving other action state, explicit fixed/random action
draws, signed boundaries, duplicate/bypass guards, failed callback rollback,
native two-turn taunt expiry, separate phase/tail continuations, move-entry
latch order, actor-only meter reset, native one-turn stun expiry and a normal
move in the following round, and guarding incomplete multi-action execution
after accurately initializing its action budget. The earlier native effects are unmodified; stun
fixtures begin with an explicitly observed/applied effect state and do not
claim to reproduce its earlier application.

`python tools/verify_journey_turn_start_native.py` compares original copied
instruction blocks against local dummy memory:10,049 action-bound cases,
14,907 action results,14,907 ready-write cases and14,907 opening-latch cases,
all with zero mismatches. It verifies the installed binary hash and each copied
block's exact bytes. Shims supply register inputs and preserve nonvolatile
registers; no block calls the native runtime, opens the game process or sends
account requests. Queue clearing, event order, RNG scheduling and complete
turns are outside that isolated arithmetic/write comparison.

The [speed continuation](journey-speed.md) now connects normal next-owner
selection and speed cooldown/fill processing. Priority/bonus queues, remaining
speed-stage hooks and speed-cooldown activation/modifiers, seeded RNG stream initialization
and draw ordering, battle-stat turn-streak tracking, target/ability selection,
multi-action turns, timed/view callbacks, death/revive completion and stage
transitions remain required. A native local resolution signal is not a verified
account win. Fleet/loaned/resumed input gaps and encounter-specific missing
graphs also retain their existing guards.

The full Python suite passes400 tests after this continuation. These checks do not establish live Journey-tier, quest-counter or reward advancement. No account resources or crystals were spent in this investigation.
