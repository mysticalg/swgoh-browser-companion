# Thermal Detonator quest implementation

The live quest is not yet supported. Ownership was confirmed for Greedo, Zam,
Dengar, Boushh and other relevant units, but the quest planner currently blocks
this effect rather than executing a complete native combat path.

Native QueryStat module13E53A0 reads the selected stat from each target at
13E5594 and records a per-target numeric result. The unavoidable100-percent
ATTACK_DAMAGE and ABILITY_POWER query effects are now connected to current
combat stats6/7 and effect context, including the original thermal graph
query_attackdamage_self_INSTANT and query_abilitypower_self_INSTANT. Other
query stat parameters and resistible variants remain guarded; chance failures
now return native zero-valued context. Two focused
regressions cover native definitions, numeric context and absent targets.

Remaining blockers include complete battle initialization, activation/charge
rules for other units, complete seeded combat decisions, automatic turn/death/
stage scheduling and server counter verification. The existing client-reported criteria shortcut has not
been enabled for Thermal Detonators. No account battle, resource spending,
synthetic result or live quest advancement was performed for this update.

## Percentage-damage arithmetic and critical-hit gate

ApplyToTargets13DA35F..13DA3C2 first calculates source damage, then replaces
that result when DAMAGE_HEALTH_PERCENTAGE is present. The replacement is
float32((context * contextMultiplier + multiplier) * int32(maxHealth)); the
conversion of maximum health to an integer precedes multiplication. The
ordinary branch instead multiplies source damage by (1 + context term).
This arithmetic is implemented in journey_damage.contextual_source_damage;
the existing restricted percentage-damage runtime now uses it. Scalar tests
and a runtime regression cover the truncation and replacement behavior.

The original call at13DA3E6 dispatches slot19 on the battle-type module,
get_AllowChanceMechanics, before ProcessCritChance13DAE10. An earlier audit
misidentified the integer19 as an effect-parameter enum; it is an interface
slot, and that interpretation is corrected here and in the runtime. With
chance mechanics disabled, no critical roll is consumed. Percentage damage itself does not skip critical-hit
processing: ProcessCritChance selects its chance stats by DamageType at
13DAE73. Zam's bomb has physical damageType2 even though its parameters also
contain ABILITY_POWER and DAMAGE_HEALTH_PERCENTAGE. Consequently it must not
be enabled by simply assuming all percentage effects are unmitigable/noncritical.
The runtime now accepts one source-stat parameter together with percentage
damage, applies physical/special critical and mitigation rules, and rejects
unimplemented incoming/outgoing MODIFY_DAMAGE state. No live quest progress
is claimed.

## Connected Zam ability components

All native tiers of Zam's detonator special and basic now pass graph validation.
Controlled execution of the unmodified special applies both temporary potency
modifiers, attempts the bomb against qualified enemies, and applies Speed Up.
The native handler detonates at the second target STARTOFTURN before expiring.
The unmodified basic's thermal_detonation damage tag triggers existing bombs
early, and its nested Scoundrel-count recovery grants Zam the expected turn
meter, overflow, RECENT_RECOVER_VALUE and intended/actual condition events.

Integrated regressions cover attempts on resisted enemies, temporary
potency used in native resistance calculations, explicit module bypasses,
two-turn detonation, critical/protection/mitigation, normal/boss/resistant
damage filters including overlapping filters, early basic detonation and
turn-meter recovery, full-meter overflow with zero actual gain, Speed Up
expiry, pre-damage reactions changing the same hit's critical chance, and
rollback when required decisions are absent. Unknown damage or
recovery modifiers, speed-recovery immunity and negative-recovery aggregates
remain guarded. Full passives/encounter execution is not inferred from these
isolated ability components.

Native critical and resistance configurations accept captured constants and
explicit recorded/test integer rolls. These are calculated outcomes, rather
than supplied success booleans; they still do not establish a complete battle
random stream. The native base prepares every target chance flag before
resistance/application, and even a 100-percent effect consumes a chance draw.
The explicit-outcome replay stages its nontrivial chance checks in that order;
it does not invent those missing native draws or claim seeded readiness.

Original-code comparisons passed 100,000 critical cases, 100,000 turn-meter
recovery cases, 4,000 resistance cases and 1,200 effect-chance cases with
controlled dependencies. See [critical verification](journey-critical-verification.md),
[recovery evidence](journey-speed-recovery.md), and [graph audit](thermal-graph-audit.md).
These are source/function comparisons, not a server-accepted quest completion.
The quest planner remains blocked and full_encounter_ready remains false until
the remaining battle path and live counter advancement are validated.

## Restricted random-state continuation

`replay_seeded_effect_checkpoint` now resumes one module from an explicitly
captured internal48-bit random state after ability selection/evasion and an
explicit native qualified-target checkpoint. It consumes chance draws at100%
as well as chance failures, computes resistance and critical rolls from the
same stream, and commits state atomically. Failed modules roll back RNG,
stats, counters and trace. Query/recovery/damage failures return numeric zero;
damage success returns final floating damage, including damage absorbed by
protection (not HP loss), matching native13DA925..13DA974.

Checkpoint regressions cover these paths and prevent missing inputs,
unknown target priorities, evasion exclusions and unconfigured triggered child
work from being silently bypassed. The generic native-roll dispatch remains
guarded; dedicated configured character ability/lifecycle paths now connect
the admitted prepasses and triggered children. Each top-level ability module consumes
an earlier next(32) selection draw, and Zam's bomb handler also participates
in physical evasion. Chance flags are prepared before a separate target sort
by native SquadPositionPriority (Proto UnitDef field79). The existing whole
ability observed-decision replay is retained as an explicitly limited test
path. See [draw-order plan](journey-random-stream-plan.md) and
[damage RNG evidence](journey-damage-rng.md). No live battle was entered.

## Native target order and evasion prepass leaves

Captured battle definitions now preserve signed squadPositionPriority, and the
version-matched public catalogue carries the actual field for all2933 units.
The combat adapter retains unknown priority for legacy definitions without it.
After chance rolls, checkpoint replay now uses the native <=16-target sort,
including its three-target tie reversal. Original native sorting/comparator
execution matched21,093 cases,16,567 with ties. Larger lists remain guarded.

The separate evasion helper implements ordered module-selection next(32)
draws, physical/special chance and bypasses, all-three-apply-type evaluation,
pre/post callbacks and per-type evasion caches. The original complete
CheckTargetEvasion body matched6,000 controlled cases, including3,649 without
a draw. The configured character ability path now derives admitted qualification
from actual native module-side pools and connects synchronous runtime callbacks.
The full original RollTargetEvasion phase/cache verifier additionally matched
20,000 controlled cases and51,428 ordered draws. Open counter windows, lethal
death continuation, selected-ally targets, immunity/removal and other unsupported
paths stay guarded. See [seeded ability continuation](journey-seeded-abilities.md),
[target-order evidence](journey-effect-order.md) and [evasion evidence](journey-evasion.md).

Triggered damage routing is corrected: the holder is the child owner and the
original applier remains Creator. Without explicit override flags, Zam's
detonation uses holder source/stat-attacker values. Each child consumes its
own selection draw and then directly enters the base effect path, without a
new ability evasion pass. Source/critical-reaction/recent-damage/received-critical
ordering now follows the original call sites. This still does not establish
automatic full battle execution or a live quest clear.
