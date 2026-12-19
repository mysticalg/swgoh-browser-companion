# Turn-meter removal and delay effects

The original generic_delay_self_tagged module is speed-fill recovery with a
negative multiplier. It is not a wall-clock wait. The engine now admits its
UNRESISTABLE flag for the verified unavoidable SPEED_FILL path and executes
negative recovery, conditions, recent-recovery storage and enemy-removal stats.
No artificial sleep or skipped module is introduced.

## Native evidence

RecoveryModule.ApplyToTarget13E795B..13E7AB7 bypasses the concrete resistance
check for unavoidable application or the unresistable flag40. Resistible SPEED_FILL recovery is now connected as documented in
[journey-resistible-recovery.md](journey-resistible-recovery.md); other recovery
types retain their existing guards.13E7AEE..13E7BC4 calculates requested recovery,
clamps current fill to0..UnitSpeedFillMax1000, invokes the view boundary before
writing overflow and resets overflow to the new fill below maximum.

13E7BCD..13E7C2A emits intended gain/removal from requested sign. Actual fill
change is calculated after this intended event.13E7C43..13E7C98 checks effective
source owner PLAYER0 and target OPPONENT1, promotes the actual negative SINGLE
change to DOUBLE and subtracts it from the player turn-meter-removal total.
The runtime connects that to the existing MoveStatistics native accumulator;
missing required observers stop the atomic move instead of losing its statistic.
Self/ally removal and opponent-source removal do not increment this total.

13E7C98..13E7D54 writes RECENT_RECOVER_VALUE with the source-effect identity
before dispatching actual removal. Existing-key storage respects configured
native bounds; insertion retains the native no-clamp first-write behavior.
This setter emits no generic blackboard change conditions. Fully clamped
removal still emits the intended condition, but has no actual removal condition,
blackboard rewrite or statistic increment.

## Original graphs and limits

Eight focused tests execute the original delay module; the complete original
specialability_marajade02 tier6; its Shock, Offense Down, Stagger and Stealth
attempt counters; and a subsequent original Zaalbar basic that triggers the
applied Stagger and resets750 fill to0. Both intended and actual removal
conditions are observed. The stat tests execute Chief Nebit's original delay
module, counting actual25/50 reductions rather than the larger requested amount.
They also cover bounds, empty meters, owner gating and atomic refusal without
required statistics observers.

This closes the delay-module blocker reported in journey-multiple-target-rules.md.
The later journey-dispel-groups.md increment adds the first special's original
dispel module; its separate Vulnerable parameter is still guarded. Recovery-
modifier aggregation, remaining resistible recovery paths and repeated-target
execution remain outstanding. The noUI view boundary is traced, not rendered.

These are original graphs executed in offline controlled battle state, not a
live account quest-counter increase. Full encounter readiness and finish
submission remain false. No account resources or results were submitted.
