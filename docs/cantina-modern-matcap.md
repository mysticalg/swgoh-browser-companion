# Original Modern Cantina MatCap 712

Base: `7a56f999f725f155e8eb9150d66595cd2c704750`. Additive package only; no existing source/runtime/material/player/renderer edits. This package does not gate the primary release or claim complete native frame parity.

## Coverage

The exact 15 Level2 bindings were checked against installed serialized source bytes. **14 bindings are supported with explicit draw context: 6 rigid and 8 skinned, including 10 of the 11 authored-visible draws.** Four authored-hidden supported draws remain hidden. The adapter never changes visibility, geometry, transforms, renderOrder, actor poses or bones.

| Renderer | Source material | Result |
|---|---|---|
|3523|130 rag|supported; authored hidden|
|3578 / 3696|52 / 50 saber totems|supported; original cloth+hologram programs; zero-SineSize specialization below|
|3633 / 3662|22 / 20 salvage|supported; authored hidden|
|3834|18 salvage|supported|
|4477|132 Jawa fingers|supported; authored hidden|
|4478|133 Gonk|supported; dual matcap|
|4479|128 protocol droid|supported; primary green tint + dual|
|4480|131 Jawa accessories|supported; green/blue tint + dual|
|4481|135 tool|**unavailable: original keyword selection unresolved**|
|4482 / 4485|132 Jawa body / hand|supported; both green tints + single|
|4483|134 Pyke|supported; blue tint + dual|
|4484|129 bartender|supported; dual|

All material/mesh IDs are `sharedassets2.assets:<id>`. Shader is `resources.assets:712`, `Custom/MatCap/Master Lit`, serialized SHA256 `020564c2fa7425c3db77a805a7614fb4fce0ec3719591ee01430125a4e16e795`.

Material135 has neither saved green keyword group. Four matching original fragment binaries (458/490/522/554) differ. Its primary tint is not neutral, so the adapter refuses it; it neither guesses a default keyword nor treats the saved editor float as proof of a runtime keyword. This is one visible remaining binding, not a whole-shader failure.

## Source and equations

`source.json` pins the source scene spec (`aa715118ac31d1cc748de516a9422d5859a219970299edff22589d33e4e6acd1`), installed Level2/sharedassets2/resources hashes, exact renderer/node/group/mesh descriptors, raw material hashes, properties, textures and state. No room meshes, character GLBs or textures are duplicated.

18 selected stage records reduce to 11 unique native DXBC binaries: VS34/150 and PS458/490/522/554/574/586/602/650/666. `programs/` contains their original binaries and D3DDisassemble output, plus the selected original parameter blobs. Parameter-name records retain byte offsets and following native int32 descriptors; common named bindings are retained separately. The extractor checks original material hashes against the pinned scene, rather than merely trusting names.

The bounded translator rejects unknown opcodes. `programs.json` transcribes those actual instruction sequences into GLSL; it does not approximate them with PBR or MeshBasic. Native operations include inverse-world/view-normal matcap lookup, separately transformed world normals, packed SH A/B/C with original nonlinear Gamma conversion, four point-light falloff terms, forward key light, original rim, primary/secondary green-channel masks, blue tint/emission, dual matcap alpha/mask equations, and the two totems' scan texture/screen/time hologram math. UV0 is consumed exactly as compiled; no invented texture-ST transform is added. There is no compiled fog path in these variants.

Native VS34 and PS586 are byte-identical to the corresponding immutable HMP 162/586 DXBC programs. The other variants are translated from their own binaries; the narrower HMP neutral-Tint2 specialization is not applied to Jawa's non-neutral secondary tint.

Both totem meshes lack COLOR0, but both original materials have `_SineSize.xyz == 0`. Every COLOR0-dependent term is multiplied by those zeros in VS150. The shader therefore uses a dead-input zero specialization; replay with zero, one and non-white finite COLOR values produces identical outputs. This **does not prove an engine fallback vertex color**, and any nonzero SineSize is refused. `_MorphAmt` is also the saved original zero; the hologram scan/opacity remains active.

Original pass: ForwardBase, Transparent queue, SrcAlpha/OneMinusSrcAlpha for color and alpha, Add blend, depth write on, LEqual depth test, back-face culling, no polygon offset/alpha-to-coverage. Parent retains scene sorting/order. The translator pads constant-buffer storage lengths for GLSL linking only; source addresses and equations are unchanged.

