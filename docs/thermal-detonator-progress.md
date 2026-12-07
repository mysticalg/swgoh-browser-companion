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
