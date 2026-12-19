# Exact original TIE Silencer capability

Ready: the complete original rigid reference hull for **TIESILENCER → `unit.tie_silencer_pre`**. This is one additive model capability, not fleet/account integration. Base: `5ce9bff6fdeec32948d6c858eb5514ac12fda1f1`; branch: `codex/ship-hangar-tie-silencer`. Existing assets, provider, renderer, shaders and other checkout remain unchanged.

## Verified source identity

The installed UnitDef shard SHA-256 is `74acc1c9cbaf5a3310dae415282b5f4faf43a115bdd1debf7ba3bb2fcc5a12f8`. Parsing reproduces 534 base definitions, 459 characters and 75 ships. All seven TIESILENCER rarity records reference exactly `unit.tie_silencer_pre`, CombatType SHIP=2. Installed metadata's original ProtoMember attributes prove Id=1, UnitPrefab=2, CombatType=19 and BaseId=26; source offsets, attribute bytes and hashes are in `source/unitdef.json`. No account records were accessed or packaged.

The exact original container is:

```
assets/resourcestobundle/base/unit/ship/tiesilencer/unit.tie_silencer_pre.prefab
```

It resolves to GameObject `-2974756125730431432`, Transform `-5048776085841463403`, in `CAB-5ddff847fb2ec3f11d5f9ae44441da80`. Bundle: `tie_silencer_pre/2f0d5b30c88b01000000000000000000/__data`, SHA-256 `5347505661d1b4d5f039d0526667b1a112dc16beb04b920e182071e8297aaa98`. Exact external CAB pointers, dependency paths/revision hashes, mesh/material/shader IDs and serialized hashes are recorded in `source/dependencies.json` and `source/prefab.json`.

The old exporter enumerates `ship_*_pre` directories; this original directory is `tie_silencer_pre`. The native UnitDef and prefab container, rather than directory-name similarity, establish the join. Comparing the hull's original serialized mesh hash with all 83 prior ship receipts found no existing hull alias. No nearby TIE asset was substituted.

## Geometry and material contract

`models/tie_silencer.glb`: SHA-256 `ace49c8f3b6914c71f18d02c2a2f3fe137c420c75d7c9376b2d3ffd7aa9dbb61`, 124,216 bytes. It retains all 18 hierarchy nodes and three original rigid meshes: hull 2,528 vertices; two optional flame meshes 60 vertices each. The admitted hull renders 1,746 triangles. There are no weighted skins or invented docking animations.

Raw source local positions/normals receive Fz once; local transforms are `Fz * nativeLocal * Fz`; root is identity in the original prefab-root frame. Thus a point is `Fz * inverse(nativePrefabRootWorld) * nativeRendererWorld * rawPosition`. Winding is reversed once; UV numbers are unchanged. The native root world matrix is preserved in metadata, not applied twice. `Scaler` retains authored scale `0.07999999821186066`; root unit scale is 1. No human-height normalization, `shipDetailScale`, Classic NPC multiplier or per-part fit is applied.

Reference display bounds:

| Axis | Minimum | Maximum |
| --- | ---: | ---: |
| X | -0.6857060088431979 | 0.6857232512744531 |
| Y | -0.3032460335661611 | 0.3736481010843491 |
| Z | -1.904204364175996 | 1.0300632246569563 |

Hull MeshRenderer `796286757676607673` uses original material `6823539536563230616`, `tie_silencer_mat`, shader `Custom/MatCap/Master Lit Ship`. The **whole original serialized shader**, not just its name, equals the pinned old shader: SHA-256 `05931039c79d81e64be518de90327fa2d86d49951986fc1a8bd4b6b235ff4448`. Original keywords, floats, colors, texture IDs/settings/ST and mesh receipts are embedded in GLB native extras. Its `_HOLOGRAM_OFF` / `_STEALTH_OFF` variant is admitted by the existing material factory. No transport-PBR material is used.

Two original decoded base-level PNGs are new; four byte-identical old PNGs are reused by exact hash. No old GLBs/runtime were copied. The hull uses original Main 256², Mask 128², MatCap 128² and MatCapB 256². Textures remain raw/NoColorSpace, with the pinned cache's single decode-time Y reflection, original wrap and base filter policy. Native full mip-chain playback is not supplied by that cache. `detail:'original'` avoids its APP overview downsample policy.

**Explicit limits:** both original flame meshes lack serialized COLOR, required by their additive shader. They remain in source/GLB evidence but are omitted by the native material factory; no white vertex-color default is invented. Original controller/presentation components are recorded without claiming docking, flight, combat or engine-effect playback. APP review lights/camera are labelled as such. Raw/Gamma shader arithmetic and existing output contract are preserved; active original global lighting/backbuffer parity is not claimed. No parent output/fog/exposure settings change.

## Immutable dependencies and parent consumption

