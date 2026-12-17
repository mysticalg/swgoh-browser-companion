# Native character, mission-entry and ability metadata

This bounded metadata asset supports the selectable manual roster UI. It does
not acquire accounts, establish ownership, derive current owned stats, execute
native attacks or enable campaign starts. It was extracted serially from the
installed PC static data, using Python standard library and the existing strict
wire reader. No game/helper RPC, refresh, session, process memory, battle entry,
spending, installation edit, new dependency or other checkout was used.

`tools/extract_manual_roster.py` writes only
`assets/manual-battle/roster-native.json`. The asset contains:

- 459 exact native character base IDs (262 Light, 196 Dark, one Neutral), with
  every available full rarity definition ID. Ships are excluded by native
  `UnitDef.combat_type19`; static metadata does not prove that a unit is released,
  unlocked, owned or available to any particular account.
- 441 exact native-key local portrait files and four audited exact model
  bindings: ANAKINKNIGHT/anakin, AHSOKATANO/ahsoka,
  ASAJVENTRESS/ventress and DROIDEKA/droideka. Missing portraits/models are null.
  Playable B1BATTLEDROIDV2 uses `unit.char_b1_battledroid_pre`, not the opening
  actor's inferred NPC identity; it deliberately has no `b1` model binding.
- Native categories, alignment enum, name/prefab/portrait keys, skill/ability
  references and original reference thresholds for every character. For bases
  whose rarity definitions have different categories, `categoryVariants` contains
  **all** exact definition IDs/categories and `commonCategories` is their
  intersection. An unknown owner definition must not be treated as the selected
  canonical low-rarity variant for faction/exclusion checks.
- Current rarity variants have identical ability/skill reference records; the
  importer verifies this and rejects future differences instead of silently
  assigning the canonical variant's ability list to another definition.
- 1,625 native skill records linking exact skill IDs to ability IDs and tier
  counts, and 1,869 referenced native ability records. No current owner skill
  tier, ability unlock or ability execution graph is asserted.
- Static entry rules for the existing exact 27 first-map missions, including
  inherited native node side restrictions, complete known minima and their
  source wire paths. Account unlocks, progress, attempts, active Era rules and
  global server eligibility remain unknown.

The top-level shape is schema 1:

```text
units[baseId] = {
  baseId, definitionId, definitionIds, name, nameKey, categories,
  commonCategories, categoryVariants, forceAlignment, alignment,
  combatType: 1, prefab, portraitKey, portrait, modelKind,
  abilityReferences, skillReferences, variantDifferences,
  definitionSha256, wirePath
}
skills[skillId] = { id, abilityId, abilityReference, tierCount, skillType,
                    sha256, wirePath }
abilities[abilityId] = {
  id, name, description, icon, iconPath, cooldown, cooldownType,
  tier: [{ cooldownMaxOverride, cooldownOverridePresent, blockingEffectId }],
  allyTargetingRuleId, visualTarget, effectReferenceCount,
  executionSupported: false, sha256, wirePath
}
missions[missionId] = {
  id, combatType, requirements, forceAlignment, alignment, supplied,
  nativePlayable: false, accountEligibilityKnown: false,
  missionSha256, nodeSha256, wirePath
}
```

Native names and descriptions resolve exact installed localization keys through
the separately fingerprinted, read-only `helper/localization.json.gz`; its game
data version is not established by that file. Missing keys use base/ability IDs
or empty descriptions. Existing malformed localization characters are preserved
as source text rather than silently replaced. Portraits use the exact native
portrait key with an existing `assets/roster/<key>.webp` file, never another unit.
The source asset/third-party ownership notices and game-data licence remain in
force. The compact JSON is bounded below 8 MiB for local loading.

## Exact native source paths and evidence

Current installed GameData version:
`0.41.1u2jN6QwBRbOQ6pG9gTnhpg_ZFUcTlojRiCT6tJj6d2c8w`, under
`C:/Users/drhoo/AppData/Local/Temp/Electronic Arts/SWGoH/GameData`.
All source hashes/byte sizes are recorded in `sources`:

| Shard suffix | Used records |
| --- | --- |
| 0000003000000000 | root 1: full UnitDefs, filtered to combat type 1 |
| 00000000001FFFFF | root 14: native skills and skill-to-ability links |
| 0004000FFFE00000 | root 20: exact referenced ability definitions |
| 001BFFC000000000 | root 4001: the three campaigns and existing 27 missions |

