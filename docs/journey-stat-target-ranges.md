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
Multiple ranges all have to pass. Nonfinite values and unsupported speed/shield
percentage queries remain guarded.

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
