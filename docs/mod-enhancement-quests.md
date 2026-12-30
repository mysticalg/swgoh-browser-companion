# Owned-credit mod enhancement quests

Smart Complete and Complete All Quests run `questmodlevels.run` when upgrades
are enabled. General farming can remain disabled. Native descriptions admitted:
`Upgrade 30 Mods`, `Upgrade a Mod N times`, `Level up Mods N times`, including
headline/child lessons without duplicate execution. Claimed, ready, pass-gated,
shard-gated and otherwise blocked lessons are excluded. Accounts below level 50
or with no active lesson/credit allowance make no metadata or upgrade calls.

Useful owned five/six-dot mods with verified positive speed are selected. The
runner never consumes other mods, changes ownership, equips/removes builds, or
buys materials/energy. The selection uses known stats, not a claim of unrevealed
potential. Existing slicing credit reserves and the shared remaining upgrade
allowance are honored by both orchestrators.

The native five-dot A→six-dot E lesson and counted six-dot lessons can also
prepare a suitable owned five-dot A mod to level 15. This requires an unequipped
mod or a gear-12+ owner, all promotion materials already owned, and enough credits
for both the complete enhancement and the subsequent native promotion. Preparation
never reports the promotion quest complete. If this preflight fails, nothing is
spent. This preparation branch is fixture-verified; Wonky's current inventory did
not produce an eligible candidate, so its live check correctly spent zero.

Native `StatModRpc.LevelMod`: instance ID in field 1, telemetry session in field
3, XP-increment count in field 4. Field 4 is **not** the displayed destination
level. Native controller references: GetCostNeededToReachLevel 0x1480260,
GetUpgradeCountNeededToReachLevel 0x14802A0; StatModDO factory 0x1CFE6E0 copies
proto LevelCost field 15 into the native per-increment cost.

Current XP increments come from `ContentRpc.GetMetadata`, cached per session for
an hour, with account-specific InitialData configuration overrides reapplied.
A matching catalogue version is required. For a newer game-data version, the
helper can verify a version-pinned read of the native tables instead. Every mod
definition and XP threshold must match the bundled catalogue exactly. Changed
or missing values stop paid rolls. The helper retains only the qualification
result in the session cache. For the captured build, five-dot increments
are 2,250 XP and six-dot increments are 5,000 XP. Constructor defaults (20 XP for
the initial five-dot investigation) were superseded by live configuration and
must not be used. XP thresholds are the versioned native tables in
`mod-level-catalogue.json.gz`.

Quest enhancements are separate from [spare mod reviews](mod-storage-and-mail.md).
Both share the upgrade budget. The spare review stops at the next stat milestone
and honors a per-account reveal cap.

One request buys the calculated batch of increments within owned credits. Verify
exact credits, XP, displayed level, definition, tier, owner, unchanged inventory
IDs/materials/other currencies and actual native lesson progress afterward.
Partial XP is labeled preparation, not quest completion. A mismatch or a
displayed level increase without quest-counter advancement stops and pauses that
quest state without replaying the mutation. Normal claim passes collect rewards
only after the server reports them ready.

Live evidence on Wonky Greaseburger, 2026-12-10:

- Initial bounded investigation: one increment cost 1,150 credits and changed XP
  0→2,250 without reaching displayed level 2; this disproved the constructor XP
  assumption. It stopped immediately and was reconciled with live metadata.
- Corrected batch: four increments in one request cost exactly 4,600 credits;
  XP 2,250→11,250 and displayed level 1→2; owner/materials preserved, zero crystals.
- Existing active slicing lesson: Tier B→A changed its native task counter 0→1
  for 90,000 credits and zero crystals. This separately proves the slicing path,
  not an active mod-leveling counter.
- That Journey reward was subsequently claimed: 10 Mk 1 Amplifiers and 10 Mk 1
  Capacitors; the server now marks `Mods_Slicing_Tier_B` claimed.

All five saved accounts currently lack an active unfinished mod-leveling lesson.
Mod-leveling quest-counter advancement/automatic reward claim therefore remains
fixture-tested, guarded and awaiting an account with such a lesson. Offline
checks cover batching, current config/caching/overrides, mismatches, pauses,
partial XP, full level-15 quotes, lower-level accounts, zero budgets and both
upgrade orchestrators with farming disabled. Do not describe those fixtures as
live counter evidence.


## Ordinary slice prerequisites

Level-15 preparation now also covers exact ordinary slicing lessons (for
example five-dot C to B) and generic Slice-a-Mod tasks, in addition to five-to-six
dot promotion. Blocked slice rows retain required rarity, source tier and target
tier, so a missing candidate does not lose the native target metadata.

Preparation selects a useful owned mod of the requested rarity/tier and reserves
the complete native slicing recipe: all materials must already be owned, and
the remaining upgrade allowance must cover both the entire level-15 enhancement
and the later slice. Generic slices require verified positive secondary speed;
existing exact lessons retain their verified positive-speed policy. Recipe
requirements, sell locks for ordinary slices, and six-dot owner gear gates are
preserved. No energy farming or material purchase occurs in this handler.

One batched LevelMod request prepares the mod. It then yields immediately so
Smart Complete/Complete All can perform the reserved TierMod/PromoteMod step
before another enhancement consumes its credits. The saved slice counter is
checked only after the actual slice, not after preparation. Slicing additionally
checks the resulting definition and all material debits, including unrelated
materials. Native cancellation propagates through these operations.

The public mods.level-quests action accepts previewOnly for a non-spending
quote with creditsRequired and sliceCreditsReserved. Blocked previews report
prerequisite check counts, rather than claiming resources were used.

Validation: 62 focused mod enhancement, generic/exact slicing, promotion,
preparation-toggle, Smart Complete and reload checks passed. A constructed
ordinary C-to-B sequence used one level request costing 248,400 credits then
one native tier request costing the reserved 63,000 credits, verifying its
specific task counter and zero crystal use. One-credit-short, missing-material,
wrong-tier, preview and unquoted-debit cases are covered. The previously failing
blocked-target reporting check now passes. Three pre-existing thermal/combat
reporting expectations still fail in the separate older ten-test suite; a full
Python-suite pass is not claimed.

Live Wonky preview spent nothing. Its six suitable A-tier candidates below
level 15 were equipped on below-gear-12 owners, while ten others lacked verified
positive speed; eight A-tier mods were already level 15. The account had promotion
materials, so the blocker must not be described as simply missing currencies.
Receipt: work/validation/wonky-mod-slice-preparation-preview-live-20261211.json.
No live level-15 preparation is claimed for that blocked account.

Live Shahnit test selected its active Episode Slice-a-Mod task at 2/3. An already
eligible level-15 mod required no preparation. One TierMod request advanced the
saved task 2 to 3/3, consuming exactly 90,000 credits and zero crystals within
the 90,049-credit cap. The subsequent claim was confirmed with claimed=true on
the same native quest ID. The claim response exposed no parsed item reward;
no reward quantity is invented. These receipts prove the slicing/counter/claim
path, separately from the fixture-tested new preparation path:
work/validation/shahnit-final-mod-slice-live-20261211.json and
work/validation/shahnit-mod-slice-claim-live-20261211.json. The test's remaining
credit allowance is 49; reward gains do not reset it.