## Parent consumption contract

Import `assets/cantina-modern-matcap/adapter.mjs`. Pin `manifest.json` from this immutable commit; use its `files` hashes to load/verify `source.json` and `programs.json`. The adapter performs no fetch, account lookup, timer, renderer/context creation or animation update.

```js
const support = await createModernMatcapSupport({
  THREE, sourceBytes, programBytes,
  expectedSourceSha256: manifest.files['source.json'].sha256,
  expectedProgramSha256: manifest.files['programs.json'].sha256,
  acquireTexture, drawContext
});
const geometryToken = await support.verifyGeometry({meshId, bytes: originalMeshBytes});
const lease = await support.attach({object, rendererId, geometryToken,
  poseMode: 'owner-deformed', signal});
// onBeforeRender composes the previous callback, then asks drawContext for inputs.
// Or parent may explicitly call lease.update(frame).
lease.restore(); // also cancel()/dispose()/release(); idempotent
support.dispose(); await support.settled();
```

The original payload token is immutable and may be cached. Geometry/topology/group/UV and renderer/node identity are checked at attachment. Moving positions/normals are not rehashed every frame. Modes:

* `rigid`: original source positions/normals/UVs, no skinning.
* `owner-deformed`: ordinary Mesh with caller-deformed original-local positions/normals. No Three skinning occurs.
* `three-native-skin`: genuine SkinnedMesh, with the owner's existing source skeleton/bind matrices/weights. The vertex shader uses Three's existing skin chunks exactly once before the native shader instructions.

Both skin modes require `object.userData.nativeMatcapPoseLease.assertOriginalSource({meshSha256, rendererId, meshId})`. Parent must verify restored original positions, weighted skin, bind space, pose ownership and immutable payload association there. This is a trust boundary, not a new skin-restoration implementation. The adapter creates/disposes no skeletons, bones, mixers, geometries or skin leases. It does not infer compatibility from bone names. The fixture's b904/ea0 skin attestations do not certify every current production restored skin.

`acquireTexture(meta, {signal, role, materialId})` returns a borrowed lease with `{texture, pngSha256, coordinateContract:'Unity-UV/image-flipped-once', release}`. For native absent textures, `meta` instead contains `{id:null,property,sourceBuiltinDefault}`; return that exact `sourceBuiltinDefault` too. The source explicitly declares white Mask/Scan defaults. The fixture supplies the declared white semantic as a constant texture; it does not claim to recover native builtin texture allocation bytes. Original PNG hashes and original filter/wrap settings are guarded. Texture must be `NoColorSpace`, flipped once before upload, `flipY:false`. Release callbacks own caching; the adapter never disposes borrowed textures.

`drawContext({object, renderer, camera})` must return:

```js
{output:'raw-Gamma-no-encoding',
 coordinates:'Unity-local-LH/column-major/D3D-clip01',
 provenance:'specific source receipt or explicitly APP review inputs',
 named: { /* native names listed below */ }}
```

Finite float32 representable arrays are required. `packNativeConstants` maps saved/default material properties and original named parameter offsets, without arbitrary shader-global defaults. Required external names are `_LightColor0`, `_WorldSpaceLightPos0`, `_WorldSpaceCameraPos`, `unity_4LightPosX0/Y0/Z0`, `unity_4LightAtten0`, eight `unity_LightColor` vec4s, `unity_SHAr/Ag/Ab/Br/Bg/Bb/C`, `unity_ObjectToWorld`, `unity_WorldToObject`, `unity_MatrixV`; ordinary VS requires `unity_MatrixVP`, while hologram VS requires `glstate_matrix_projection`, `_Time`, `_ProjectionParams` and PS `_ScreenParams`. Matrix arrays are **column-major native source matrices**, not Three world matrices with the reflection applied a second time. `_Time = [t/20,t,2t,3t]` is injected physical time; the adapter owns no clock. Pixel viewport and native projection sign are caller inputs.

The reference fixture derives source world/view matrices by removing its single Unity-to-Three root reflection; converts Three projection depth to native D3D [0,1]; the translated final position converts it back to WebGL [-1,1]. The independent matrix test includes nonuniform object scale and a rotated view. This is not a copied ship-coordinate assumption. Parent must account for any outer stage transform in its own source-to-stage mapping.

