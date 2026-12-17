# Native encounter input investigation and offline importer

Completed on `codex/manual-native-encounters`, starting from clean
`39fcef2a7204d015468bf71653246336b4ca3741`. This milestone changes only the new
encounter extraction namespace, one tool, its tests and this document. Existing
manual UI, catalogue, engine, Cantina, runtime, dashboard and automatic mode are
unchanged. No other checkout or helper process was accessed. No game/helper RPC,
account refresh, battle start/retreat, spending, installation edit, dependency
installation, deployment or push occurred. Extraction was serial.

**Result: no actual enemy wave squads for the 27 supported nodes were recovered.**
The new catalogue preserves 35 exact native encounter metadata records, with
`cells: null` and `nativePlayable: false`. It also identifies a second missing
dependency: none of the 96 distinct preview PVE definition IDs exists in the
installed unit shard or the checked helper definition catalogues. No playable
character definition or enemy preview was substituted for a PVE squad or variant.

The earlier two-chunk scan was not proof of absence. The expanded evidence below
is a bounded local investigation, not a claim about every possible local file or
the primary helper's unexported in-memory captures.

## Sources and exact findings

Installed static directory:
`C:/Users/drhoo/AppData/Local/Temp/Electronic Arts/SWGoH/GameData`.
All four files were inventoried and decoded, one at a time. All share version
`0.41.1u2jN6QwBRbOQ6pG9gTnhpg_ZFUcTlojRiCT6tJj6d2c8w`.

| Shard suffix | Bytes | SHA-256 |
| --- | ---: | --- |
| 00000000001FFFFF | 21,130,820 | b44f83fe2c6cbd244a7c2f23e98d7bad1a28fbf913a5b5ca674c5042ed9d6572 |
| 0000003000000000 | 15,585,259 | 74acc1c9cbaf5a3310dae415282b5f4faf43a115bdd1debf7ba3bb2fcc5a12f8 |
| 0004000FFFE00000 | 23,698,737 | 2c1e828ce379b4c5a697aaebef7432a703a3e2a932edee0172b55c0addc0bd00 |
| 001BFFC000000000 | 15,572,729 | aa18a91010475c715079dd0a148bb60ea1cb35fe224672c9f0de302a2d6559b0 |

`assets/manual-battle/native-encounters/static-records.json` records complete root
tag counts for each shard and archives the three relevant campaign messages.
Original root indices are retained: C01D = 1, C01L = 2, C01H = 3. The archive
retains their original bytes, including unknown fields and other maps, solely to
reproduce original nested wire paths. The derived catalogue admits only the
prior 27 mission IDs, checked against their previously fingerprinted mission
bytes and encounter order. It adds no additional supported missions.

The static link is:

```text
GameDataResponse.4001[campaign index]
  .6[map index]                 CampaignMap
  .6[difficulty group index]    difficulty enum in field 1
  .2[node index]                node ID in field 1
  .4[mission index]             mission ID in field 1
  .9[encounter order]           encounter ID in field 19
```

Every one of these 35 encounter records contains only some of tags
`3, 4, 11, 12, 17, 18, 19`: cinematics/environment, chance/presentation messages,
maximum deployment, environment collection and encounter ID. Exact per-record
field inventories, unchanged bytes, hashes and array-index paths are in
`catalogue.json`. There is no enemy squad link in those selected records.
Mission tag 24 remains an enemy-preview list; it is never followed as a wave.

The structural scanner also searched all other non-multiplayer tables in all
four shards. It looks for an exact definition ID (known unit or PVE identifier)
and a numeric cell index in a SquadCell-shaped message. It visits nested records
with bounded recursion/message counts and accepts an absent instance ID for the
search. **Positive control:** 3,007 candidate cells occur under other campaign
paths. For example:

```text
4001[4]/6[2]/6[0]/2[1]/4[6]/40[0]/1[0]/1[0]
EVENTS:JOURNEY:HEROJOURNEY_SCAVENGERREY:4:TIER07
AWAKENEDREY:SEVEN_STAR, slot 0
```

The enclosing tag-40 record has a supplied squad plus roster-unit data. Native
mission declarations include `ForcedPlayerSquad`. Such off-scope supplied-player
data is not an enemy assignment. **Zero** candidates occur beneath any of the
27 admitted mission paths. Candidate matching is evidence search, not a schema
or side classifier; it never automatically admits a squad. Guild/territory/war
root tables and nested campaigns were excluded from content scans; their root
counts remain in the inventory. No multiplayer behavior was implemented.

The installed unit table is `GameDataResponse.1[]` in shard
`0000003000000000`: 3,736 unique definitions, zero `PVE_` IDs, and zero exact
matches to the 96 needed preview IDs. Separately fingerprinted helper searches:

| Read-only helper source | Definition IDs | Exact needed PVE matches |
| --- | ---: | ---: |
| ability-catalogue.json.gz / unit | 2,933 | 0 |
| stat-catalogue.json.gz / unitData | 421 | 0 |
| quest-combat-catalogue.json.gz / units | 421 | 0 |

