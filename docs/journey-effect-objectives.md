# Additional native effect objectives

The objective-directed player provider now has original-graph offline checks
for six more effect conditions. These are executed effects and local native
counter observations, not server-confirmed quest completions.

| Condition | Tested actual active graph | Evidence |
| --- | --- | --- |
| Target Lock | MagnaGuard basic, context rank0 | Chooses basic, applies Target Lock, records one native attempt |
| Daze | Holdo special1, context rank0 | Chooses special, applies Daze, records one native attempt |
| Ability Block | Luminara special1, context rank0 | Applies native stifle effect and records one attempt |
| Expose | Finn special2, context rank0 | Applies Expose and Stun; later genuine basic hit triggers Expose damage and expiry |
| Tenacity Down | BB-8 basic, context rank0 | Changes decimal Tenacity, leaves special defensive rating unchanged, expires and restores the original value |
| Protection Up | Wampa special1, context rank0 | One real move applies Daze and grants a max-health-based bonus shield pool |

These controlled component fixtures explicitly select the stated context
ranks. They do not infer an account unit's available rank or upgrade it.
The connected native-input adapter remains responsible for actual unlocks,
rank, cooldown, context identity and grant provenance.

## Changes

Tenacity's effect parameter is `RESISTANCE`, native UnitStatEnum19, protocol
stat18. It is distinct from `SUPPRESSION`9, which is the special defensive
rating. The stat enums and checked query catalogue provide this mapping.
The shipped generic Tenacity Down graph subtracts9999; its decimal result is
not floored to zero. The native resistance calculation separately clamps the
Tenacity-minus-Potency term before adding its base resistance chance.

Expose's type6 immunity marker uses `CONDITIONAL_FILTER`. Native base
ApplyToValidTargets at13DE744..13DE7D6 applies that filter before concrete-module
dispatch; it does not restrict it to count queries. The existing implementation
of the filter is now admitted for type6. Triggered children retain the actual
event associate, ordinary target predicates and controller identity. A two-foe
check confirms that hitting one exposed holder does not damage or expire the
other holder's Expose. That test uses Geonosian Spy's actual context rank4,
the first shipped rank with100% Expose chance, without modifying definitions.

The seeded persistent-module envelope now admits PARALYSIS3 alongside CURSE4.
Both use the base target-chance pass and the persistent module's resistance
loop. No extra stun RNG draw or synthetic success is introduced. Finn's real
stun graph exercises this path before the opening moves to queued State35.

## Verification limits

`test_journey_effect_objectives.py` covers those original graphs, decimal
Tenacity restoration, later Expose damage/expiry, cross-target isolation,
bonus protection and chance-failure behavior. A seeded Mission Vao70% Daze
failure records one effect attempt while leaving Daze unapplied; it is never
reported as a successful debuff application. Wampa's grant retains permanent
protection and adds a separate bonus pool, rather than overwriting it.

`tools/verify_journey_persistent_native.py` checks the installed binary hash,
then executes isolated original numeric-amount/classifier routines with local
controlled structures. Including native RESISTANCE19 and the actual -9999
coefficient,140000 comparisons had zero differences. It does not access the
game process or prove whole-encounter/native trace parity.

Full encounter readiness and result submission remain disabled. Remaining
initialization, battle mechanics, records, transport and server-verified claim
integration are still required. No account energy, crystals or materials were
spent for these checks, and no new live quest-counter advancement is claimed.