**Output is raw native Gamma arithmetic.** No colorspace, output transfer, tone mapping, exposure, fog or bloom is appended by the shader. Do not add another sRGB encoding to this room-native fragment result. Parent owns its renderer/final compositing boundary and standard actors independently.

Attach composes/restores `onBeforeRender`, swaps/restores only source material slots, preserves non-target slots/visibility/order, rejects competing leases and transactionally releases partial loads on abort/disposal. Stop/reentry, walk conflicts, privacy and reduced-motion remain parent policies: release the lease or stop owner pose/time updates; this package has no perpetual work. No account-scope or ownership decision is made here.

## Global context qualification

`context-evidence.json` pins the existing f712 engine-global and 262 home-state receipts. Level2 has authored ambient sky/equator/ground values, intensity1, mode3 and a serialized zero ambient-probe array. Native home scene setup copies `ambientLight` through `SceneUtil.TransferToMainGlobalSettings`; the recorded original methods/order are preserved. Neither this fact nor the zero serialized probe proves currently packed forward-light/SH buffers after engine initialization or runtime overrides. The factory therefore requires actual confirmed values or explicitly labelled APP review values; it does not invent home SH or active lights.

The screenshots use fixed APP SH constant .18 and key .45 inputs, original source camera first, followed by an explicitly isolated APP NPC review camera. They are controlled before/after comparisons, not reference-game photographs, active backbuffer captures or a full output-parity claim.

## Validation and evidence

Run serially (no root build):

```
python tools/cantina_modern_matcap_source.py
node tools/cantina_modern_matcap_translate.mjs
python tools/cantina_modern_matcap_manifest.py
node tools/cantina_modern_matcap_browser.mjs
node --test --test-concurrency=1 tests/cantina-modern-matcap.test.js
git diff --check
```

The browser script serves only local GETs. Primary import uses the identical hash-pinned original scene/runtime/NPC assets in this checkout, without requiring or executing another checkout. One headless Edge/SwiftShader browser and one bounded server are closed in `finally`.

`work/cantina-modern-matcap/browser-proof.json` records:

* all12 unambiguous material profiles against original PNG samples; native f32 instruction replay versus actual WebGL float output, maximum fragment error **4.76837158203125e-7**;
* 24 transformed-normal/SH/point-light vertex comparisons, maximum error **5.960464477539063e-8**; several finite COLOR values confirm dead-input specialization;
* actual presented default-canvas native blend comparisons, maximum **one byte**;
* a real Gonk vertex through existing native pose updates, CPU weighted deformation and original VS replay versus the borrowed-skeleton GPU skin path, maximum **5.960464477539063e-8**;
*14 admitted bindings, all authored visibility preserved, non-target material identities unchanged, repeated restoration/reentry, zero shared disposals, zero retained texture leases, zero browser errors, zero external/non-GET requests.

`00-fallback.png`, `01-native-t0.png`, `02-native-t1.5.png` show the original scene at one fixed source camera. `05-npc-fallback.png`, `06-npc-native-t0.png`, `07-npc-native-t1.5.png` use one isolated APP review stage/camera and borrowed original Gonk/protocol geometry/skeletons without room occluders; no new skin player/mixer or body reconstruction is created. Full scene unchanged in the first comparison. The numeric canvas checks are in the JSON; the small04 screenshot is not a reference image.

Ten focused tests also reject receipt, texture, mesh, topology, UV, renderer and skin-mode substitutions; verify source parameter bytes, delivery hashes and deterministic transcription; and exercise pending-load disposal, abort, reentry, material-array restoration, missing globals and moving owner-deformed inputs. Numerical tolerances are declared in proof data; D3D driver FMA/transcendental bit parity is not claimed. Original DXBC instructions are replayed in the independent f32 interpreter; this does not execute a live game or assert whole-Unity Animator/renderer parity.

Inventory: additive `adapter.mjs`, `source.json`, `programs.json`, `context-evidence.json`, `manifest.json`, original selected `programs/*`; four uniquely named tools; one focused test file; this handoff; local fixtures, reference interpreter, proof JSON and screenshots under the owned work namespace. No existing packages or primary release files changed. Remaining concrete source gap: renderer4481/material135 runtime keyword selection; remaining context qualification: live SH/forward lights/overrides/final output transfer and parent current restored-skin receipts.
