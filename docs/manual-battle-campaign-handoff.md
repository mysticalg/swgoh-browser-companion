# Real campaign catalogue and Cantina entry milestone

Implemented in this isolated checkout after `8929464` and `02bb043`, without
changing production entry wiring. The existing three opening practice presets,
manual controls, five clip-backed models and automatic application remain intact.

This milestone adds **real mission selection and provenance, not playable native
campaign combat**. The installed static data does not contain per-wave enemy
squad cells. Native starts are explicitly disabled. Selecting a real mission
never substitutes a practice preset. The fixture plays the separately labelled
opening practice after demonstrating real mission selection.

## Exact supported data

`assets/manual-battle/campaign-catalogue.json` contains 27 exact native IDs:

| Campaign | Map | Difficulty | Mission IDs | Count |
| --- | --- | --- | --- | --- |
| C01L, Light Side | M01 / N01 | 4, Normal | Mi01–Mi06 | 6 |
| C01L, Light Side | M01 / N01 | 5, Hard | Mi02, Mi03, Mi05, Mi06 | 4 |
| C01D, Dark Side | M01 / N01 | 4, Normal | Mi01–Mi06 | 6 |
| C01D, Dark Side | M01 / N01 | 5, Hard | Mi02, Mi03, Mi05, Mi06 | 4 |
| C01H, Cantina | M01 / N01 | 4, Normal | Mi01–Mi07 | 7 |

IDs retain all five components, e.g. `C01L:M01:N01:5:Mi02` is labelled **1-A**,
not 1-B. Mission IDs must not be interpreted as display positions. The catalogue
contains 35 native encounter IDs and 125 enemy preview records (96 distinct full
definition IDs). Each encounter has `units: null`: unknown, never an empty squad.
Enemy previews retain full definition IDs and exact prefab/portrait keys, without
base-ID collapse or inferred wave assignments. All campaign preview units use a
labelled missing-model presentation; a PVE variant does not inherit a playable
character model merely because the names resemble each other.

Source version: `0.41.1u2jN6QwBRbOQ6pG9gTnhpg_ZFUcTlojRiCT6tJj6d2c8w`.
The installed static files were read from
`C:/Users/drhoo/AppData/Local/Temp/Electronic Arts/SWGoH/GameData`.
Two files were decoded serially, using Python standard library only:

| Chunk suffix | SHA-256 |
| --- | --- |
| 001BFFC000000000 | aa18a91010475c715079dd0a148bb60ea1cb35fe224672c9f0de302a2d6559b0 |
| 0000003000000000 | 74acc1c9cbaf5a3310dae415282b5f4faf43a115bdd1debf7ba3bb2fcc5a12f8 |

`campaign-source.json` archives only the selected static mission messages and
four model identity messages as base64, with per-message hashes and source paths.
It contains no account/session snapshots. The importer records wire paths and
rejects corrupt, duplicate, out-of-scope or ambiguous records. Wire field mapping
is documented in `import-campaign.py`; it is a bounded observation of installed
static protobuf messages, not a recovered complete native schema or combat engine.
The helper mission catalogue independently confirms all 27 composite IDs.

Labels/descriptions resolve the exact installed keys through the read-only
`helper/localization.json.gz`, SHA-256
`6d2430ae1ce2e9ac5e24799edb261e2f336730129bc945e06b86fb22a69be766`.
Its version is not established; the catalogue and UI explicitly disclose that
separate provenance. Missing localization shows the exact key. This is not a
claim that helper and installed data share a version. Existing asset ownership,
third-party notices and `GAMEDATA_LICENSE.txt` still apply.

## Tiny owner integration contract

Only the owner should merge this hook into its Cantina view:

```js
import { createCantinaManualBattleEntry } from './manual-battle/cantina-entry.js';

const entry = createCantinaManualBattleEntry({
  buttonHost: existingCantinaExtraButtons,
  battleHost: dedicatedManualBattleContainer,
  ownedSquad: confirmedProjection, // null is valid; no account discovery occurs
  onEnter() { /* show manual view; suspend owner input shortcuts only */ },
  onReturn() { /* restore owner view/input; keep its automatic mode/state */ },
});
// On owner navigation while loading or playing:
entry.close();
// On owner teardown:
entry.dispose();
```

The containers must be separate. The factory appends its own button/status and
fresh battle host; it does not replace owner children. `open()` returns a Promise;
the button invokes it itself. Re-entry while open is ignored. Catalogue loading
uses an abort signal and generation guard. A missing/corrupt local catalogue
shows a visible error while retaining practice. Invalid ownership input prevents
mounting and restores the owner. `close()` and `dispose()` are idempotent; close
restores button focus, aborts pending loading, tears down the scene and removes
its dedicated mount. Dispose also removes the entry listener/button/status.
`setVisible(bool)`, `snapshot()` and `diagnostics()` delegate to the active mount.
No result/progress payload is sent to the owner. Owner callbacks control view/input
only; do not use them to start automatic jobs or call game RPCs. The factory never
reads or changes automatic mode. Actual production coexistence has not been
tested because production wiring is intentionally outside this milestone.

