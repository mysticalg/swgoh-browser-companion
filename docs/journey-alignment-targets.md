# Native force-alignment targeting

Native alignment filters are now retained and applied by preferred targeting,
seeded effect qualification and ordinary effect predicates. A list is an OR over
actual alignment values: protocol NEUTRAL1/LIGHT2/DARK3 maps to native
NEUTRAL0/LIGHT1/DARK2. Alignment is independent of player/opponent side, category
names, faction, unit role and portrait. Empty alignment criteria do not require or
invent an alignment value; a filtered rule stops if required metadata is absent.

## Definition provenance

The public ability-catalogue compiler now retains `forceAlignment` for all2933
unit definitions from the version-matched units table, rejecting missing/invalid
values rather than defaulting them. The existing public source hashes and data
version are retained. The catalogue contains1603 Light,1323 Dark and7 Neutral
unit definitions, including rarity/event variants; these are definitions, not
account roster totals.

UnitDef protobuf field13 is now retained by `journey_state.adapt`. The schema's
explicit default is protocol NEUTRAL1 when the field is omitted from a provided
UnitDef. This differs from uncaptured controller metadata: the runtime's optional
`force_alignment` remains None when no definition value is available. The live-
input adapter converts actual public/event definition values and retains native
alignment in both the controller and native-input provenance record. Invalid
provided enum values stop construction.

ForceAlignmentEnumHelper.Translate1BCDBE0 maps known protocol2 to native1,
protocol3 to native2 and protocol1 to native0. The reverse1BCDC00 maps native0/1/2
to protocol1/2/3. The original translator has a neutral fallback for unknown enums;
this model deliberately refuses unsupported values instead of asserting that an
unknown definition is neutral.

CanBeApplied105A1E6..105A231 checks the converted filter against the unit definition's
native force-alignment byte120. The evaluator applies that membership before
survivability reduction. Ordinary effect qualification now applies the same
explicit alignment predicate, retaining its other native side/category filters.

## Connected original ability and checks

Royal Guard's original special graph tier0 now executes its alignment-filtered
Defense Up components on the Dark Side ally, with real armor/suppression stat
changes and installed buff tags; the supplied Light Side allies are excluded.
Its separate self-Taunt is still governed by that original root's own conditions,
not incorrectly filtered by the Defense Up root. The local Defense Up attempt
counter increases once. The player objective provider selects/executes this graph
for its actual native `featcounter_armor_buff` objective.

Nine focused checks cover source catalogue values, conversion validation, protobuf
field/default decoding, native-input retention, union membership before reduction,
category-vs-alignment distinction, missing-metadata rollback, the original special
and its objective provider. No account action or live quest increment is implied.

The isolated native module/getter harness now executes both unmodified alignment
translators on all six valid forward/reverse cases, with zero differences. It also
continues to pass10000 module-selection and256 target-limit checks. The installed
binary hash is checked; all structures/code run in the tool's own process. There
is no game-process access, remote request or whole-filter parity claim.

Other unsupported mechanics remain guarded, including unverified summoning,
full encounter initialization and result submission. Full encounter readiness is
false, no account counters were submitted/verified, and no resources were spent.
