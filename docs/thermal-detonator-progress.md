# Thermal Detonator quest implementation

The live quest is not yet supported. Ownership was confirmed for Greedo, Zam,
Dengar, Boushh and other relevant units, but the quest planner currently blocks
this effect rather than executing a complete native combat path.

Native QueryStat module13E53A0 reads the selected stat from each target at
13E5594 and records a per-target numeric result. The unavoidable100-percent
ATTACK_DAMAGE and ABILITY_POWER query effects are now connected to current
combat stats6/7 and effect context, including the original thermal graph
query_attackdamage_self_INSTANT and query_abilitypower_self_INSTANT. Other
query parameters and chance/resistance variants remain guarded. Two focused
regressions cover native definitions, numeric context and absent targets.

Remaining blockers include activation/charge rules, thermal potency modifiers,
detonation lifecycle and damage branches, complete combat decisions and server
counter verification. The existing client-reported criteria shortcut has not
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

The original call at13DA3E6 tests EffectParamEnum19 SUPPRESS_VISUALS before
ProcessCritChance13DAE10. Percentage damage itself does not skip critical-hit
processing: ProcessCritChance selects its chance stats by DamageType at
13DAE73. Zam's bomb has physical damageType2 even though its parameters also
contain ABILITY_POWER and DAMAGE_HEALTH_PERCENTAGE. Consequently it must not
be enabled by simply removing the mixed-source guard or assuming all
percentage effects are unmitigable/noncritical. That guard remains in place
pending the complete native damage path. No live quest progress is claimed.
