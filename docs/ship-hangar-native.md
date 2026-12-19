# Original Imperial ship exhibition package

Base: `f15192b719275a01b3f59ba4a8bf950639652b6a`. Additive branch `codex/ship-hangar-native`; no parent application, account, scene, provider, navigation, authentication, cache-installation or deployment edits.

This is a functional source-asset importer/view and owned-fleet projection, **not integrated into the live app**. It exports all **83 locally cached original ship prefabs**, preserving original rigid hierarchy/reference shapes and source units. **82 hulls have supported body shader programs**. `unit.ship_hmp_droid_gunship_pre` uses `Custom/MatCap/Master Lit` rather than `Master Lit Ship`; it remains unavailable in owned projection. Its original asset is supplied for future exact shader work, never displayed with the GLB transport PBR material. No all-game or current-account ownership claim follows from these 83 assets.

The local thin roster catalogue contains **70 SHIP definitions, zero certified UnitDef→prefab joins**. The authoritative read-only ship projection/table has not been transferred. `coverage.json` lists every pending definition ID. Do not infer joins from portraits, strings, crew, hull similarity or the synthetic fixture. Parent must inject its actual native UnitDef `unitPrefab` table and confirmed ship rows. The reported **87 ownerships/8 accounts** are a separate, unmeasured real scope here; unique count and actual model coverage must be measured by primary after that join. This package already loads any source-available matching model without an 8/20 fleet cap.

## Native room and geometry

Original cached bundle `env_empire_hangar_pre`, SHA256 `72dfdb6cd01b6d3c093d01c9fd08291561871375c0f197052043c783f3c25b98`, is an **Imperial combat hangar**. It is used as the Death Star-style architectural setting requested by the human, with APP-authored fleet exhibition layout/cameras. It is not claimed to be a native Death Star home/fleet hangar. Cached `env_space_deathstar_01_pre` is a space candidate, not proof of an interior; no substitute geometry was invented.

112 original architectural/marking/floor renderer instances retain original hierarchy world transforms, textures and lightmap bindings. 14 particle/distortion/sun decorative renderers are explicitly omitted (exact IDs in `room/source.json`). Room Light and EnvironmentComponent data are retained, not asserted as a reproduced Unity lighting engine. Floor GameObject `1218079085136896265` references original built-in Quad mesh `10210` from installed `SWGoH_Data/Resources/unity default resources`; its file hash, original prefab transform and material are pinned. This resolves a real missing external mesh rather than creating a guessed floor.

The floor uses original Legacy Additive program/material/texture with an explicitly **APP-provided white COLOR input**, no-fog/non-soft-particle variant. Native absent-channel stream defaults are not proved. The original floor texture contains architectural reflection/ground imagery: **no dynamic ship reflection, landing/contact shadows or native reflection pipeline is claimed**. Source native lightmap atlas multiplication is executed for supported architecture; no universal Classic NPC or Modern stage scaling is applied.

All 83 ship source renderers are rigid MeshRenderers, including animated-part reference transforms where present. Their original attachments, weapons and proportions are retained. No HumanAvatar retargeting or corrected Mando skin is involved. Generic Animator/Avatar/controller pointers and ShipUnitPresentation settings are preserved in per-model receipts, but **no combat/default-state, docking, landing gear, thruster loop or idle animation is enabled**. Reference-pose suspension is an APP exhibition policy. `_shipDetailScale`, pack/unlock/prebattle scales are not a common physical size contract and are not applied.

Source→display: `p = Fz * inverse(prefabRootWorld) * rendererWorld * originalMeshPosition` for ships; room uses reflected local geometry and `Fz * originalWorld * Fz` per node. `Fz=diag(1,1,-1,1)`, reversed triangle winding once; original Unity UV numbers are retained. No model height normalization, cropping, source mesh edit, canonical metre claim or silent world shrink. TIE height is ~1.4074 source units; Executor length ~139.7450. Capitals and bay overflow receive explicit separate **outer-preview** berths with scale 1. They do not fit the native bay simply because a camera can frame them.

Mark VI has an uppercase `VI` root GameObject but an original lower-case prefab container. Export resolves the exact original container→root object pointer, not approximate name matching. Each receipt pins source bundle, original mesh IDs/hashes, original bind-pose hashes, source bone pointers (none weighted), model hash, material/shader/texture hashes, native presentation and bounds.

## Material/output contract

`ship-hangar/materials.mjs` translates recorded native compiled D3D equations for Master Lit Ship's eight no-hologram/no-stealth fragment variants, original additive, lightmap/tile/tint/emissive, haze, transparent tint and no-fog programs. Source disassembly/parsed property/state tables are under `shader-source/`. Source cull/depth/blend factors are used. Unsupported programs return null; transport PBR is never admitted.

