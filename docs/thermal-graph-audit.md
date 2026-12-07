# Thermal Detonator native graph audit

This audit concerns the original ability catalogue and native build 0.41.1.
It does not establish automatic encounter execution or a live quest clear.
No account action was performed for the audit.

## Application and attempt counts

`specialability_zamwesell01` has seven upgrade tiers, in addition to its
unupgraded definition. Its graph queries current physical damage, applies a
temporary potency modifier, queries special damage, applies another temporary
potency modifier, applies the bomb handler, and then applies Speed Up.
The two potency modifiers use ACCURACY, UNRESISTABLE, and a context multiplier
of 2/10000. Their separate stacking-line names allow both contributions.
They expire on PERFORMMOVE, DEATH, or ENDOFROUND.

Bomb handlers are APPLY_EFFECT (protocol type9), applyType2 and chance100.
Their FORCE_DEBUFF markers have `bomb_debuff`, `featcounter_bomb_debuff`, and
`countable_special_debuff` descriptive tags. Targets are all living, deployed
opponents. The native base effect execution metric counts qualified targets
before chance/resistance outcomes; it is an attempt metric, distinct from
successful persistent-effect additions. The local Criteria.effect hook follows
that distinction. It must not be replaced with a fabricated quest count or
submitted as a complete encounter record by itself.

Zam's trailing Speed Up is MODIFY_STAT/SPEED; BASE chance40, with tiered
upgrades. Missing SPEED support therefore blocks the complete ability even
when the bomb marker itself can execute. Stat5 has no core/mastery dependency
in the currently restricted persistent-stat query implementation.

## Trigger and expiry

Zam's BASE bomb triggers at the victim's second STARTOFTURN (protocol25), or on
PRERECEIVEDAMAGE (48) with tag `thermal_detonation`. Greedo's BASE uses the
first STARTOFTURN. These are alternative trigger conditions, not a conjunction.
The bomb expires on the same STARTOFTURN count or `thermal_detonation` event,
or on DEATH21/ENDOFENCOUNTER24. Native condition initialization registers the
trigger tracker before the expiry tracker, so equal-priority evaluation must
execute the detonation before removing its marker.

The persistent owner is the victim. Child SELF targets refer to that victim.
The earlier audit's assumption that the original applier always remains the
child damage source was incorrect: the native triggered-child path passes the
holder as owner. Creator preserves the original applier separately; only
SOURCE_OVERRIDE_CREATOR/STAT_OVERRIDE_CREATOR redirect the corresponding
source/stat attacker. The unflagged Thermal Detonator children therefore use
their holder. See journey-triggered-effects.md for the exact original routing.
These damage references have no CONDITIONAL_FILTER, so ordinary STARTOFTURN
needs no directed-event associate. Their context multiplier is zero; no prior
application context needs to be invented for these damage coefficients.

## Damage branches and native arithmetic

Each BASE handler has three child references. Ordinary targets exclude
`role_raidboss` and active tag `percent_health_resistant`; raid bosses match
the first category; resistant targets match the active tag. Do not merge or
assume these predicates are mutually exclusive beyond their actual filters.
The BASE coefficients are 1500, 3, and 30 respectively (scaled by10000).

Greedo's ordinary branch has DAMAGE_HEALTH_PERCENTAGE alone. Zam's ordinary
branch and both units' raid/resistant branches include ABILITY_POWER as well.
All these BASE effects have physical damageType2, applyType1,
NO_COUNTER_ATTACK and NO_HEALTH_STEAL.

Native ApplyToTargets13DA35F..13DA3C2 replaces the ProcessSourceDamage result
when the percentage flag is present. Therefore the extra ABILITY_POWER flag
does not change the final percentage base into special damage. The percentage
coefficient includes contextual contribution and multiplies integer-truncated
target maximum health. Physical critical and mitigation processing still follow.
ProcessCritChance13DAE10 selects its stats using DamageType, not the source-stat
parameter. The battle-type module's AllowChanceMechanics setting gates its
call (interface slot19, not the effect-parameter enum19). The percentage flag
alone does not skip it.

