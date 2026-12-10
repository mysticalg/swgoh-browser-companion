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
The catalogue version must match. For the captured build, five-dot increments
are 2,250 XP and six-dot increments are 5,000 XP. Constructor defaults (20 XP for
the initial five-dot investigation) were superseded by live configuration and
must not be used. XP thresholds are the versioned native tables in
`mod-level-catalogue.json.gz`.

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