Requires the existing hangar package from `c3b8aeb6b881648fc38e6c14e2c5af177bc084db`, as preserved in `f96d4f14cb53b23a1bc1d1a92783e0266d3db3ae`. The latter is the exact pin used here. `capability.json.dependencies` records Git-blob and working-file SHA-256 for view/material/projection/export/source helpers and original catalogues. Shared PNG pins are in `sharedBaseTextures`; their SHA equals their filename. Text dependencies allow Git CRLF conversion only. The unrelated HMP extension is unchanged. Extraction imports read-only pure helper classes/functions, never the old all83 exporter entrypoint.

The adapter imports no Three copy and creates no renderer, lighting, timer, polling, account feed or animation mixer. Parent supplies its existing compatible `createHangarCache` (THREE, fetch, texture leases and display lighting remain its inputs):

```js
import {
  loadTieSilencerCapability, addTieSilencerToCatalogue,
  createTieSilencerResolver, acquireTieSilencer
} from './assets/ship-hangar-tie-silencer/adapter.mjs';

const capability = await loadTieSilencerCapability({
  resolveAsset: projectAsset, // project-relative -> URL, e.g. /starwars/...
  expectedSha256: PINNED_CAPABILITY_SHA256, // work/.../inventory.json
  fetcher, signal
});
// Existing verified definitions normal form, using the exact shard above:
// {verified:true, sourceSha256, byId:{TIESILENCER:{id,type:2,unitPrefab}}}
const extended = addTieSilencerToCatalogue({catalogue, capability, definitions});
const resolveAsset = createTieSilencerResolver({
  capability,
  baseResolver: existingHangarAsset, // relative models/... or textures/...
  addonResolver: projectAsset       // project-relative assets/... path
});
const cache = createHangarCache({THREE, resolveAsset, fetch:fetcher, lighting});
const lease = await acquireTieSilencer({
  capability, definitions, cache, signal, detail:'original'
});
parent.add(lease.object); // parent alone supplies uniform stage/camera/render loop
// Later: detach/release only this borrowed clone; signal abort does this too.
lease.release();
// Only the cache owner, after ALL leases and pending builds settle:
await cache.destroy();
```

`loadTieSilencerCapability(options): Promise<deep-frozen Capability>` checks the caller-pinned descriptor bytes, fixed schema, exact source revision/identity, model content pin and dependency commit. `getTieSilencerRecord({capability,definitions})` returns the exact immutable old-compatible model record. `addTieSilencerToCatalogue(...)` returns an immutable shallow extension preserving every non-target record by reference; exact reapplication is idempotent, conflicting target records reject. `createTieSilencerResolver(...)` returns `(relativeFile:string)=>URL|string`, routing only the new GLB/two PNG paths to the add-on; all other old requests pass through unchanged, including shared textures. It rejects absolute/traversal paths.

`acquireTieSilencer(...)` returns `Promise<{object:Object3D,record,omitted,staticReferencePose:true,release():void,disposed:boolean}>`. A compatible injected cache checks original GLB SHA/bundle/prefab and every texture hash. Adapter additionally requires the complete hull mesh and exact native shader SHA/material/position/normal/UV inputs. It rejects PBR/other-hull fallback, wrong definitions, type, prefab and shard. Pre-abort rejects; abort during build cannot attach a late object; post-load abort detaches/releases this clone. Release is idempotent and never disposes parent/shared geometry, materials or textures. Shared cache may finish its already-started build after cancellation: parent must settle pending acquires before destroying it. No hardcoded origin or root hosting assumption exists in the package; loopback paths in fixture tooling are review-only.

## Checks and review evidence

Run serially:

```
python -B -m unittest discover -s tests -p test_ship_hangar_tie_silencer_source.py
node --test tests/ship-hangar-tie-silencer.test.js
node tools/ship_hangar_tie_silencer_browser.mjs
git diff --check
```

Three Python source tests and three JS adapter tests pass. Original raw mesh positions/normals/UVs and winding are checked exactly, all hierarchy transforms are checked, and independently evaluating native renderer world vs exported hierarchy produced maximum position/normalized-normal errors **0** across all 2,648 vertices. A uniform parent scale 2.5 preserved those results. This is reference-pose geometry evidence, not native animation proof.

The isolated browser uses the actual pinned cache/material modules from the read-only other checkout, original full-resolution textures and one renderer. Desktop 1280×800 and mobile 390×844 show the complete textured hull; `desktop.png`, `rear.png`, `mobile.png`, `browser-proof.json` and `numeric-proof.json` are under `work/ship-hangar-tie-silencer/`. Disabling only the diffuse texture as a temporary labelled diagnostic changed 61,756 presented pixels, proving actual texture contribution; it was immediately restored. Actual leases reused geometry/materials; abort/reentry detached only the owned clone; final cache/GPU geometry/texture counts were zero and a parent sentinel was not disposed. All requests were same-loopback `/starwars/` GETs, no API/helper/external traffic; zero browser errors. Fixture server/browser stop in `finally`, recorded in `fixture-stopped.json`.

The parent alone measures actual owned-ship coverage after integration. This pass proves one exact definition/prefab capability, not access to the held accounts or the aggregate fleet count.