ApplyToTargets13DA487 calls
BattleUnitController.GetModifyEffectAmount1C530F0 with internal effect type28
MODIFY_DAMAGE, the defender, source effect, and recovery type255. That wrapper
queries OUTGOING46 and INCOMING45 via the persistent controller's1AF0670,
then returns max(0,(1+outgoing)*(1+incoming)). Unsupported active damage
modifiers must remain guarded until their aggregation/target rules execute.

## Outstanding execution scope

Component graph replay with supplied chance, resistance and critical decisions
can validate application, ticking, detonation and local attempt counters. It
does not supply verified native RNG draw order, all opening passives, immunity
rules, target selection, automatic turns/stages, death completion, full battle
stat serialization or server acceptance. Those remain separate requirements
before the planner can claim this quest is automatically completable.

Greedo's ability-level CHANCE50 trigger is another source investigation:
AbilityContext.IsAbilityReady1717130 checks ultimate charge or cooldown and
does not read AbilityDO.Triggers. Getter104D040 reads definition field98, but
no direct call sites were found in executable sections, suggesting inlining.
Do not interpret this field as an unconditional 50-percent chance-to-cast
without locating its actual consumer. Zam has no such ability-level trigger.

Private audit evidence is retained outside the repository under work/analysis,
including the original addressed assemblies, protocol/internal enum signatures,
damage disassembly, and the installed GameAssembly source. Account snapshots
and raw proprietary disassembly are not included in this document.

## Chance and resistance scheduling

Native base ApplyToValidTargets13DDF80 builds a chance-failure dictionary for
all qualified targets at13DEBAC..13DECC7, records attempt metrics at13DF028,
then enters the concrete ApplyToTargets module at13DF08E. Each target consumes
FailedChanceRoll13DF480 before any target reaches the persistent module's
resistance/application path. That complete94-byte method always draws
nextInt(100), including effect chance0 and100, and fails on roll>=chance.
SINGLE_CHANCE_ROLL instead draws once earlier at13DE331; a global failure
short-circuits the operation and per-target chance flags are false on success.
Zam's bomb handler has no SINGLE_CHANCE_ROLL parameter.

CanBeApplied13DF520 filters immunity via13DF747 before targeting evaluation;
immune units are not qualified attempt targets. The persistent module13E2200
then visits the surviving target list. At13E25D7 it tests the stored chance
failure flag and skips failed targets. Passed targets reach resistance at
13E2627; application and resulting callbacks follow before the next target's
resistance draw. Interleaving a target's chance and resistance draw before
drawing the next target's chance changes the native random stream.

Module ProcessResistance13E07D0 and its inlined persistent-module equivalent
return without a resistance draw for persistent buffs or UNRESISTABLE.
Unit.ProcessResistance1C4F0D0 additionally bypasses resistance if the battle
type's AllowChanceMechanics is false, or if the attacker belongs to the
target module's actual AllyUnits plus AllyReinforcements. These are interface
slots19,8,13 respectively, checked from metadata method order. An ownership
or abstract side label is not proof of that module-list membership.

For the remaining target, native queries tenacity/internal19/protocol18 on
the target and potency/internal18/protocol17 on the attacker. Arithmetic is
float32 in this order:

1. Clamp `(targetLevel-attackerLevel)*perLevel` between levelMin and levelMax.
2. Compute `max(0, tenacity-potency+levelTerm)`.
3. Add baseResistChance, with no final upper cap.
4. Draw nextInt(100); resist if float32(chance*100)>roll.

The validated running-client constants were base0.15000000596046448,
levelMin0, levelMax0.30000001192092896, perLevel0.05000000074505806, from
GameConstants offsets23DC/2544/2540/2548. These inputs are native query values,
not displayed percentages. Because float32(.15)*100 is slightly greater than
15, native roll15 also resists at this base value; do not round the comparison
to displayed integer percentages.

`journey_resistance.py` exposes these calculations and explicit-stream draws.
Five regression tests cover arithmetic, stat mapping, bypass consumption,
extreme effect chances and the float boundary.
`tools/verify_journey_resistance_native.py` executes the original source-checked
resistance arithmetic/RNG instruction fragment and complete FailedChanceRoll
method in isolated local buffers:4000 resistance cases and1200 chance cases
matched results and final random seeds with zero mismatches. The verifier does
not exercise early resistance bypasses, original target/module callbacks, the
entire graph random stream, a complete encounter, or a live quest counter.
