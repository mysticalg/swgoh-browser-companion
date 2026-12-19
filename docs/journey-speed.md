# Connected native speed advancement

The offline runtime now connects normal speed-based unit selection to native
fill/cooldown advancement, ready/start conditions, the ability/counter phase and
turn/round endings. It remains incomplete for automatic account clears: seeded
decisions, AI, complete opening sets, priority/bonus turns, deaths and stages
are still required. No new Journey tier or account quest completion was proved
by this change. Verified changes continue to be published as they become ready.

Source: installed0.41.1 `GameAssembly.dll`, SHA256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.
The matching native configuration snapshot has UnitSpeedFillMax=1000; changing
live configuration is not independently validated by an arithmetic harness.

| Native source | Connected behavior |
| --- | --- |
| FSM ProcessState `19AADF7`; ProcessUnitSpeed `19B0D4A` | The normal clock stage calls ProcessUnitsSpeed before the selected unit starts its turn. The selected owner must subsequently match begin_turn; component APIs cannot bypass that start after selection. |
| DetermineTicksToNextAttack `1D831C0`; PopulateNextUnitCandidateList `1D839B0`; ProcessUnitsSpeed `1D82620` | Existing source-derived normal selection is connected to the runtime: time-to-fill, projected overflow, then highest speed. Remaining ties require an explicit native/test index. Fled units cannot win selection. Nonempty priority queues, reserves, pending moves/deaths and incomplete states retain guards. |
| AdvanceUnitSpeedFill `1D84020`–`1D84094` | Iterate all registered controllers. Living nonfled units gain float32(max(speed,0) * ticks) in both fill and overflow; no clamp and no deployment filter are added to this loop. Dead/fled meters stay unchanged. Nonfinite/overflowing fills are guarded. |
| AbilityDefinition.Factory `1053BD0`–`1053C2F` | Turn-based protocol Cooldown supplies its maximum. For speed-based definitions, that same field supplies a signed-short **rate**; the maximum instead comes from UnitSpeedFillMax. A nonzero speed-based tier override remains guarded. |
| AdvanceUnitSpeedFill `1D84124`–`1D8419F`, `1D84263`–`1D842DE` | Process special contexts followed by unique contexts, including dead/fled/zero-speed units. Only SPEED_BASED counters advance here. Native basics and turn-based counters remain untouched. Float32(rate + modifier) * ticks is truncated with CVTTSS2SI semantics, subtracted with signed32 wrapping, then clamped. |
| GetModifyCooldownAmount `1AEC3C0` | Reads MODIFY_COOLDOWN trackers (internal36/protocol37), selected SPEED_BASED/TURN_BASED flag and ability descriptive tags. This effect family is not implemented; unknown/injected persistent families are rejected. Supported runtime effects cannot silently stand in for those modifiers. |
| OnUnitCooldownsChanged `1C4A2A0`, module slot6 | Reached for every controller after its cooldown contexts. PvE player's implementation `BBB6A0` is a no-op; PvE opponent's `1D7A6D0` rebuilds the selected unit's ability HUD. No combat-condition event is invented for this UI callback. View execution is recorded as absent. |

`start_round(); select_turn(tie_index); begin_turn(owner,action_offset)` connects
selection to the existing normal/stunned turn paths. Round completion clears
the selected owner and clock latch. Time cannot be applied twice, after a turn
begins or across a pending round. `advance_time(ticks)` is also available for
an explicit observed time component; it does not choose a unit or execute a
complete FSM. Priority turns, action budgets and all random decisions are not
silently supplied by these interfaces.

All mutable updates are transactional. A late missing definition, unsupported
modifier, invalid time or other unsupported state leaves prior meters,
cooldowns, effects, criteria and round state unchanged.

## Validation

Nine regressions cover source metadata/rate conversion, fractional decrement,
clamping and signed conversion limits, dead/fled/reserve/zero-speed/basic
differences, unique contexts, late rollback, duplicate-clock/owner/start
guards, explicit ties, priority guards, and successive normal rounds. One
integration uses all four unchanged Mission/Zaalbar unique graphs at their
previously verified tiers with native-derived counter pools: selection and
start conditions lead into normal damage, ally-health-triggered taunt and
retribution, a later deferred counter, cooldowns and round totals.

`python tools/verify_journey_speed_native.py` passed21,008 speed-cooldown
comparisons and20,000 fill comparisons with zero mismatches. It validates the
binary hash and exact copied instruction blocks, supplies their original
register inputs, preserves nonvolatile registers and uses local dummy buffers.
No copied block calls the game runtime, opens its process or contacts an
account. The harness verifies float32 multiply/add, CVTTSS2SI, signed wrapping
and clamping. It does not validate a complete ProcessUnitsSpeed invocation,
seeded RNG order, target/ability AI, native callback scheduling or quest claims.

Full encounter readiness and criteria-completion flags remain false. Speed
cooldown **activation**, MODIFY_COOLDOWN37 graphs, other module variants,
complete view/status/timer hooks, leader phases, multi-action and bonus queues,
deaths/revives, stage transitions and live server advancement still need work.

The full Python suite passes409 tests, including the nine speed regressions. No account resources, crystals or battle entries were used for this work.
