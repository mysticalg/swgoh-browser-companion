# Smart Arena, Coliseum and Era progression repair

## Coliseum triggered targets

The native selected-target semantics documented in `journey-triggered-effects.md`
apply to triggered children too: selectors read the affected holder's retained
enemy/ally target, not a guessed parent target or the trigger's associate.
`journey_combat` now admits those selectors only when that exact stored target
state is available and side-valid. Unknown or unbound state still stops before
RNG is consumed. Known null remains distinct from unknown, and module selection
retains its one native signed RNG draw even when no targets survive filtering.

An archived encounter that previously stopped at the selected-target guard
completes locally with this correction. A live free tier-six encounter then
saved a positive 130,397-point score, independently verified on the native
leaderboard and final account snapshot, with zero crystals spent. This does
not authorize replaying an unconfirmed entry or inventing a score.

## Native Arena attempts and cooldowns

Native daily-cap status FeatureIds `PVPSQUAD` and `PVPFLEET` differ from the
`PVP_*_DAILY_BATTLE_CAP` definition IDs. An observed expired expiring record
contributes zero uses to the current period; a missing or contradictory record
does not create five free attempts. Legacy energy pools remain a fallback only
when no contradictory native evidence is present.

Native `CooldownStatus` uses field 1 for the same FeatureId and field 2 for its
deadline. Arena and Fleet dailies check it before entry. After a confirmed win,
Arena reads the existing receipt-backed Smart projection before considering
another attempt. A native cooldown produces a waiting row with its deadline,
without a second BattleStart, paid reset or blocking sleep. Standalone runs
refresh their account view. Unknown/duplicate timers fail closed.

This addresses the observed sequence of a saved Fleet rank/quest improvement
followed immediately by a cooldown rejection (code 40), which had invalidated
the Smart projection and incorrectly left the account needing attention.
Other uncertain failures still require the existing reconciliation path.

Read-only event prechecks can outlast the thirty-second initial-snapshot
handoff, especially across a concurrent alt batch. An aged but unchanged
handoff now takes one new native account read and rechecks both account
identities before Smart starts. A changed snapshot or active mutation owner
cannot use this path. The extra initial read is reported as
`initialRenewalSnapshots`; ordinary runs retain their original read count.

## Survivor feats

The existing requested Conquest client-result route previously omitted final
owned-party survivor lists for named-unit survival feats. Its explicit
three-star reports now include the exact admitted owned unit IDs in native
BattleState fields 6 and 7, plus the route's normal squad criteria. This is
client-reported outcome transport, not a native turn-by-turn simulation.
Only saved counters/claim transitions prove progress. A live bounded check
claimed the Cad Bane/Aurra Sing survival feat and its three bonus keycards
with one free-energy battle and zero crystals.

Only named-unit survival quarantine stamps change for the new report version.
Unrelated failed routes, including Blind, keep their existing guards.

## Owned Era units and current shipments

Smart upgrades Moroff first, then other released owned Era units through the
existing validated upgrade/receipt owner. It uses dedicated Era upgrade
currency and exact owned modules. Native rarity/release gates and shared
loaned levels remain authoritative. The existing Overcharge stage claims new
milestones and allocates available points to owned and loaned units.

Current unpaid shipments can supply missing next-level Era modules with
Episode/Era currency, then needed below-seven-star shards and blueprints with
Arena, Cantina, Episode or Era currency. Low-credit Arena bundles and low
ship-material Cantina bundles keep priority. No crystal refresh, speculative
module stockpile or random mod purchase is added. Exact receipts and the final
native snapshot confirm spending and progression.