Ship light evaluation uses source SH-constant Gamma conversion, Lambert key and native rim formula with explicit **APP display ambient/key inputs**, zero point lights. It is not a captured native light-probe/global/backbuffer state. Parent can inject those display light values. Source view-normal matcap coordinates require the source Fz convention, no hidden per-hull scale or nonuniform parent transform. Source lightmaps decode `rgb * alpha * 5`, material multipliers/emissive follow compiled instructions. Full SH/probe, fog/soft particles, engine instancing and original backbuffer parity remain unsupported.

PNG textures are original decoded full-resolution base levels, SHA deduplicated. Original serialized texture hashes, sizes, formats, mip counts, wrap/filter metadata are in GLB extras. Runtime uses `NoColorSpace`, one upload Y flip, no premultiplication/color conversion, raw/Gamma arithmetic and no automatic shader output encoding/tone mapping. **Parent must compose into its reviewed raw/Gamma output pipeline; do not modify shared renderer globals from this package.** The fixture explicitly selects raw output for its isolated renderer only. Original compressed mip chains are not exported; overview resize (512 max by default) and linear base-level filtering are labelled APP resource policy. Inspection reloads original base resolution, with no geometry/detail reduction.

Native ship additive flame shaders require interpolated COLOR, absent in serialized source meshes. Those optional draw bindings are omitted with diagnostics; no invented white ship glow. The shared static extractor also omitted two optional `ywing_comeuppance` flame renderers; their exact original mesh proofs remain in its receipt, and no flame capability is claimed. This does not disable the original hull. Floor white input is separately declared APP display policy, not used to claim original engine input parity. Nested original serialized 64-bit pointers in source receipts require lossless integer parsing if inspected in JavaScript; executable binding keys and source mesh IDs are strings, and runtime admission uses content/prefab hashes, not rounded nested pointers.

## Parent consumption

Import `projectOwnedShips` from `ship-hangar/projection.mjs` and `createHangarCache`, `createShipHangarView`, optionally `attachHangarControls` from `view.mjs`. Pin `artifact-manifest.json`/catalogue bytes in the parent transfer manifest; actual GLB/texture requests are SHA256 checked, including exact prefab and source bundle proof. Hash substitutions fail, not same-name fallbacks. Code hashes normalize CRLF to LF; native/exported asset hashes always use exact bytes. Resolve private assets relative to `assets/ship-hangar/`. No request leaves the injected asset resolver, every generated request is GET with omitted credentials.

Normalized injected definition contract (parent proves these from its original source, not message inference):

```js
definitions = {verified:true, sourceSha256:'<native definition table hash>', byId:{
  '<exact base ID>': {id:'<same exact ID>', type:2,
    unitPrefab:'unit.ship_<exact native key>_pre', name:'...',
    categories:['role_capital' /* where actually present */], crew:['<source crew IDs>']}
}};
accounts = [{accountId:'opaque injected scope key', confirmed:true, complete:true,
  partial:false, revision:'<parent revision>', sourceGeneration:'<parent generation>',
  units:[{definition:'<exact base ID or base:rarity suffix>', instanceId:'<confirmed instance>',
    locked:false, stars:1 /* integer 1..7 */}]}];
const projection = projectOwnedShips({catalogue, definitions, accounts,
  scope:{mode:'selected', accountIds:['...']}}); // also account/accountId, all
```

These are **new adapter fields**, not a claim that raw game/feed fields have these names. Parent is responsible for authoritative complete confirmed roster projection, generation ordering and persistence. Zero-star/locked rows do not prove collection; crew/characters are not ship ownership. Duplicate/unknown/partial input fails closed. Multiple accounts owning the same exact base ID become one displayed ship with several owner receipts; different variants remain distinct. Missing native assets/shaders remain counted owned with an explicit unavailable reason. No model is created from an icon/card/proxy, and switching scope never evicts ownership from the server.

```js
const cache = createHangarCache({THREE, resolveAsset, fetch:privateStaticFetch,
  overviewTextureSize:512, lighting:explicitAppDisplayLights});
const view = createShipHangarView({THREE, catalogue, cache, parent:existingSceneRoot,
  layoutOptions:{bay:sourceUnitBay, accept:parentGeometryReservation}, onStatus});
await view.setProjection(projection, {signal});
view.setZone('hangar'); // 'outer-preview', 'fleet' are explicit views
view.frame(existingCamera); // or {definition:exactOwnedBaseID}
await view.inspect(exactOwnedBaseID); // original base textures, then frame camera
view.setPrivacy(true); // cancels/stales loads, clears fleet, hides room
view.setPrivacy(false); await view.setProjection(newConfirmedProjection);
view.cancel(); // invalidates generation and releases fleet leases
view.dispose(); await view.settled(); // await ALL obsolete/current jobs
// cache owner, only after all views/loads release:
await cache.destroy();
```

