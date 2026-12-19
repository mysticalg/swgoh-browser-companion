# Native ability cooldown queries

The offline battle runtime now executes protocol effect type 25 QUERY_COOLDOWN
(internal enum 24), including the existing context-execute/context-skip gates,
shared target qualification and per-target chance envelope. Its result remains
in the effect context for subsequent native modules; it does not change counters
or manufacture an ability use, buff, debuff, kill or victory.

## Original behavior

Build 0.41.1 GameAssembly SHA256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`:

- Query module ApplyToTargets 0x13E3FB0..0x13E4516 initializes a per-target zero,
  iterates EffectedTags and calls GetAbilityCooldownByDescriptiveTag. Failed
  chance targets receive zero. Each returned signed integer is converted to
  single precision and added to the retained per-target result in tag order.
- GetAbilityCooldownByDescriptiveTag 0x1C52A00..0x1C52E13 enumerates the actual
  special contexts (controller +0x100), then all unique contexts (+0x110).
  It matches AbilityDefinition.DescriptiveTags and accumulates raw context
  cooldown counters (+0x14) as signed32 integers. Basic, leader, ultimate and
  separate granted-context lists are not enumerated by this function.
- Unlike recovery, the query does not restrict uniques to the
  `uniqueability_cooldown` tag. Speed-based counters remain raw counters, not
  normalized percentages. No clamp to a cooldown maximum occurs here.
- Repeated affected tags contribute repeatedly. The affected tag's exclusion
  flag is not passed to the string lookup. Integer wrap occurs within each
  tag's sum before float32 conversion; float32 accumulation preserves tag order.

All 23 pinned query leaf definitions pass runtime validation. This includes
SLKR/Hux, Sith Eternal Emperor, raid enrage and Journey scripted ability checks.
That leaf coverage does not establish support for every parent graph or encounter.

## Verification and practical scope

Twelve focused tests cover matching contexts, signed wrap, float32 order,
no-match/empty queries, contextual skips, chance failure, raw speed counters,
read-only behavior, unsupported inputs and rollback. Tests execute original SLKR
query definitions and the original Ki-Adi-Mundi stance-change special together
with the complete original hidden stance-change unique. The native perform-move
handler queries cooldown 2 and writes `stance_change_ability_cooldown=2` without
changing the query's counters. Actors, RNG streams and battle setup are controlled
offline inputs; this is not a live account encounter.

`tools/verify_journey_cooldown_queries_native.py --cases 20000` reported zero
mismatches for original signed32 addition and per-tag integer-to-single
accumulation instructions copied into isolated executable memory. Enumeration
and string/tag matching are source-audited and unit tested, not executed as the
original full lookup method by that verifier. It never accesses the running game.

A related 190-test run passed. No account resources were spent or wins submitted.
`full_encounter_ready` stays false. Native next-wave loading, remaining mechanics,
current-client frame/renderer evidence and transport admission remain separate
requirements before full automatic Journey completion can be claimed.
