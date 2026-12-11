# Vulnerable in the native quest battle engine

The original MODIFY_STAT parameters ATTACK_CRITICAL_NEGATE_PERCENT_ADDITIVE and ABILITY_CRITICAL_NEGATE_PERCENT_ADDITIVE now map to protocol stats 35 and 36 (native 40 and 41). Their definition amounts retain the decimal scaling used by the native modifier factory.

The complete original specialability_marajade01 rank-7 graph (tier index 6) can execute locally. Its generic_vulnerable_debuff_attack_mental applies -5000 physical critical avoidance and chains generic_vulnerable_abilitypower_debuff for -5000 special critical avoidance. Only the first half carries featcounter_vulnerable_debuff: the engine records one attempted application, including when that first half is resisted. It does not record two attempts for the two stat modifiers.

Both damage families query the modified values through the existing critical chance routine. A real seeded Zaalbar basic follow-up critically hits. The effects persist after an unpaired turn-end event and expire together after the target completes a full turn. Active general critical avoidance remains additive: an isolated original Chewbacca Guard module can outweigh Vulnerable. This Guard module fixture does not establish support for Chewbacca's entire unique ability.

Objective planning now supplies a read-only cardinality seed for roots with multiple native target rules, as it already did for seeded choice selectors. Planning neither advances the battle RNG nor changes counters. The actual selected original graph executes separately using its saved native random state. Duplicate-target execution and unsupported targeting retain their guards.

Validation: 201 related combat tests passed, including five new Vulnerable cases and the objective-planning/execution regression. The isolated original ProcessCritChance verifier passed 20,000 cases (13,333 exact chance comparisons, zero mismatches), including queried avoidance values -5000, 0, 5000 and 10000 for physical/special families. The verifier uses a controlled stat getter, so this comparison proves chance arithmetic/selection/RNG, not the entire modifier-query implementation. GameAssembly SHA256: be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6.

These are offline native-engine components. Full encounter readiness remains false; no win results or quest criteria were submitted to the live account, no account resources were spent, and no live Vulnerable counter increase is claimed by this release. Automatic complete encounters and live verification remain outstanding under the broader quest-condition goal.
