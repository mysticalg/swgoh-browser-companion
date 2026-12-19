# Native stat target conditions

Preferred targeting and ability-effect qualification now share native range
parsing and evaluation for current HP, health percentage, raw turn meter and
current unit stats. Empty range lists perform no stat queries.

## Source and precedence

StatValueRangeDO.Factory106F8B7..106F95C selects a recognized battle-state query
before translating the unit-stat field. Protocol battleStat2/3/4 selects current
HP / health percentage / raw speed fill. Only undefined battleStat1 uses the
protocol UnitStat field, IDs1..62. Protocol stat1 means MAX_HEALTH. The model's
query API uses protocol IDs; native enum ordinals must not be passed to it.
Unknown unit enums are guarded instead of adopting the native diagnostic fallback.

GetStatValue1C3F189..1C3F1C0 clamps integer current HP to nonnegative raw HP and
the native float-to-int maximum, then converts to float32.1C3F175 uses the
existing Decimal health-percentage model.1C3F162 reads raw float speed fill208;
this is not a percentage. Range bounds retain signed32 encoding, four successive
double divisions by10, float32 conversion and explicit inclusive/exclusive ends.
Multiple ranges all have to pass. Nonfinite values and unknown query enums remain guarded. The following
percentage increment completes the five defined battle-state query kinds.

## Checks and limits

Nine focused checks exercise native Dark Trooper one-HP query execution, Wat
Tambor's actual turn-meter handler qualification, current attack after executing
Anakin's Offense Up, factory precedence, raw HP caps, protocol stat identity,
AND/boundary behavior and malformed input guards. Wat qualification is not proof
of executing its bonus turn. Dark Trooper's query is not its complete passive.

These are offline component and original-graph checks. They do not establish a
live quest-counter increase, complete encounter parity or a safe finish record.
Full encounter readiness and result submission remain false. No account resources
were spent while implementing or testing this increment.

## Total protection and turn-meter percentage

Protocol battleStat5 now uses raw speed fill208 divided by the verified build's
UnitSpeedFillMax1000, then multiplied by100, with float32 rounding at each step.
Overflow20C is separate and is not added. Overfull values are not clamped.
GetStatValue1C3F0DB..1C3F161 has the same arithmetic as CurrentSpeedFillPercent1C3E150.

Protocol battleStat6 calls CurrentShieldPercent1C3DE20, not permanent-protection
percentage. The first signed32 sum of modified max protection and maximum bonus
pools gates the query. A positive gate reads nonnegative permanent balance plus
current bonus balance, caps the signed32 sum by a second maximum query, then
divides by a third maximum query and multiplies by100. Stat conversion uses
CVTTSS2SI and signed32 overflow. The model only admits actual generated bonus
pools whose tracker belongs to the executed persistent state.

The expanded twelve-check suite qualifies the original below25%-turn-meter
query, executes Wampa's original bonus-protection ability, and qualifies the
original need-protection AI marker before and after that grant.50% is excluded
by its strict below50% predicate. The full passive/AI ability is not inferred.
The installed catalogue contains54 turn-meter-percentage and80 protection-
percentage predicate rows (including tier/definition variants, not134 distinct
fully executable abilities).

The isolated native harness now compares the original total-protection-
percentage routine on10000 cases, alongside10000 survivability/shield and10000
range-comparator cases, with zero differences. Stat and bonus-sum callees use
explicit local hooks; no running game process is accessed. This comparison
covers total-protection percentage, not independent native HP-percent arithmetic
or whole encounter parity. Full encounter/result submission guards remain false.
