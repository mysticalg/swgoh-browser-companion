# Playable owned Light/Dark roster milestone

Starting point: clean `754cc6c5c761be1951bbca9ad974858bc7a3c1e5` on
`codex/manual-playable-roster`. This checkout implements only manual battles.
Primary owns the real Cantina/main/navigation/account feed, holoboard ring/routes,
gaze/fidget/status work and full-app mounting. No other checkout or gesture
process was accessed or changed. No helper/game/account requests, credentials,
refresh, spending, live battle entry/result submission, multiplayer, root/dist
build, deployment, dependency installation or push occurred.

**Playable now:** select Light/Dark characters from an owner-confirmed roster,
choose one to five exact owned instances, and play local roster training with
manual action/target selection, original models where verified, original
portraits/text elsewhere, victory/defeat/retreat, roster return and teardown.
The original three fixed-squad opening presets remain separately accessible.

**Still not native campaign combat:** there is no admitted original paired
campaign observation in this checkout. The 27 real first-map mission selections
remain references with native entry checks and a disabled native-start button.
Previews and synthetic fixtures never supply native enemy waves. This milestone
does not claim native ability/effect execution or campaign/account outcomes.

## Owner entry contract, preserved and extended

The existing export and original options/methods remain:

```js
import { createCantinaManualBattleEntry } from './manual-battle/cantina-entry.js';

const manual = createCantinaManualBattleEntry({
  buttonHost: cantinaExtraButtons,
  battleHost: dedicatedManualContainer,
  rosterProjection: currentConfirmedRoster, // new optional schema2; null = unknown
  onEnter() { /* show manual view; gate owner input shortcuts only */ },
  onReturn() { /* restore Cantina view/input/focus; keep automatic jobs */ },
});

// On an ACTUAL owner account selection/switch, before an async feed can arrive:
manual.setAccount(currentAccountId); // opaque account ID, or null on disconnect

// Push only an already-held current-account projection; no fetch loop is added.
try {
  await manual.updateRoster(currentConfirmedRoster, {
    expectedAccountId: currentAccountId,
  });
} catch (error) {
  // Show a manual roster data error. Do not cancel/retry/start automatic jobs.
}

// If temporarily hidden, or on owner navigation/teardown:
manual.setVisible(false); // true when manual view becomes visible again
manual.close();           // close manual view, restore owner; idempotent
manual.dispose();         // remove button/listener/mount and release roster; idempotent
```

`buttonHost` and `battleHost` must remain separate. The button label stays
`Manual single-player battles`. `open()` remains async; `close()`, `dispose()`,
`snapshot()`, `diagnostics()` and `setVisible(value)` keep their previous roles.
Callbacks carry **no result/progress payload**. Opening, losing, retreating,
changing accounts, returning or disposing never invokes an automatic-job API.
Owner callbacks must control views/input, not account jobs. Shadow DOM does not
suppress every composed owner keyboard event; primary must gate its shortcuts.

The old optional `ownedSquad` schema1 is still accepted unchanged as a **read-only
display** for the legacy fixed-squad practice. Omitting `rosterProjection` keeps
that legacy path. Supplying schema2 or calling `updateRoster` enables owned roster
play. Supplying `null` means no confirmed ownership; owned-squad Start is disabled.
`Open original practice presets` provides the separately labelled fixed
Anakin/Ahsoka experience even in that state, with `Return to owned roster`.

New methods:

- `setAccount(accountId | null)`: synchronous scope pin. Clears an old account's
  selected squad/local battle immediately, aborting/discarding its scene. A
  legacy or failed-metadata view becomes a waiting view with a working Return
  button. It does not fetch. Subsequent wrong-account feeds reject.
