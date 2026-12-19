# Critical damage and chance objective effects

Original CRITICAL_DAMAGE modifiers are admitted as protocol/native stat16. Original CRITICAL_CHANCE_PERCENT_ADDITIVE modifiers are admitted as protocol53/native59; the existing active-effect query aliases this contribution to physical21 and special22. Cached initial stat values are not re-aliased or added twice. These are bonuses, so Critical Damage Up's +0.5 adds to the native base critical multiplier1.5 rather than replacing it with a displayed percentage.

## Executed original graphs

- Princess Leia special1, context tier0: the objective player provider chooses the full graph, applies Critical Damage Up +0.5 and records one featcounter_crit_damage_buff. Its native multiplier becomes2.0 before defender reduction.
- Biggs basic, context tier0: an actual seeded critical hit fires the original critical handler and grants Critical Damage Up to one random eligible ally. A noncritical hit does not fire it. This triggered child is not falsely counted as guaranteed potential during objective planning.
- Biggs's independent 25% Critical Chance Up: a successful native seeded draw applies +0.25 to both chance families. A failed seeded draw still records its application attempt without installing the stat modifier. A two-full-turn expiry restores both initial values.
- B2 basic, context tier0: after an actual MagnaGuard Target Lock application, the original contextual module applies Critical Damage Down -0.5 to the selected holder, records one attempt and restores the value after two full turns. Without Target Lock the module is skipped and no attempt is invented. Other enemies remain unchanged.

## Evidence and limits

208 related offline combat tests passed, including seven new original-graph checks. The installed hash-guarded numeric amount/classifier verifier passed180,000 comparisons with zero mismatches, extending the original native stat16 and59 cases with the actual +0.5, -0.5 and +0.25 coefficients. This validates numeric amounts and buff/debuff classification, not complete battle parity or every original ability using these parameters.

No account resources were spent and no battle results or quest criteria were submitted for these checks. Full encounter readiness remains disabled. Account rank/cooldown/unlock constraints, unsupported selected-ally input, and other unimplemented graph parameters retain their guards. Live quest-counter advancement and complete automatic encounters remain outstanding under the overall mission/quest goal.
