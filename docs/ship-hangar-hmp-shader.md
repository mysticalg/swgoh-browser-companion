# Exact native HMP hull shader support

Base `adcaf3c673f56ac047020f88fc5e54858db5c182`, branch `codex/ship-hangar-hmp-shader`. This **additive functional capability** renders the original HMP hull and rigid prop with their two original materials. It changes no existing hangar/projection/cache/material factory, Modern shader, app/provider/account/navigation/renderer/output/deployment file. Primary retains actual owned-fleet mapping and mounting. This closes the specific source hull-shader gap (82 existing hull profiles + this exact HMP profile), **not a measured account-fleet admission or live integration claim**.

## Exact original identity

| Item | Pinned value |
|---|---|
| Original prefab / cache bundle | `unit.ship_hmp_droid_gunship_pre` / `ship_hmp_droid_gunship_pre` |
| Original bundle SHA256 | `a6fe967190bb9b3b27179166bcdc0487d283547928357a99cbc92ad6ce6b8570` |
| Existing original GLB | `assets/ship-hangar/models/hmp_droid_gunship.glb`, 202400 bytes |
| GLB SHA256 | `89e990c83951b7c78ff71b5f6e0195d596245e205f383c25180328e0855636e2` |
| Original shader | `Custom/MatCap/Master Lit`, object ID `-1043842495233122487` |
| Serialized shader SHA256 | `665ceb1db87150877f558de5fa1b62b56cfb09742935c1c55010a2952e1450ce` |
| Body material SHA256 | `fe563e2e16fe50c5b1bec8cd2a78725035be2305c9b1739a1fc92e76e835f0d8` |
| Prop material SHA256 | `3ca44618a96e8f748b74048d4137a39b4621cc15c9a59dd700d42153277aa945` |
| Exact rigid mesh names | `ship_hmp_droid_gunship_mesh`, `ship_hmp_droid_gunship_prop_mesh` |

Original source bounds: min `[-1.4309860468,-0.3929058611,-1.7623779774]`, max `[1.4427621365,0.3934490085,1.8285744190]`. Both original rigid parts, all 4814 exported vertices, original UVs/normals/index winding/source root units are retained. No source curve, skin, proportion, part transform or human-height normalization is introduced. The prior corrected Mando/other character rigs are unrelated. The original static reference pose is supported; no docking, combat, control or rigid-part animation is added.

No GLB/room/texture is duplicated. `manifest.json` pins all reused native assets and immutable code dependencies. Seven **used** distinct original PNG images are borrowed (MainTex/mask/matcap A/B across two materials); the eighth saved texture is ScanTex, unused by the admitted hologram-off stages and not fetched by this adapter.

## Original program proof and reuse

The original shader has 256 compiled vertex and 256 fragment variants. This task extracts only the four entries compatible with the saved HMP keyword profile plus both unresolved secondary-tint alternatives:

- vertex entries **162/194**: byte-identical DXBC, stored once; matched to immutable ship vertex entry **22** by exact instruction equality after named constant-buffer remapping;
- fragment **586** (secondary notint): matched to ship fragment **78** after named constant remapping and specializing that implementation's auxiliary global-transparency multiplier to **1**;
- fragment **618** (secondary tint): original alternative retained and tested under original HMP `_Tint2.rgb=(.5,.5,.5)`.

`source.json` includes the original serialized shader/pass/property/parameter/keyword tables, exact two materials, selected entry/DXBC hashes, binding tails and existing GLB document. Three unique original DXBC binaries/disassemblies are supplied. `equivalence.json` records canonical instruction hashes, constant mapping and 1024 varied independent native instruction replays. **These are not byte-identical Generic/Ship shaders.** They are instruction-equivalent after explicit named binding remaps/specialization for these exact original HMP profiles.

Remaps: HMP vertex `cb0[4]` RimColor→ship `cb0[3]`, HMP `cb0[6]` Brightness/RimPower/RimSign/IllumAmt→ship `cb0[5]`; fragment HMP `cb0[7].x` BrightnessB→ship `cb0[6].y`. HMP's output alpha is directly the product alpha (`mov o0.w,r0.w`). The reused ship implementation's auxiliary transparency is set to1, which preserves that original alpha; **no native HMP GlobalTransparency uniform is invented**.

The saved material has no `_GREENCHANNEL2_NOTINT` or `_GREENCHANNEL2_TINT` keyword. We do not guess Unity's active choice. Native tint alternative computes `s=saturate(1-2*mask.g)` and factor `2*s*Tint2+(1-s)`. Its original neutral Tint2 makes this factor1. Both original alternatives produced identical float32 outputs in 1024 varied samples (maximum observed error0), and both match the reused path. No supported material/keyword/uniform mutation beyond the pinned profile is inferred. The old invalid legacy `_LIGHTING_LAMBERT`/`_MATCAPBLEND_MULTIPLY` names are retained as source metadata, not treated as new active keywords.