- `updateRoster(projection | null, {expectedAccountId} = {})`: async, validates
  ownership and revision, loads local native metadata at most once per entry,
  then returns `{status:'updated', roster:<detached snapshot>}`. Closing/disposal
  or a superseding async update can return `{status:'superseded'}`. Invalid/stale
  or wrong-account inputs reject without applying them. Await accepted updates
  before relying on their data. On disconnect, `setAccount(null)` followed by
  `updateRoster(null)` is sufficient.
- `rosterSnapshot()`: detached current roster/side/selection view, or null before
  initialization/after disposal. No persistence or account discovery.

Call `setAccount` when the owner changes its actual selected account; that pin
guards delayed feeds independently of their completion order. Without an explicit
pin, a validated `updateRoster` intentionally activates its supplied account.
`expectedAccountId` must always be the owner's **current** scope, not an account
ID copied blindly from an asynchronous response. Maintain a monotonic revision
per account. Equal revisions must have identical owner fields, including source
and observation timestamp; timestamps should identify the data revision, not be
rewritten on every unrelated wallet/job tick. The reducer retains at most 64
bounded account revision watermarks and refuses stale resurrection/conflicts.

Same-account updates reconcile selected instances. During a battle, original
inputs are frozen at the displayed roster revision; newer stats/ability data
apply after returning to the roster. If a selected instance disappears, or the
account changes/disconnects, the local battle is cleared immediately. Original
fixed practice is independent of roster stats. Neither behavior changes an
automatic account job or its scheduling/spending policy.

`catalogueLoader` remains injectable. New `rosterDataLoader({signal})` is an
optional static-metadata-loader override for fixtures. Defaults fetch only local
`assets/manual-battle/{campaign-catalogue,roster-native}.json`. Pending fetches
abort on close/dispose; generation guards prevent late mounts. Invalid ownership
does not partially mount. Missing roster metadata shows a visible error and
retains the separate opening practice; it never invents aligned owned units.

## Exact optional roster projection

Supply only this projection from an already-held account roster. Never pass a
Session, whole profile, auth data, shards, preview units or loaned-unit list as
proof of ownership.

```js
const currentConfirmedRoster = {
  schema: 2,
  accountId: 'opaque-owner-account-key',
  revision: 12,
  observedAt: '2026-12-13T10:00:00Z',
  source: 'Owner current in-memory confirmed roster',
  confirmedOwned: true,
  units: [{
    instanceId: 'exact-owned-native-instance-id',
    baseId: 'ANAKINKNIGHT',
    definitionId: 'ANAKINKNIGHT:SEVEN_STAR', // optional exact original variant
    owned: true,
    level: 85, rarity: 7, gearTier: 12, relicTier: 1, // optional original values
    stats: { // optional original numeric query values, not recomputed here
      source: 'Owner original native float32 queries before combat effects',
      maxHealth: 23000,
      protection: 17000, // maximum protection input for fresh local training
      speed: 220,
      physicalDamage: 4200,
      specialDamage: 2900,
    },
    abilities: [{
      id: 'specialskill_ANAKINKNIGHT01',
      level: 7,      // optional supplied displayed/raw level; never converted
      tierIndex: 6,  // optional explicit native zero-based context index; -1 base
      source: 'Owner actual owned skill observation',
    }],
  }],
};
```

The numbers above illustrate shape, not a real account or claimed native stats.
Original level/rarity/gear/relic, stats and ability fields are optional and remain
null/unknown when absent. No level, unlock, stars, rarity variant or current
ownership is inferred from static data, shards or a similar name. Zero supplied
physical damage/protection stays zero. Owner supplies original query values;
this module does not derive gear/mod/relic stats or query account state. Protocol
stat IDs corresponding to the five stat fields are 1, 28, 5, 6 and 7. A source
string identifies provenance; it is not independent server verification.

