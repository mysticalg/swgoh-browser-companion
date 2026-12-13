# Companion Ship Hangar integration

This additive adapter uses the immutable `c3b8aeb` ship package plus original HMP shader and exact TIE Silencer add-ons, the existing renderer/loop, and the existing normalized Roster Room feed. It does not alter main, the room selector, helpers, account jobs, original 538 ship package files, output policy, or preferences. The primary owner still mounts/selects it and ships it to the private app.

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

Currency-only revision changes retain the same fleet content key and layout/resources while updating the latest projection provenance. Ordinary hide/show retains bounded shared overview cache; scope changes reuse the fixed source catalogue. Maximum cache key space is the 84 pinned hulls plus room, overview/original detail variants and their original texture identities, not one new cache per poll/account. Actual held full scope used 34 cache entries/92 texture entries. Inspecting a TIE adds its separate original-resolution entry; it does not replace the source scale or normalize other hulls. Generation/AbortSignal guards reject obsolete admission. Final destroy awaits obsolete work and inspection, releases leases, disposes only its own resources and removes the control panel; shared renderer is never disposed.

## Additive source capabilities

`createPrimaryHangarResources` wraps the old cache rather than modifying it. The exact TIE capability descriptor SHA256 is pinned at `7f821225f798eb37a6cf96f7699d6083d82024f121faedce458ab0f985fc09af`. It adds only `TIESILENCER -> unit.tie_silencer_pre`, original model SHA256 `ace49c8f3b6914c71f18d02c2a2f3fe137c420c75d7c9376b2d3ffd7aa9dbb61`. Its resolver redirects only the add-on's new GLB/two PNGs; original shared textures and every non-target record retain their original route/reference. `acquireTieSilencer` verifies the complete original hull and exact native shader, never transport PBR or another TIE.

HMP uses `createHmpShaderSupport` with pinned source/equivalence bytes and the producer's exact raw/Gamma/Fz/authored-off context. Its two original rigid parts use the proved distinct native Master Lit programs; the old catalogue's shader name is not relabelled to Master Lit Ship. Only that model/program hash pair can gain the additive capability. HMP textures are separately hash-verified and borrowed with original samplers, one Y flip, NoColorSpace and original full base resolution, including overview; no source texture or model is modified. Texture/model leases remain bounded and shared until final owner destruction. The pinned 534-definition revision has **no HMP player UnitDef**, so this source shader capability is not fabricated ownership or an extra collected ship.

Both add-on archives were SHA256-checked and all 56 file paths validated before extraction. Original source asset bytes and the older 538 files remain unchanged. TIE JS/source-tool import paths were made portable to the primary checkout: original dependency hashes are still checked, and the native ProtoMember/enum receipt is replayed against the exact installed metadata hash when producer-only metadata convenience tools are absent.

## Actual held collection verification

Read-only validation used the existing private `handoff-final-idle-status.json` in memory. No raw account records, names, IDs, envelopes or credentials were copied to this package, screenshots or report. That eight-account scope contains **87 ownerships, 33 unique native ships**. **All 33 original hulls now render, zero missing**, after the exact TIE Silencer add-on closes the earlier 32/33 gap. The independent HMP shader capability is not an owned addition in this measured scope.

`node tools/ship_hangar_primary_browser.mjs` serves a temporary loopback-only `/starwars/` static fixture and validates real held scope counts, original hull scale, source materials/architecture, single/subset/all scope switches, inspected hull, warm reentry, active-only Escape, privacy, in-flight cancellation, mobile width and full teardown. It makes only local static GETs, never game/helper calls. Exact generated report and screenshots remain under ignored `work/ship-hangar-primary/`.

Measured local headless fixture with both add-ons: cold loading **2.67 seconds**, warm reentry **0.30 seconds with zero additional requests** (one prior cold trial took 4.93 seconds). Initial overview: 33 displayed models, 29 bay and 4 separate capital/overflow berths; 97 visible draws in that camera. The exact Silencer inspection checks original model/shader hashes, 2,528 hull vertices and scale 1. Results depend on host/network/GPU and are not private-server performance claims. After final disposal, GPU geometries/textures were both zero and no panel remained. Twenty-three Node feed/source/layout/add-on/lifecycle tests pass, including uncapped source-supported collections exceeding 50 unique ships.

Native-source reproduction: both HMP Python checks pass; TIE native UnitDef and original geometry/hierarchy checks pass. The remaining TIE dependency test correctly fails on **one installed shared `__data` bundle revision drift**: transferred source evidence pins `72a2da2a9a2d5b72a732a18c45089831e26ca1b349c64db704349eb8db78ddca`, while the current local cache file hashes to `87c7b8b0d4e698890495aa94b85f33b655d92be20517464d1e2db80b38b529bc`. This check was not waived or relabelled green. Runtime uses the original transferred GLB/PNG bytes with their own successful content checks; it does not read or substitute that drifting installed bundle. Exact audit is in ignored `work/ship-hangar-primary/local-dependency-drift.json`.

Original hull scale **1** and native relative dimensions are preserved. Large capitals remain full size in separate berths. The setting is original Imperial combat-hangar architecture with APP-authored exhibition layout, overview camera and display light inputs, rather than a claim to reproduce an exact native Death Star fleet screen. Original reference poses are static; no docking/thruster/idle animation is invented. Original omitted particles/COLOR streams and other immutable package limitations remain as documented in `ship-hangar-native.md`.
