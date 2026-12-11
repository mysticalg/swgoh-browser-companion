# Survivability-selected ability effects

Seeded character effects using protocol selectors7/8 now use the same native
qualification/reduction as preferred targeting. They retain their own module
instance roll, filter immunity before selection and reuse the roll over the
actual execution candidates. Lowest/highest means current clamped HP plus current
permanent/bonus protection. It does not mean the lowest/highest HP percentage.
Extrema ties use the native signed-remainder choice already implemented.

The health-percentage predicate uses protocol battleStat3 (HEALTH_PERCENT).
The native factory106F8B7 checks a recognized battle-state query before the
unit-stat field. Protocol stat1 is MAX_HEALTH, not UNDEFINED; its value is
ignored when the battle query is recognized. The runtime's separate internal
unit-stat branch does not reverse that factory precedence.
GetStatValue1C3F175 routes HEALTH_PERCENT to CurrentHPPercent1C3D990. The
implementation reuses its existing Decimal-based percentage model and two max-HP
queries, not a replacement float32 ratio or an invented positive denominator.

StatValueRangeDO.Factory106F9B0..106F9D3 converts signed32 bounds by repeated
DOUBLE division by10, then CVTSD2SS, using captured build0.41.1 DecimalScale4.
IsWithinRange106F7D0..106F829 applies the explicit min/max inclusivity flags.
All ranges must pass before the survivability reduction. The later
`journey-stat-target-ranges.md` increment adds raw HP, raw turn meter and unit-stat
queries. Malformed encodings and missing native maximum-health state remain guarded.

## Original graphs and evidence

The onboarding `specialability_onboarding_heallowest30pct_butself` base graph now
heals the lowest combined-survivability eligible ally by30% max HP. A unit with
less HP but enough protection is correctly passed over for a less protected ally.
Visas Marr's original basic graph tier6 heals a damaged lowest-survivability ally
by25% max HP only after its original selected-enemy query matches `profession_sith`.
The original health<100% predicate excludes both full and overfull allies. The
player objective provider executes this actual graph for a healing objective.
Dengar's original highest-survivability contract assistance marker also executes
as a seeded triggered child, with current protection affecting the chosen enemy.

Seven focused checks cover those graphs, exact inclusive/exclusive boundaries,
query validation, source metadata, no-Sith gating, trigger roll count,
and read-only planning followed by actual local healing/counter changes.
The later `journey-previous-effect-targets.md` increment connects Holdo's basic
through its PREVIOUS selector. Fleet-only abilities remain outside the character
execution path. No full ability support
is inferred just from admitting a targeting primitive.

`verify_journey_survivability_native.py` now also executes the unmodified original
IsWithinRange body in the tool's own process against10000 ranges/percentage inputs,
with zero differences. The percentage input is supplied by the model: this is
comparison of the original range comparator, not independent native percentage
computation. Its existing10000 survivability/shield comparisons also still pass.
The installed binary hash is checked and no game process is read or modified.

These are offline native components/graphs, not a saved live quest increment.
Full encounter readiness and result submission remain false; no account resources
were consumed. Unsupported initialization/mechanics/records still need work.
