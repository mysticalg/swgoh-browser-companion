# Native co-reported buff tags

`gac_buff_counter_tags` provides static native ability/tier evidence. It does not
execute combat, manufacture a count, or assert which tags a server achievement
aggregates. Current frozen unused roster, active basic/special selection,
conditions, selected target roles, and qualified target counts remain owned by
the combat caller. Only saved server quest state confirms progress.

The generator covers every provider in the existing Shield/Retribution effect
catalogue, binds exact native unit/ability/skill ownership, and follows possible
effect references, exact effect-ID parameters, summon/definition references and
cycles at each native ability tier. For each requested counter, it intersects
the descriptive tags on **every matching reachable grant** at that tier. It
never unions alternative grants or sums branch counts. A returned common tag is
therefore co-reported whenever that tier actually contributes this counter.
It is not a promise any guarded grant ran.

The full source demonstrates why a global alias is invalid: some Protection Up
grants carry `special_shield_buff` instead of `shield_buff`, and some Retribution
grants carry `special_retribution` or `special_retribution_buff` instead of
`retribution`. Provider/tier intersections preserve these distinctions.

The admitted Ezra Bridger ability at native tier2 directly references
`specialability_ezrabridgers302_shield_BASE`, carrying `shield_buff`,
`featcounter_shield_buff`, `shield_buff_20pct`, `clearable_buff`, `countable_buff`
and `buff`. Its contextual Tank-ally check and marked-unit targeting remain
explicit in the evidence; this module does not infer those conditions passed.

`DATA` maps requested counters to provider records. `tags_for(provider, tier)`
returns exact common tags. `eligible(provider, frozen_unit)` requires the exact
unit's locked skill and a supported integer native tier. `resolve(counter,
ability, frozen_unit)` returns a small admitted record with tags or `None`.
Hidden abilities lacking a directly owned native player skill remain visible in
the catalogue but cannot pass this admission check. Source hashes and the exact
shared native version are exposed by `PROVENANCE`.

See [execution-derived counter semantics](journey-criteria.md) for the native
all-descriptive-tag tracker. These static witnesses do not establish turn
simulation, a native victory, a completed attack, or saved quest advancement.