The first two helper catalogues identify older version
`0.41.1:e3_sd4ruRxmH3SwIiNsItA`. They were not combined with current installed
data as authoritative definitions. Empty ability/progression dependency lists
in this result mean **references could not be discovered without PVE UnitDefs**,
not that ability or stat initialization is ready.

## Native schema and Unity/capture checks

Directly inspected installed
`SWGoH_Data/il2cpp_data/Metadata/global-metadata.dat`, SHA-256
`9218503a79be217b31f544fc04a100470f6656f67348a9b85f775280c331a2fb`.
The extractor pins this v39 build and validates table bounds/strides. It records
Protos type indices, declaration offsets, declaration hashes and field names:

- `CampaignNodeEncounter` declares encounter/environment/presentation/timing
  fields and an extension object; no `Squad` member.
- `CampaignNodeMission` declares previews, encounter metadata and a forced player
  squad; no ordinary campaign enemy-wave squad member.
- Runtime `BattleData` declares `battleEncounter` and returned `units`;
  `BattleEncounter` declares `Squad` and unit states.
- `GameDataRequest` declares `IncludePveUnits`. No original GameData request was
  inspected, so this is not proof of which request flag produced these shards.
- `BattleStartResponse` also declares Player/inventory-related fields, which is
  why the offline import contract refuses a whole RPC/account response envelope.

This is declaration/field-order recovery, not recovered C# method bodies or new
ProtoMember attribute extraction. Runtime numeric tags are separately pinned to
the existing `helper/battle-wire-schema.json.gz`, SHA-256
`e55dc891bfa93181f18939345b707a342c44584e3eb6b6a2f59ee600e8348c68`,
and checked against the read-only `helper/journey_state.py` adapter. Relevant
schema tables and source hashes are included in `investigation.json`.

Unity cache:
`C:/Users/drhoo/AppData/LocalLow/Unity/Electronic Arts_SWGoH`.
All environment collection references for the 35 encounters, their explicit
environment overrides, all preview actor-prefab references, and the selected
campaign camera/UI/detail bundles were followed. This covered **104 cached
bundle revisions**, 94,623,835 compressed file bytes and 158,023,952 decoded file
bytes. No referenced bundle was missing. Each was decoded serially with bounded
UnityFS/LZ4/LZMA readers and fingerprinted. All decompressed byte-marker counts
for `PVE_`, `C01L`, `C01D`, `C01H`, `unitDefId`, `UnitDefId`, `unit_def_id` and
`CampaignNodeEncounter` were zero. All paths/revisions and file hashes are in the
report; no current/live revision selection is claimed.

Streaming checks of installed `resources.assets` and `level2` found no mission or
unit-definition markers. The one `PVE_` substring in `resources.assets` is the FSM
event `SET_GS_PVE_PREBATTLE`, byte offset 45,580,623, not an enemy definition. Their
hashes and the exact marker offset/token are retained. These are byte audits,
not complete Unity object deserialization: a marker-negative result cannot rule
out every possible numeric, compressed, external or script-derived encoding.

Local capture discovery checked filenames in this isolated checkout's `work/`
and `tests/fixtures/`: no capture/packet/BattleData `.json`, `.bin` or `.dat`
candidates existed. Both installed Heroes and SWGoH HTTP cache directories had
zero files; only file counts were inspected. No cookies, preferences, credentials
or account/session files were read. Read-only helper source inspection establishes
that `_quest_battle_packets`, `_journey_native_inputs` and `_campaign_enemy_catalogue`
are held in the helper session in memory. Their current contents are **unknown**:
no helper endpoint, process memory, account refresh or primary checkout was used.
The last cache retains flat enemy categories/composition, not a verified ordered
per-wave payload, so it would not be an adequate substitute by itself.

## Smallest next read-only input and importer contract

The next dependency is an **existing** observation bound to an exact admitted
mission, containing its runtime `BattleData`, not another static asset list.
The primary owner can export already-held native inputs from memory or an
existing paired capture, omitting all account/session state. No new battle
entry/retreat or data RPC is part of this milestone.

Minimum native paths:

| Native path | Required meaning |
| --- | --- |
| Request field 1 / MissionIdentifier fields 1–5 | Campaign, map, node, difficulty, mission; exact 27-node binding |
| BattleData.4[] | Ordered runtime encounters |
| BattleData.4[].3 | Encounter ID, matching ordered static mission encounter IDs |
| BattleData.4[].1.1[] | Squad.cell array, preserving original cell order |
| SquadCell.2 / .3 | Full PVE definition ID / explicit cell index |
| SquadCell.6 | UnitBattleStat, when present |
| UnitBattleStat.8 / .9 / .11[] | Level, tier, actual skill IDs/tiers |
| UnitBattleStat.7.19[] | Raw StatDef / Stat entries: IDs in 3, legacy decimals in 5, modern decimals in 6, scalar in 8 |
| UnitBattleStat.13 / .17 / .18 / .19 / .22 / .23 / .24 | Definition override, multiplier, stat multipliers, skip overwrite, table override, Era level/groups |
| BattleData.11[] | Returned exact UnitDefs required by every enemy cell |
| UnitDef.33 / .50 / .52 / .42 / .59–62 | Progression, base/tier stats, skill references, basic/leader/special/unique ability references |
| Encounter.2[] or SquadCell.15 | Actual unit state and signed ability cooldowns, when present |
| BattleData.12[] | Actual mission-granted ability/target-rule references |

