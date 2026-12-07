# Quest-battle recovery and context integration

These are native combat components, not a completed encounter executor. They
do not send battle outcomes or establish any live quest-counter increase.

Source: installed build 0.41.1 GameAssembly.dll, SHA-256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.

## Healing and cooldowns

The runtime now connects the existing native recovery formula to the real
effect-result context for health/protection healing. QueryStatModule13E53A0
queries the current stat as a float; maximum-health queries preserve the
fraction rather than truncating it. Only the subsequent recovery module's
maximum-stat term truncates to int32. MAX_SHIELD is explicitly mapped from
native stat25 to protocol28, never cast directly between enums.

Tests use the unmodified Consular maximum-health query and group-heal effect:
each ally receives 25% of the caster's queried maximum, with actual healing
statistics and callbacks. The complete Consular ability still has other
unimplemented branches. Contextual healing requires the configured native
healing callbacks; the older simplified path is rejected transactionally.

Cooldown recovery13E7407..13E7956 visits specials then uniques tagged
`uniqueability_cooldown`, optionally filters affected tags, rounds away from
zero, clamps against each ability's actual maximum and returns actual counter
changes. Zam's original contract reset is tested independently. Cooldown
battle-record serialization remains unimplemented; this is not full contract
or battle support. Unknown recovery modifiers are rejected.

## Result context and evasion modifiers

Native metadata confirms DODGE_PERCENT_ADDITIVE=26,
DEFLECTION_PERCENT_ADDITIVE=27 and SHIELD_PENETRATION=34. The explicit protocol
counterparts are19,20,29. These modifiers now flow through the existing native
stat calculator and persistent-effect lifetime handling.

AggregateContextualValues13E0339..13E03DD sums selected result dictionaries
by controller identity, rounding each addition to float32.
ApplyToValidTargets13DE638..13DE741 removes candidates absent from that result
or whose value compares equal to zero through CB0ED0. That comparison is
absolute `abs(float32(value)) < float32(1e-6)`, not relative Mathf.Approximately.
CONTEXTUAL_FILTER is now admitted for numeric stat modifiers and intersects
ordinary target qualification. It does not alter the earlier evasion prepass.
The same zero comparison applies to CONTEXTUAL_EXECUTE at13DE2C0..13DE2FC;
CONTEXTUAL_SKIP uses the separate positive test at13DE271..13DE290.

The unmodified Zam special02 graph now executes in a seeded offline test,
including physical Evasion Down and its context-filtered special counterpart.
Tests also cover negative contexts, the exact zero threshold, cancellation
between selected context values, and the original one-move shield-penetration
effect's expiration. No missing mechanics are skipped to admit the graph.

## Unavoidable chance dispel

DispellModule13DBE6F..13DBE8C checks the prepared failed-chance set and stores
zero at13DC0DC..13DC10F on failure. The unavoidable branch bypasses resistance
at13DBE9F..13DBEA3. It is now admitted with a non-100% definition chance using
the existing native random stream. Zam's original 25% dispel effect is tested
with passed/failed draws. Single-tag, integral quota and cross-type ordering
guards remain. Full Zam contract initialization still rejects unsupported
condition74 rather than pretending it has executed.

## Ability Block

The native CURSE family1 is protocol effect4. It now uses the persistent
application, chance/resistance and expiration machinery; the source-backed
NPC eligibility adapter already excludes ordinary specials while this family
is active (see journey-npc-moves.md). Direct runtime special execution now
enforces the same restriction, without consuming actions, cooldowns or RNG.
Basic attacks remain available. Ultimate activation remains unsupported.

Four component tests use Guardian's unmodified Ability Block effect with an
explicit observed/test critical marker, not an invented critical outcome.
They verify marker qualification, end-of-turn expiration, rejection of a
blocked special and a permitted basic attack. Guardian's complete move still
rejects its unsupported inline/application-enabled armor buff. Its triggered
critical-marker path is also not admitted by the seeded execution pipeline.
These tests do not establish a complete Guardian move or account progress.

## Account evidence

The earlier bounded capture used6 normal energy and0 crystals, then retreated.
It retained actual inputs; it executed no abilities and claimed no reward.
The new internal cached-input inspector performs no battle entry, refill or
purchase. It reports graph admission separately from execution verification
and preserves the original entry inventory for future captures. Older cached
inputs without that inventory are explicitly labelled as using current
inventory. Full automatic battles and100/100 account completion remain
unverified and unavailable until the remaining mechanics and driver are wired.