Actual compiled VS reads only POSITION0, NORMAL0 and TEXCOORD0. Tangent, UV1–3 and COLOR appear in the broad input signature but are **not consumed** by these admitted stages. All used inputs are present in the exact model. Consequently **no adcaf missing-stream default, UV0→UV1 assumption or Generic/Human rig mapping is needed**.

The adapter imports the immutable `ship-hangar/materials.mjs` implementation rather than cloning or editing it. Its internal implementation bridge selects the proved ship branch and specializes its auxiliary alpha multiplier; returned material metadata identifies the original **Master Lit** shader/HMP provenance, not a false Master Lit Ship source binding. No PBR fallback is admitted or rendered.

## Source arithmetic, states and coordinates

Fragment arithmetic is original raw/Gamma numeric sampling: multiply MainTex RGB by interpolated native vertex lighting; apply red-mask-weighted `2*Brightness*MatCap`; multiply dual layer `2*BrightnessB*MatCapB` on the complementary red mask; apply `1+mask.b*IllumAmt` to RGB. Texture alpha/matcap alpha propagate unchanged into original blending. Original body IllumAmt1 and prop IllumAmt0 remain distinct.

Original state: **SrcAlpha / OneMinusSrcAlpha for RGB and alpha**, add operations, ZWrite enabled, LEqual depth test, back-face culling, colour mask RGBA, no alpha-to-coverage/stencil modification, Transparent queue3000. The factory retains these states. Primary owns ordering against the rest of its actual scene; `userData.nativeQueue` reports the native queue without changing scene-wide order or another room.

Native vertex lighting formulas are reused, with explicit **APP review display** constant SH ambient/key light inputs, native rim formula, zero native point-light colours and zero higher SH bands. These are legitimate declared display inputs, **not captured original room globals/probes**. Parent supplies finite `ambientLinear`, `keyColor` and `keyDirection`; direction is normalized by the reused implementation. Original RimColor alpha0 on both HMP materials is retained. `setDisplayLighting` can change only those declared APP inputs, never material colour/muscle/source pose.

Geometry contract is the immutable c3b8 source export: one Fz reflection/reversed winding, original raw Unity UV0 numbers; view-normal matcap XY follows that Fz/source-view convention. Source positions are not recentered/resized. Per-part transforms must remain original identity (the source rigid transforms are already baked); a positive **uniform outer** stage scale/rotation/translation is allowed. Reflected, sheared, nonuniform, nonfinite or altered per-part transforms reject. Moving/rotating the whole actor for parent display is app-authored placement.

Texture provider must return hash-qualified original borrowed textures with `NoColorSpace`, `flipY=false` after exactly one bitmap/upload Y flip, no premultiplication/colour conversion, original wrap and magnification filtering. The parent supplies sampler/cache policy, declares overview LOD versus original-base inspection and retains cache ownership. Original compressed mip-chain parity is not claimed; fixture uses original full-resolution decoded base PNGs with base-level filtering. MainTex and matcaps remain native raw/Gamma numeric texture roles, masks raw data; **no new sRGB conversion, exposure, bloom, fog or renderer output encoding** is applied. Parent must use its reviewed raw/Gamma compositing path. The adapter changes no renderer global, render loop, camera, context or timer.

## Small parent integration contract

Import `createHmpShaderSupport` from `assets/ship-hangar-hmp-shader/adapter.mjs`. Parent loads pinned receipt bytes through its private static cache and passes existing THREE and texture leases:

```js
const hmp = await createHmpShaderSupport({
  THREE, sourceBytes, equivalenceBytes,
  expectedSourceSha256: manifest.files['source.json'].sha256,
  expectedEquivalenceSha256: manifest.files['equivalence.json'].sha256,
  displayLighting: {
    ambientLinear:[.24,.24,.24], keyColor:[.65,.65,.68], keyDirection:[.4,.8,.3]
  },
  acquireTexture: async (nativeMeta,{signal,role}) => ({
    texture: verifiedBorrowedTexture,
    pngSha256: nativeMeta.pngSha256, // after actual byte verification by parent cache
    coordinateContract:'Unity-UV/image-flipped-once',
    release() { /* release this reference; parent remains texture owner */ }
  })
});
const token = await hmp.verifyModelBytes(existingOriginalHmpGlbBytes);
const capability = hmp.capability(token);
// Parent may admit only exact confirmed-owned UnitDef→prefab/model SHA matches.
const sourceContext = {
  coordinates:'c3b8-source-Fz/raw-Unity-UV0',
  profile:'original-HMP-authored-off',
  output:'raw-Gamma-no-extra-encoding'
};
const model = await hmp.createModel({token,parent:existingShipMount,sourceContext,signal});
// model.object: actual original two-part group, unit scale1. No renderer/mixer.
// Parent applies its native-unit fleet placement and owns account/scope/nav policy.
model.dispose(); // also model.cancel(); idempotent; removes own group/resources
hmp.dispose(); await hmp.settled(); // drain pending loads before cache owner teardown
```