Up to 512 unique owned instances/base IDs are admitted, with original JSON
bounded to 512 KiB and normalized expanded data bounded to 4 MiB. A squad is one
to five instances, ordered by selection. Caller-provided names, factions,
alignment/model hints and portrait substitutions do not override native metadata.
Ships and unknown/neutral-side units cannot be assigned to a Light/Dark squad.
For rarity-dependent categories, exact known definition categories are used;
otherwise only their common intersection is admitted and uncertain faction
tests stay unknown. Full 459-character synthetic normalization is tested without
truncating identities/portraits/categories.

Ability IDs may be original skill or ability references. Supplied displayed
levels and native tier indices are independent; neither is guessed from the
other. A known reference can show its original cooldown metadata for an explicit
tier. Unmatched references remain explicitly unverified owner data. No native
ability graph, passive or unlock is executed or granted by these fields.

## Native evidence and deliberately local behavior

`assets/manual-battle/roster-native.json` is a deterministic 4,295,146-byte asset
from the installed static GameData/schema and separately fingerprinted helper
localization, with 459 character bases, 441 exact local portraits, 1,869 ability
records, 1,625 skill links and the 27 native mission-entry rules. See
[native metadata evidence](manual-native-roster-data.md) for exact versions,
wire paths, hashes, variant handling and extraction commands.

Light/Dark restrictions come from native node force-alignment field 6 and native
unit alignment/categories, plus original EntryCategoryAllowed field 15. They are
not guessed from portraits or mission labels. Native category/count/progression/
mandatory-slot clauses are checked where understood. Unsupported clauses,
missing original progression, node unlock, energy/attempts and overall account
eligibility remain unknown. Native Start is disabled regardless of known-rule
checks or a training win.

Four verified player model bindings remain: ANAKINKNIGHT/anakin,
AHSOKATANO/ahsoka, ASAJVENTRESS/ventress and DROIDEKA/droideka. Playable
**B1BATTLEDROIDV2** has a different prefab (`unit.char_b1_battledroid_pre`), so it
uses its actual portrait instead of the opening `b1` mesh. All other units use
their exact original portrait or labelled text/abstract marker. Failed portraits
say `Portrait unavailable`; no different character fills the gap. Original native
portrait URLs are safely resolved for source and bundled assets; images are lazy
in the roster. Extracted clips/meshes/material limitations remain those of the
prior 3D milestone; no new weapons, native VFX or audio fidelity is claimed.

`native-rules.js` recovers only these proven leaves from the read-only helpers:

- Signed32 cooldown decrement wraps before clamping to a nonnegative short max
  (`journey_turns.cooldown`, ProcessCooldowns19B2430 / SetCooldown1717F70).
- Original cooldown definition/tier selection and protocol distinction between
  turn-based counters and speed-based rates. A speed-based rate is never shown
  as a turn count; unverified tier overrides stay unsupported.
- Shared target-validity predicate: stored positive integer HP and not fled
  (`journey_targeting.valid`, IsTargetValid19A8EB0). It does not add invented
  deployed/selectable/role checks or implement native taunt/weighted choice.

The JS clamp is checked against the existing pure Python evidence adapter,
including signed overflow. These native leaf results do not establish a whole
battle. Read-only `journey_combat.py`, `journey_timed_combat.py`,
`journey_native_stats.py`, turn/target/damage helpers and installed schemas were
examined before choosing the limited implementation. Their full initialized
contexts, observed controller order, effects and RNG conditions are not replaced
with practice assumptions.

Owned training uses three plainly generic actions: selected-enemy attack (100%
practice physical input), selected-enemy power strike (155%, counter 3), and
selected-living-teammate recovery (24% max HP, counter 3). Timing decrements on
the actor's local turn; damage rounding, straight protection absorption, meter
threshold 1000, deterministic enemy policy, fixed training formations and fresh
HP/protection are **local reconstruction rules**. Native ability graphs are
displayed read-only, not aliased to those moves. Missing practice input fields
use visible generic baselines (HP1000, protection0, speed150, physical200);
original values and every fallback remain distinguishable. Supplied zero attack
does not silently become 200. Special damage is retained/displayed, not secretly
substituted for missing physical input. There is a 500-action local stalemate
bound and no battle auto-loop. All actions are explicit player/enemy steps.