Parent supplies THREE, one existing renderer/context/camera/render loop, confirmed identity/scope and ordinary input controls. No renderer/context/mixer/timer/poll/account fetch/store is created by the runtime. It is static/reduced-motion by construction. Optional control wrapper creates/disposes only the injected control instance, disables damping and does not start another loop. Parent can freeze/disable controls on modal/privacy. Reentry creates a new view with the same cache or resubmits after privacy; destroyed views cannot resurrect.

Default APP layout uses native AABBs, margins, a source-geometry floor-ray predicate and separate overflow berths; fixed nine-point samples are a conservative exhibition check, **not a full swept-volume navigation/contact solver**. Primary should supply its actual bay reservations and stage mapping. Any stage factor is uniform outside this source-local package and must also scale bounds/clearance/camera. Supported controls never rescale individual hulls. Capital classification comes from the injected exact category; geometric oversize also overflows regardless of category. No arbitrary ship count cap.

Cache shares source geometry/material/texture resources and concurrent loads. Views clone only scene nodes and hold refcount leases. Disposing a view does not dispose parent/shared assets. Cache destroy rejects active leases/loads; explicit owner destroy frees created resources only. Obsolete shared fetches may finish into reusable cache, but generation guards prevent scene admission. Privacy never starts new loads. No original or parent material is overwritten, and no install/cache file is changed.

## Verification / reproducibility

Serial source exports: `python tools/ship_hangar_source.py ...` (bounded discovery), `python tools/ship_hangar_shader_source.py`, `python tools/ship_hangar_export.py`. All outputs are namespace-guarded or fixed to this package. Export uses the existing read-only native geometry functions, pinned by hash in artifact manifest. Source binaries remain in original installation/cache; no game process is executed.

Focused checks:

```text
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -p test_ship_hangar_native.py
node --test --test-concurrency=1 tests/ship-hangar-source.test.js tests/ship-hangar-projection.test.js tests/ship-hangar-lifecycle.test.js
python tools/ship_hangar_report.py
git diff --check
```

Python scalar checks replay every exported vertex for six original diverse source prefabs (TIE, X-wing, Falcon, Imperial shuttle, Executor, Negotiator) against independent scalar transform evaluation, inverse-transpose normals and exact original UVs. All 83 content/source/texture identities, finite buffers and distinct sizes are checked. Native compiled fragment replay covers 192 samples/eight variants with f32 instruction interpreter; numerical error is reported in `work/ship-hangar/shader-numerical.json`. The browser additionally tests the actual material factory for all eight variants against native instruction replay, with both float GPU and presented canvas-byte readback (`gpuProof` in browser report), before rendering the original fixture. These are source static/math checks, not Animator/full engine/docking parity.

Local fixture: `node tools/ship_hangar_fixture_server.mjs`, then `node tools/ship_hangar_browser.mjs` serially (Chrome SwiftShader, one browser). GET-only whitelist server binds loopback and exposes only this package and Three; no helper/API/game routes. Five explicit **synthetic definition joins** display actual original TIE, X-wing, shuttle, Falcon and full-size Executor. Synthetic A/B ownerships deduplicate 7 ownerships→5 hulls. Frames: `work/ship-hangar/hangar.png`, `tiefighter.png`, `mfalcon.png`, `executor.png`, `privacy.png`, `reentry.png`; `browser-report.json` records layout, source units, omitted effects, local requests, errors and zero resources after teardown. The architecture's built-in static Imperial shuttle is source scenery, not counted as an owned model. Camera/layout/display lighting are APP-authored. Stop server after use; no root build or deployment required.

Package inventory: 83 GLBs +83 detailed model receipts; original room GLB/source receipt; deduplicated PNGs; shader source catalogue/ASM; slim source catalogue/coverage/artifact hashes; three runtime modules; four source/report tools + fixture tools; three JS suites + one Python suite; fixture/evidence. Remaining boundaries: exact primary UnitDef join and real account scope coverage, one unsupported HMP body shader, omitted optional FX, docking/idles/landing state, source engine default color stream and original dynamic reflection/global lighting. A rendered original exhibition is delivered; an automatically populated live owned hangar remains primary integration work.