`createModel` is provided because the old immutable hangar cache correctly omits unsupported HMP geometry. It parses only the existing verified original GLB, creates original BufferGeometry parts, installs both native materials transactionally and mounts only when ready. It neither edits that cache nor displays a temporary PBR/material fallback. No new model file/download is produced. Failed hash/context/texture/geometry or aborted loads never mount an actor. Private model bytes/tokens are snapshot-isolated; mutating returned geometry cannot mutate the verified source for a later model.

Alternatively `hmp.attach({root,token,sourceContext,signal})` accepts the parent's already-loaded exact original two-mesh geometry. Position/normal/UV/index bytes, draw groups and transforms are validated, not just mesh names. It creates an exclusive material lease, preserves original material references/arrays and untouched slots, and returns `restore()/cancel()/dispose()`. Another active lease rejects. Restore replaces only its own installed references and releases only created materials/borrowed texture references; parent geometry/materials/textures are never disposed. Abort/failed acquisition/disposal during an asynchronous load clean up reservations and resources. Privacy/account-switch/room exit should abort pending work and dispose model/attachment; reentry may reuse parent assets with a new lease. Static/reduced-motion operation needs no animation/timestep callback. Parent retains scene scheduling/identity/scope and the actual UnitDef join; the capability is **not ownership evidence**.

The old source catalogue/projection still reports HMP unavailable by design. Primary must consult this **exact prefab + model SHA capability** in its own admission/material routing and call the new creation/attachment hook. Do not blanket-enable every Generic Master Lit model or silently alter the old 82-profile policy. No other hull, Modern base shader712, transparent factory, minimap or account selector is changed here.

## Evidence and reproduction

Serial commands (low-thread Python dependencies already present; source installation/cache read-only):

```text
python tools/ship_hangar_hmp_shader_source.py
node tools/ship_hangar_hmp_shader_equivalence.mjs
python tools/ship_hangar_hmp_shader_manifest.py
node --test --test-concurrency=1 tests/ship-hangar-hmp-shader.test.js
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -p test_ship_hangar_hmp_shader_native.py
node tools/ship_hangar_hmp_shader_server.mjs
node tools/ship_hangar_hmp_shader_browser.mjs
git diff --check
```

Seven JS tests cover native replay, exact model/material/geometry admission, alpha/depth/cull state, wrong bytes/context/texture rejection, uniform/per-part stage checks, exclusive leases, abort/reentry/async disposal and shared-resource/material-array restoration. Two Python tests re-read original native bundle/materials/textures, scalar-replay all 4814 rigid vertices, compare original UVs/inverse-transpose normals and every original decoded PNG hash, and verify actual compiled input usage/state/keyword evidence. This is narrow HMP verification, not another 83/351-model audit.

One isolated browser fixture renders the actual original two-material body/prop in the unchanged original Imperial hangar and at inspection/reverse angles. It uses **39 local static GETs**, no external/helper/API requests and no errors. Native shader instruction replay (both original secondary alternatives) versus actual GPU output including original RGB/alpha blending gives maximum observed error **4.632589023501055e-8**; actual canvas readback differs by at most **one byte**. The synthetic shader probe records actual GL COLOR_CLEAR_VALUE: Three's premultiplied-alpha context premultiplies the requested fractional-alpha clear colour; reference blending uses that measured clear state, not a fitted shader correction. The native shader, pass blend state and error gates remain unchanged. This does not claim a captured game backbuffer.

Frames: `work/ship-hangar-hmp-shader/before.png` (unsupported/unmounted HMP control), `hmp-hangar.png`, `hmp-inspection.png`, `hmp-reverse.png`. Camera before/after hangar frame is fixed; review camera/lights and suspension placement are explicitly APP-authored, not a native docking sequence. `browser-report.json` / `gpu-numerical.json` record original hashes, both native reference outputs, float/canvas evidence, requests and lifecycle. Room materials remain identical; HMP references reach0 while shared texture disposals remain0 until their owner explicitly destroys them. Parent still owns source room reflections/lighting fidelity; no new dynamic shadow/reflection capability is claimed.

Inventory: additive adapter, original source/equivalence/dependency manifests, three unique native stage binaries/assemblies; three recovery/proof/manifest tools plus isolated server/browser tools; two test files; source/math/GPU/render evidence and this report. Remaining limits: exact pinned HMP static profiles only, neutral Tint2 specialization, APP display lighting/base-level texture filtering, no runtime keyword/whole engine/backbuffer claim, no docking/animation or authoritative account mapping. All old packages and live app remain untouched; no game process/account operation/publication. Owned browser/server are stopped after capture.
