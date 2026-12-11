# Native previous-effect target selection

Protocol selector5 (native SELECT_PREVIOUS4) now uses explicit prior-target
controller identity in the preferred evaluator and the seeded character effect
path. Evaluate1C343E8..1C34406 tests PreviousTargets30 for null, then Contains
for each currently qualified potential target. Output remains in the current
potential-pool order; it is not the prior collection's order. Empty/null previous
collections produce no targets. Missing or stale context is not guessed.

## Initial scan versus actual execution

BattleUnitAbilityController.CanBeApplied18D2B50 passes null previousTargets to
each module during the character's ally/enemy prepass: EDI is cleared18D2C8D,
and argument6 is zero at18D2E0A. Thus PREVIOUS does not invent prepass recipients
from the selected enemy, earlier module qualification or an earlier ability.
The ordinary AI's fresh targeting context likewise has no previous targets.

During module execution ApplyToValidTargets13DE5DE calls
BattleEffectContext.GetLastEffectResult13D56C0, gets its Keys through28810, then
passes those keys to CanBeApplied13DE619. GetLastEffectResult returns the final
result dictionary at13D574B..13D5776, or the shared empty dictionary if there are
no results13D5715..13D5745. The runtime now reads that same last dictionary's keys,
not the module's explicit numeric contextIndex inputs and not its prior qualified
target set. Unknown result-controller IDs or unavailable result dictionaries stop.

Zero-valued entries remain keys. That does not bypass a separate CONTEXTUAL_EXECUTE
numeric gate: the original Holdo deflection module still skips when its relevant
numeric context is zero. Qualification and contextual execution remain separate.
Triggered child modules retain their existing fresh selection roll and pass the
same previous-result keys through their native qualification checkpoint.

## Connected original ability

Holdo's original basic graph tiers0 and6 now execute its damage, lowest-survivability
Resistance ally dodge grant and PREVIOUS deflection grant on that same ally. The
later graph's original expiry handler is also registered. A more injured ally with
enough protection can be passed over, matching combined survivability selection.
The actual local `featcounter_foresight` increases once while both dodge and
deflection stats change. No second Foresight increment is invented.

Seven focused checks cover both graphs, null prepass, last-versus-earlier result
keys, zero-value/context-gate distinction, triggered execution, current-pool order,
side/alive filters, stale/missing previous-controller refusal, and read-only
objective planning followed by execution through the player provider.

These are source-backed offline component/graph tests, not an original-client
full encounter trace or live saved quest-counter progress. Full encounter
readiness and result submission remain false. No account mutation or resource
spending was used; remaining initialization, mechanics and records need work.