Absence is retained as null/unknown, including level, stats, state and cooldown.
An explicit zero HP remains zero. No implicit full health, gear, rarity, ability
tier, numeric damage formula or wave count is supplied. Omitted `cell_index` is
currently rejected rather than assuming a constructor default. Multiple state
sources for one unit are blocked until native precedence is established.

Accepted offline file shape:

```json
{
  "schema": 1,
  "kind": "existing-local-observation",
  "pairedFromSameObservation": true,
  "missionIdentifierBase64": "<native identifier record only>",
  "battleDataBase64": "<BattleData only; no RPC/Player/account envelope>"
}
```

Use `kind: "synthetic-test"` for synthetic bytes; it remains explicit in output.
For an already-held `_quest_battle_packets` entry, its recorded `mission` key and
`data` must refer to the same existing observation. The safe mission identifier
can be projected from that known key or retained original request; do not export
the entry's `initial` account snapshot or owned `squad`. The pairing flag is an
owner assertion, not cryptographic proof: BattleData has no independent mission
identifier. The tool additionally requires the complete ordered encounter-ID
sequence to match the static mission; it refuses subsets or guessed aliases.

```powershell
python -B tools/extract_manual_native_encounters.py --capture <stripped-existing-input.json> --output work/manual-native-encounters/observation.json
```

Output is a deterministic enemy-only projection with an exact fingerprint,
ordered waves/cells, counts per full definition ID, levels/tiers, raw fixed-point
stat encodings, ability references and controls. It never exports unit-instance,
inherited-owned or stat-unit identifiers, player/account/session fields, rewards
or seeds. Unknown capture fields retain wire kind, size and SHA-256 only, **not
raw values**, to prevent leakage. Unknown static fields remain losslessly archived.
Unmatched state records remain identity-free and explicitly unassigned. Native
starts remain false even after a valid projection. No real captured projection
was produced in this run; all packet tests are labelled synthetic.

Following real data recovery, the next implementation dependency is native
stat/pool and ability-context initialization from those exact returned PVE
definitions and actual stat controls/skill tiers. The existing helper has partial
verified stat, target, cooldown and turn components; it is not a complete engine.
Its older ability/progression catalogue must not silently supply missing current
PVE data. Native passives, granted abilities, targeting/AI context, effect order,
RNG stream/draw order, turn/encounter lifecycle and complete rule execution still
need evidence and implementation. Merely recovering squads cannot enable combat.

## Files, reproduction and validation

- `manual-battle/native-encounters/extractor.py`: strict bounded protobuf reader,
  pinned metadata declarations, exact mission traversal, structural search and
  privacy-preserving offline runtime projection.
- `manual-battle/native-encounters/unity_cache.py`: dependency-free bounded
  UnityFS/LZ4/LZMA decoding and serialized-file marker audits.
- `tools/extract_manual_native_encounters.py`: serial installed scan, static
  archive regeneration/check and explicitly supplied offline input projection.
- `assets/manual-battle/native-encounters/static-records.json`: source inventory
  and safe raw static source messages with original wire-index mappings.
- `assets/manual-battle/native-encounters/catalogue.json`: 27 mission / 35 encounter
  metadata records and exact unresolved PVE dependencies; no enemy squad guesses.
- `assets/manual-battle/native-encounters/investigation.json`: native declarations,
  runtime schema, positive/negative structural results, all bundle/asset hashes,
  helper/capture discovery and limitations.
- `tests/test_manual_native_encounters.py`: deterministic archive and synthetic
  runtime-input tests, malformed/ambiguous mapping guards and privacy checks.

```powershell
# No installed data, helpers or networking needed for this repeatable check:
python -B tools/extract_manual_native_encounters.py --check
python -B -m unittest discover -s tests -p 'test_manual_native_encounters*.py' -v
# Optional repeat of the serial read-only installed investigation:
python -B tools/extract_manual_native_encounters.py --scan-installed
```

Validation: **13/13 focused Python tests pass**. They verify archive/source hashes,
all 27 IDs and 35 encounter orders, positive structural controls, exact unresolved
definitions, actual native declarations, deterministic projection, slot/wave order,
full PVE variants/counts, absent vs zero stats/state, signed fixed-point/cooldowns,
raw unknown-field handling, ambiguous/duplicate mappings, malformed protobuf/LZ4,
UnityFS bounds, excluded private fields, synthetic labels and output-path bounds.
The previous JavaScript suite also remains **54/54 passing**. No UI/browser/build
verification was needed for this data-only change, and no production wiring or
automatic-mode files were changed.