The read-only input is an already confirmed projection from the owner's in-memory
account snapshot, supplied without fetching or refreshing anything:

```js
const confirmedProjection = {
  schema: 1,
  confirmedOwned: true,
  source: 'Owner current in-memory roster',
  observedAt: '2026-12-12T23:00:00Z',
  units: [{ instanceId: 'exact-owned-instance', baseId: 'ANAKINKNIGHT', owned: true }],
};
```

One to five units, unique instance IDs and unique exact uppercase base IDs are
required. Missing input means unknown ownership. Shards, similarly named units,
NPC prefixes, loaned units, unlocks and eligibility are never inferred. The
factory clones the input at creation. The projection carries no stats or ability
levels and does not drive practice combat. Confirmed ownership is the owner's
assertion, not fresh server verification by this module.

Exact local model bindings are limited to `ANAKINKNIGHT → anakin`,
`AHSOKATANO → ahsoka`, `ASAJVENTRESS → ventress`, and `DROIDEKA → droideka`.
Installed unit definitions confirm their exact prefabs; existing mesh/clip audit
remains in `manual-battle/verified-assets.json`. The `:ONE_STAR` definition is
identity evidence only, never an assertion about the owner's rarity/unlock.
Every other base ID, including B1 without sufficient identity evidence in this
bounded import, has `modelKind: null` and a text fallback. No alternate character
is substituted. Synthetic fixture ownership is labelled as synthetic.

## Mechanics and verification

No native combat rules were added. Existing practice enemy targeting, special
damage/healing, cooldowns, meter order and between-wave healing remain local
reconstruction assumptions. Native wave squad slots/counts, stats, target/cooldown
graphs, passives, protection, mods, AI, entry restrictions, environmental assets,
effects and native outcomes remain unimplemented. Metadata presence is not proof
of account access. Local wins do not change energy, rewards, quests, stars or
account state. No game RPC, helper API, credentials, process access, multiplayer,
deployment, push or new dependency was used. No primary active checkout was read.

Reproduction with installed dependencies:

```powershell
python manual-battle/import-campaign.py --check
# Optional fresh installed static import, same bounded paths only:
python manual-battle/import-campaign.py --cache "$env:LOCALAPPDATA/Temp/Electronic Arts/SWGoH/GameData"
node --test tests/manual-battle*.test.js tests/engine.test.js
npm test
npx vite build --config manual-battle/vite.config.js --base=./
$env:MANUAL_BATTLE_BROWSER_CHANNEL = 'msedge'
node tests/manual-battle-entry.browser.mjs
node tests/manual-battle.browser.mjs
node tests/manual-battle-server.mjs
# Browse http://127.0.0.1:5179/tests/fixtures/manual-battle-entry.html
```

Verified: deterministic import reproduction and malformed-input rejection;
source hashes/IDs, detached filters, exact model binding and unknown/invalid
ownership; blocked native-ID starts; existing practice state/cooldown rules.
Focused suite 20/20; complete JavaScript suite 54/54. Standalone Vite build passes
(existing large Three.js chunk warning). No root build/output was changed.

Serial Edge/Chromium 159.0.4402.55 browser checks pass: exported entry, all 27
options, Cantina/Hard/text filters, no-match state, selected mission retained on
return, native start disabled, owned/missing-model labels, separately labelled
practice victory, scene teardown, repeat entry/close/dispose, missing/corrupt
catalogue, missing/unconfirmed squad, loading cancellation, and continued fixture
automatic actions. Requests were GET-only and confined to the explicit loopback
allowlist. The existing browser regression also passes all three practice wins,
defeat/retreat, clips, targeting, cooldown, visibility, DOM fallback and cleanup.
Browsers and verification servers close in `finally`. This is local fixture
verification, not installed native combat or a live account test.

New screenshot evidence, visually inspected:

- `tests/fixtures/manual-battle-entry-artifacts/catalogue.png`: real Cantina 1-D,
  encounter IDs, exact enemy previews, blocked combat and squad fallbacks.
- `tests/fixtures/manual-battle-entry-artifacts/mobile.png`: 390 px catalogue,
  readable wrapped identities and no horizontal overflow.
- `tests/fixtures/manual-battle-entry-artifacts/play.png`: existing 3D practice
  launched through this same exported owner entry.
- `tests/fixtures/manual-battle-entry-artifacts/missing.png`: explicit catalogue
  404 and unknown squad, with playable opening practice retained.