No roster practice accepts a native mission ID/BattleData start alias. Light/Dark
training opponents use labelled opening-practice values/models, not preview lists
or claimed native waves. Victory/defeat/retreat/stalemate are local outcomes only.
No native reward, star, quest, energy debit, progress or server result is emitted.

## Verification and concrete remaining native inputs

Reproduction with installed dependencies; serial browser/model decoding:

```powershell
npm test
python -B -m unittest discover -s tests -p 'test_manual_*.py' -q
node tests/manual-battle-roster.browser.mjs
$env:MANUAL_BATTLE_BROWSER_CHANNEL = 'msedge'
node tests/manual-battle.browser.mjs
node tests/manual-battle-entry.browser.mjs
node node_modules/vite/bin/vite.js build --config manual-battle/vite.config.js --base=./
node manual-battle/test-server.mjs
# Open http://127.0.0.1:5179/manual-battle/roster-fixture.html
```

Results: 72/72 JavaScript tests, 34/34 manual Python tests (8 native-roster data
checks plus existing encounter/observer guards). Installed extraction regeneration
passes. Existing roster/engine state is read-only outside owned files. Standalone
build passes in `manual-battle/.build`, with the existing large Three.js scene
warning. No root/dist build was run. Portrait assets are emitted separately to
keep the generated portrait resolver small; a built-fixture browser smoke check
verified hashed portrait/model assets, manual action and disposal.

Edge/Chromium159.0.4402.55 source browser checks pass: Light/Dark selectors,
search/no-match, five-unit cap, actual owned-instance selection order, native
ability-level readout, 3D plus exact portrait fallback, target/action-side changes,
both local victories, defeat, retreat, frozen same-account updates, pinned account
switch/stale-feed rejection, disconnect, original-preset round trip, metadata and
portrait failure, loading cancellation, reentry, owner return and cleanup. The
fixture's two synthetic automatic jobs continue ticking with zero start/cancel
calls. All browser requests were local static GETs, with zero page errors,
unexpected requests or non-GET requests. This verifies the isolated contract,
not actual primary-app integration or real account-job coexistence.

Both prior browser suites also pass opening wins, synthetic defeat, cooldowns,
pointer/camera/keyboard targeting, reduced-motion/visibility controls, DOM-only
fallback, asset failure, catalogue errors and teardown. Their new regression
screenshots go to ignored `work/manual-battle-roster/regression/`, preserving the
committed earlier screenshots. The develop-web-game skill client was run with a
local Edge/Shadow-DOM fixture adaptation, action burst and text-state capture;
its screenshot was visually inspected and no error file was emitted. Temporary
client/build artifacts remain under ignored owned work/build directories.

Committed screenshot evidence under `assets/manual-battle/roster-evidence/`:
`light-roster.png`, `dark-roster.png`, `light-play.png`, `dark-play.png`,
`victory.png`, `defeat.png`, `mobile-roster.png` and `portrait-fallback.png`.
These depict only explicit synthetic ownership/stats/jobs with genuine local
original art; no real account screenshot or live native win is claimed.

The exact remaining native input is one **same already-successful observation**
containing the original native MissionIdentifier and raw BattleData, complete
ordered encounter SquadCells and every matching enemy PVE UnitDef, with required
stat controls/skills/state. No such admitted pair exists here. Static previews,
synthetic examples, roster metadata, known entry checks or an ownership assertion
cannot enable that path. Primary owns safe held-packet/passive observer integration;
no game calls were issued to obtain missing data. Even after input recovery,
native initialization, complete ability/passive/effect graphs, target/AI context,
RNG order, turn/encounter/death lifecycle and full combat fidelity remain concrete
engine dependencies. The original installed-data/importer and passive-observer
handoffs continue to define their guarded input boundaries.