Unit identity/name/prefab/portrait are tags 1/4/2/3; base ID is 26,
force alignment 13, combat type 19, categories 34, skill refs 42 and
basic/leader/special/unique refs 59–62. A canonical existing ONE_STAR definition
is used when present, otherwise the lowest actual native rarity definition. This
selection is metadata representation only; it never assigns a rarity to an owner.

The exact current mission link is
`4001[campaign]/6[map]/6[difficulty]/2[node]/4[mission]`. Mission combat type is 6,
entry rules are 15, node force alignment is 6 and node combat type is 8.
Force alignment enums 2/3/1 establish Light/Dark/neutral restrictions. The rule
`categoryId: alignment_light|alignment_dark` is explicitly derived from that
inherited native node field; it is not guessed from the campaign label or enemy
preview composition. Native `EntryCategoryAllowed` fields are decoded from the
actual mission bytes. Current 27 rules match the older read-only helper entry
projection as an independent cross-check, but helper values are not copied into
the generated rules. Current minima are max five/min one unit, native level/tier
one and rarity enum eight (unrestricted/no-star sentinel). Side/category/minimum
checks alone are not full account eligibility.

`nativeDeclarations` records the pinned v39 installed metadata SHA-256
`9218503a79be217b31f544fc04a100470f6656f67348a9b85f775280c331a2fb`, exact
Protos declaration indices/hashes and field names for CampaignNode,
CampaignNodeMission, EntryCategoryAllowed, Ability and AbilityTier. This is
declaration/field-order evidence, not new recovered executable method bodies or
ProtoMember attribute recovery. Runtime message tags are separately pinned to
the existing `helper/battle-wire-schema.json.gz`.

## Proven arithmetic versus unimplemented combat

Read-only source/code evidence is fingerprinted for `journey_combat.py`,
`journey_timed_combat.py`, `journey_native_stats.py`, `journey_turns.py`,
`journey_ability_unlocks.py` and `events.py`. No helper module is imported or run
by this extractor. Relevant confirmed boundaries:

- `journey_turns.cooldown` requires a signed32 counter and a nonnegative short
  maximum. A decrement first wraps signed32, then clamps to `[0, maximum]`.
  `cooldown_definition` selects the actual zero-based skill tier (or -1 base).
  Protocol cooldown type 1 uses a truthy tier maximum override or base cooldown;
  native missing numeric defaults are zero and missing cooldown type defaults 1.
- Protocol cooldown type 2 is **speed based**: native maximum is 1000 and the
  base cooldown field is a rate. A nonzero speed-cooldown tier override is guarded
  as unverified by the helper. It must not be displayed/executed as a simple
  acting-turn cooldown. The UI can expose metadata without executing it.
- Ability cooldown is native tag 11, cooldown type 31 and tier overrides
  `9[].5`. Skill-to-ability reference is native SkillDefinition tag 6. These
  establish exact data/reference relationships, not current owner ability levels.
- Ability `visualTarget` and `allyTargetingRuleId` are factual hints/references;
  they do not establish damage targets or native target eligibility. Full effect
  graphs are not bundled/executed in this bounded roster asset. Each ability
  explicitly reports `executionSupported: false`.
- Native stat queries require actual owned gear, growth/rarity, equipment,
  relic/mod inputs and version-matched tables. Protocol stat IDs are explicit:
  health 1, protection 28, speed 5, physical damage 6 and special damage 7. Static
  roster metadata supplies no current owner stats and no substituted formulas.
- Timed combat requires observed phase/controller order and a fresh evaluator;
  the helper reports `fullCombatReady: false`. Partial verified components do not
  establish a complete native battle engine or validate practice outcomes.

The owner must supply confirmed unit instances, original available stats and
original skill/ability levels through the optional roster projection contract.
Missing fields stay unknown or use a visibly labelled **local practice** baseline
chosen by the manual practice implementation; they never become native account
facts. No shard count or static unit definition can establish ownership.

## Reproduction and validation

```powershell
python -B tools/extract_manual_roster.py --check
python -B -m unittest discover -s tests -p 'test_manual_roster_data.py' -v
```

The eight tests cover exact current identity/count/reference coverage, real
portrait files and honest missing-model fallback, rarity-variant categories,
current native entry rules and inherited sides, cooldown/skill metadata with no
execution claim, source/code hashes and native declarations, malformed/ambiguous
wire records and deterministic serial installed regeneration. No live account,
native campaign start, reward, energy, quest or server progress is tested or
claimed. Same-observation original MissionIdentifier + complete BattleData enemy
squads/returned UnitDefs and a complete verified combat engine remain necessary
for native campaign starts.
