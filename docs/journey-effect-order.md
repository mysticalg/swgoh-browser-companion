# Effect application priority and ties

The battle input adapter now preserves Proto UnitDef field79,
`squad_position_priority`, as definitions[*].squadPositionPriority. It is a
signed int32 with native protobuf default0. A missing returned definition, or
a manually built state without this field, is still unknown; do not replace
those missing inputs with slot/creation order or assume default0.

The original base effect module prepares chance-failure flags in qualified
target order at13DEBAC..13DECC7. It then calls List.Sort at13DEDCA, before
the concrete effect processes targets. Keep these two orders separate.

The source path is List.Sort37995D0 -> ArraySort36DED90 -> generic entry1D5DF0
-> IntroSort36DF0A0. Comparator13E0C20 compares the signed priority from
UnitDefinitionDO field170 in ascending order. It does not compare cell index,
controller creation index or unit-instance ID.

`journey_effect_order.sort_targets(targets, priorities)` implements the
verified original small-list branches:

- Counts0/1 do not query a comparator.
- Count2 swaps only if the first priority is greater.
- Count3 runs SwapIfGreater(0,1), then(0,2), then(1,2).
- Counts4..16 use insertion sort, shifting only when comparison is negative.
- Counts17 and higher remain guarded; larger partition/heapsort behavior has
  not been implemented or verified here.

The three-target network can indirectly reverse equal-priority targets:
input[1a,1b,0c] becomes[0c,1b,1a]. A universally stable Python sort is therefore
incorrect even though the insertion branch for4..16 preserves ties.

`python tools/verify_journey_effect_order_native.py --cases 20000` compared
21,093 cases against original copied IntroSort, SwapIfGreater and the actual
SquadPositionPriority comparator. This includes exhaustive combinations of
priorities[-1,0,1] for target counts0..6, plus20,000 randomized lists of lengths
0..16 with duplicate priorities and signed int32 extremes. All orders matched;
16,567 cases contained ties. Native code is hash-checked against build0.41.1,
SHA256be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6.

The verifier uses initialized local metadata and fixture unit/definition
objects. It opens no game process and makes no account calls. It checks sort
and comparator behavior, not target qualification, original pre-chance target
order, seeded top-level ability execution or live quest-counter advancement.
