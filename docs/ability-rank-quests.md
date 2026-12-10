# Ability-rank quest lessons

Smart Complete and Complete all quests now include the native lessons:

- Upgrade 2 Abilities to level 2
- Upgrade 3 Abilities to level 3
- Upgrade 4 Abilities to level 4

These run only with **Apply upgrades** enabled. They use existing credits and
ability materials, respect the remaining upgrade credit limit and reserve
credits for pending mod slicing lessons. Farming and shipment purchases can
remain disabled. No crystals, refills, zetas or omicrons are selected.

The handler chooses eligible legacy character basic/special abilities, prefers
fewer remaining steps and lower credit cost, and plans the whole chain before
starting it. It sends the native `UnitRpc.CraftSkill` request for each tier. Each
result must match the expected saved tier, credit/material debit and unchanged
other currencies. The quest counter must advance after reaching its requested
rank. A stalled counter pauses that quest state across later passes; uncertain
writes or mismatched costs stop without retrying. The ordinary claim stages
claim rewards once the server marks the lesson complete.

Ships, Era characters, leader/unique abilities, paid ability unlocks, inherited
abilities and ability ranks above 4 are outside this initial lesson handler.
Insufficient materials do not cause partial chains, farming or extra spending.
This does not establish any new ability/buff/debuff battle-execution coverage.

## Native source and tier indexing

Public data version: `0.41.1:e3_sd4ruRxmH3SwIiNsItA`. The small catalogue is built
with `tools/build_skill_upgrade_catalogue.py` from the version-matched public
`recipe`, `skill`, `units` and `ability` tables. It records their SHA-256 hashes.

Static checks used the installed `GameAssembly.dll`, SHA-256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`:

- `UnitDO.Factory.Get(Unit)` at `0x1079660`, dictionary insertion at
  `0x1079B34`: copies protocol `Skill.tier` unchanged.
- `UnitDO.GetAbilityLevel` at `0x1074F80`: existing skill tier minus the
  ability reference's required skill tier, plus one; absent unlocked skill is
  rank 1. This handler requires the native reference value `-1`, so saved tier
  0 is displayed rank 2, tier 1 is rank 3 and tier 2 is rank 4.
- `GameData.PopulateSkillDefinitions` at `0x1CCC910`: builds the skill tier list
  directly from the raw definition, without an extra base tier.
- `SkillDefinitionDO.GetTier` at `0x1065D90` indexes that list directly.
  Consequently requested tier 0 uses `SKILLRECIPE_BASIC_T1`, not T2.
- `InventoryDomainController.CanUpgradeAbilityOnUnit` at `0x188F530` checks
  current tier, level/rarity and inventory costs; it does not read the recipe's
  `RequiredEraLevel` for this legacy path. The handler also checks native skill
  and ability reference gear/rarity/relic gates, rejects unknown recipe
  requirements, and excludes Era units.
- `UnitService.CraftSkill` at `0x10879E0` copies its unit ID, skill ID and tier
  arguments to the request unchanged. Protocol request fields are 1, 2 and 3;
  response field 1 is `inventory_delta`.

## Verification

Regression checks cover native tier-zero encoding, exact rank chains, whole
chain affordability, prerequisite/material gates, farming disabled while
upgrades remain enabled, remaining shared credit allowance, counter stalls,
uncertain requests, cost mismatches, cancellation and idle feature reload.
Real catalogue checks cover all three native lesson descriptions and Cal's
basic ability/recipe mapping. No live account counter advancement is claimed
for this new handler; the existing multi-account run was kept running without
restarting or reloading its modules.
