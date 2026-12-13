# Companion Ship Hangar integration

This additive adapter uses the immutable `c3b8aeb` ship package, the existing renderer/loop, and the existing normalized Roster Room feed. It does not alter main, the room selector, helpers, account jobs, immutable ship files, output policy, or preferences. The primary owner still mounts/selects it and ships it to the private app.

## Exact native definition join

`python -B tools/export_ship_hangar_definitions.py` reads ONLY the pinned installed GameData shard named in the exporter. Its SHA256 is `74acc1c9cbaf5a3310dae415282b5f4faf43a115bdd1debf7ba3bb2fcc5a12f8`. The second similarly named local shard is not used. Original protobuf fields are checked against `battle-wire-schema.json.gz`: UnitDef id 1, unit_prefab 2, rarity 11, combat_type 19, base_id 26, categories 34, crew 67 and CrewMember.unit_id 1. No name/portrait/crew-based prefab join is performed.

The exact original shard contains **534 base definitions: 459 characters and 75 ships**, including definitions absent from the thinner name catalogue. All rarity variants agree on prefab/type/crew; all ship category lists agree. Character category variation is preserved per variant with the common intersection separately exposed. Names use only the hashed existing roster catalogue; unknown English names explicitly remain native IDs. All definitions are injected so known character inventory rows can be ignored instead of misclassified as unknown ships. The exported asset pins record hashes and original wire paths for every rarity variant.

## Parent lifecycle contract

```js
import {createCompanionShipHangar} from './companion-ship-hangar.js';
const hangar = createCompanionShipHangar({
  renderer, canvas: renderer.domElement, host: sceneHost,
  resolveAsset: privateAssetResolver, // receives app-relative assets/... paths
  onExit: () => existingSceneController.request('cantina'),
  onState: state => { /* optional loading/coverage/diagnostics */ },
});
await hangar.show(rosterFeed.getInput());
// In the EXISTING parent render loop, only while selected:
hangar.update(dt);
renderer.render(hangar.getScene(), hangar.getCamera());
hangar.hide(); // disables controls/Escape, hides panel; warm resources retained
await hangar.show(rosterFeed.getInput()); // no GETs for unchanged collection
hangar.setPrivacy(true); // clears fleet/inspection UI; no further loads
hangar.setPrivacy(false); await hangar.show(rosterFeed.getInput());
await hangar.whenSettled();
await hangar.destroy(); // final owner teardown, not ordinary view switching
```

Optional injected `catalogue`, `definitions`, `fetch`, `createControls`, `cacheOptions`, and `layoutOptions` support the existing parent's static loader, tests, source bay reservations, and chosen APP display-light inputs. The module owns one Three Scene/camera, one scoped control panel and its OrbitControls; it never creates a renderer, RAF, timer, account fetch, poll, storage, global light manager or audio instance. Global renderer/output policy is unchanged. UI inherits the parent's native font. Back to Cantina and Escape invoke the existing owner callback; Escape is registered only while visible. Zone selection exposes bay, capital/overflow and all-fleet views; inspection obtains original base-resolution textures and frames an exact owned hull.

`show` accepts the current `{ready,frames,scope}` from `createRosterRoomFeed`. Frames must be complete confirmed snapshots with revision/observation time and exact current native `instanceId`, definition identity and positive integer **stars 1..7**. Primary must retain `stars` in `roster-room-feed.js`'s unit whitelist (the older normalized feed omitted it). `locked:false` is derived from this confirmed positive membership, not asserted as a native wire flag. Exact suffixed definitions are checked against the original rarity variant. Shards, previews, temporary/loaned units, unknown IDs, duplicate ship instances, incomplete/missing accounts and mismatched rarity fail explicitly. Single/selected subset/all-alts scope is passed through from the parent's actual selection, never inferred from the saved-account list.

Currency-only revision changes retain the same fleet content key and layout/resources while updating the latest projection provenance. Ordinary hide/show retains bounded shared overview cache; scope changes reuse the fixed source catalogue. Maximum cache key space is the 83 pinned hulls plus room, overview/original detail variants and their original texture identities, not one new cache per poll/account. Actual held full scope used 33 cache entries/90 texture entries. Inspecting one TIE adds its separate original-resolution entry; it does not replace the source scale or normalize other hulls. Generation/AbortSignal guards reject obsolete admission. Final destroy awaits obsolete work, releases leases, disposes only its own resources and removes the control panel; shared renderer is never disposed.

## Actual held collection verification

Read-only validation used the existing private `handoff-final-idle-status.json` in memory. No raw account records, names, IDs, envelopes or credentials were copied to this package, screenshots or report. That eight-account scope contains **87 ownerships, 33 unique native ships**. **32 unique original hulls render**; `TIESILENCER -> unit.tie_silencer_pre` is explicitly unavailable in the supplied immutable model catalogue. The adapter does not substitute a similarly named prefab. The independent HMP shader gap is not an owned gap in this measured scope.

`node tools/ship_hangar_primary_browser.mjs` serves a temporary loopback-only `/starwars/` static fixture and validates real held scope counts, original hull scale, source materials/architecture, single/subset/all scope switches, inspected hull, warm reentry, active-only Escape, privacy, in-flight cancellation, mobile width and full teardown. It makes only local static GETs, never game/helper calls. Exact generated report and screenshots remain under ignored `work/ship-hangar-primary/`.

Measured local headless fixture: cold loading **2.2–2.6 seconds**, warm reentry **0.21–0.25 seconds with zero additional requests**. Initial overview: 32 displayed models, 29 bay and 3 separate capital/overflow berths; 98 visible draws in that camera. Results depend on host/network/GPU and are not private-server performance claims. After final disposal, GPU geometries/textures were both zero and no panel remained. Eleven deterministic feed/source/layout and immutable lifecycle tests pass, including uncapped source-supported collections exceeding 50 unique ships.

Original hull scale **1** and native relative dimensions are preserved. Large capitals remain full size in separate berths. The setting is original Imperial combat-hangar architecture with APP-authored exhibition layout, overview camera and display light inputs, rather than a claim to reproduce an exact native Death Star fleet screen. Original reference poses are static; no docking/thruster/idle animation is invented. Original omitted particles/COLOR streams and other immutable package limitations remain as documented in `ship-hangar-native.md`.
