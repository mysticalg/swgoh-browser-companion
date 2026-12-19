# Original Roster Room lightsabers

The functional pilot is `createConstantBladePlayer` in `assets/roster-room-native-weapons/constant-particles.mjs`. It renders the original red Vader, blue Old Ben, short green Yoda and green Jedi Knight Luke effects on their exact current native models. It uses their original bolt texture, material, particle colors, two glow layers, source transforms and ignition/off curves. The character GLBs/skins, body proportions and animations are unchanged.

The particle strips are **source-derived reconstruction**, not a claim of original Unity CPU vertex bit-parity. The original fragment instruction sequence and RGB-only blend are independently GPU-checked. Original dynamic `TronTrailRenderer` strips, other/random/shape/variable particle branches and all other characters' blade playback remain unavailable. A recovered asset is not silently declared enabled coverage.

## Pinned input and coverage

`source.json` SHA256 `f70a129311151770ef32138a4b2e446b1461b45ee482e3bd1af368f891bcfdb1`; `audit.json` SHA256 `5c889c857054933493cb031a5a0cfab65eadf0b9d46c34972e5481af07feec86`. Constants are also exported from `library.mjs` for the owner's authenticated asset resolver.

The read-only extractor validated all351 current model/source-bundle hashes against `assets/roster-room-source-evidence/catalogue.json`. Its bounded name predicate finds148 `vfx_swd_saber` candidate transform roots in94 models; nested/dual roots are retained individually, not counted as148 independent playable blades. No match is a bounded audit result, not proof that no differently named effect exists. Only the following four models currently have complete source-effect/material/texture/curve delivery and functional admission:

|Model|Native definition|Model SHA256|Effect root transform ID|
|---|---|---|---|
|vader|VADER|8a75cc76d67cd88d39c41977eb62ca976f58c4542740493e6acb643117f8ae8b|-2685679125558897876|
|obiwanep4|OLDBENKENOBI|21da9d6c6e24a7448972258c6c0fbb6da4ed34f1202009b09b67a17587ce0483|7134952744569474886|
|yodagrandmaster|GRANDMASTERYODA|53635cf99d99b969203bdba4e54a18c71f08721f06ed148e1f01f87b987920b1|7109327925164059135|
|luke_jediknight|JEDIKNIGHTLUKE|66c7c7851979f33fc94c472033da839fd377ec9f9710d4d4a0cd380ce516cce5|3154697947422109484|

Source provenance retains CAB object IDs, original raw object hashes, exact source node TRS matrices, all ancestor IDs, component trees, original shader programs/render states, original particle/gradient/renderer values, textures and ignition/off animation curves/events. Particle and sprite renderers coexist in these prefabs; the sprites have null sprite references. The rendered blade comes from the ParticleSystemRenderer, not a missing static blade mesh.

Reproduce original asset recovery serially, with the installed cache read-only:

```
python -B tools/roster_room_native_weapons_source.py
python -B tools/roster_room_native_weapons_source.py --audit
```

Only the new weapons assets/work namespaces are writable. The audit reads source bundles without loading the full animation dependency. Original textures/programs are immutable package bytes, not generated art. No account data or game requests are used.

## Supported geometry and source semantics

The bounded branch requires active original prefab/ancestor flags, enabled particle/renderer, autoplay original ignition clip, point emission (Shape disabled), constant lifetime/speed/size/rotation/rate, zero gravity/delay/distance emission/bursts, Local simulation (`moveWithTransform=0`), Shape scaling (`scalingMode=2`), stretched billboard (`m_RenderMode=1`), zero camera velocity scale/pivot/flip and the original legacy additive material. Unknown modules/parameters return a typed unavailable reason; nothing is forced active.

The original four use10 births/sec,0.20000000298s lifetime,0.00999999978 source units/sec, outer width0.19499999285 and inner width0.04500000179. Vader/Ben/Luke source LengthScale values are−7.30000019/−30; Yoda's are−5.5/−22. Original gradients/alpha keys and legacy ignition/off curves are evaluated. Auto random seed does not invent randomness: the admitted modules have constant deterministic values and no random shape/rotation input.

For the reconstructed strip, width is source size multiplied only by the explicitly supplied room conversion. Signed stretch is `width*LengthScale + speed*VelocityScale`. A negative source length extends the strip forward from its moving particle; the original texture U spans its length and V its camera-facing width. Births retain local ages; current emitter position/rotation carries all particles. The vertex preparation/UV convention is the documented-semantics reconstruction boundary, not an original CPU replay claim.

Importantly, Local simulation does **not** inherit animated hand velocity. The initial prototype incorrectly treated the serialized field as World, and real idle-motion capture caught reverse streaks; that prototype was corrected before delivery. Unity documents the distinction between [local/world simulation](https://docs.unity.com/en-us/engine/6000.5/script-reference/unityengine/particlesystem/mainmodule/simulationspace), [stretched billboard renderer settings](https://docs.unity.com/en-us/engine/6000.0/manual/visual-effects/particle-systems/particle-system-modules/part-sys-renderer-module) and the [world-only inherited velocity module](https://docs.unity3d.com/es/2018.4/ScriptReference/ParticleSystem.InheritVelocityModule.html). These support the reconstruction; they are not evidence of identical native SIMD implementation.

Particle geometry is unlit and camera-facing. Original program output is `2*vertexRGBA*TintColor*MainTexRGBA`, with alpha saturated; original blend is SrcAlpha+One, RGB writes only, LEQUAL, no Z-write, CullOff. No bloom/exposure fitting, replacement cylinder, manual grip offset, color-by-alignment, added sRGB encoding or anatomy normalization is performed. The legacy no-fog/no-soft shader branch is explicit for the authored roster display; native Home/global soft-particle/fog parity is not implied.

Positive native MaxParticleSize values are retained but the pilot does not exercise close-camera viewport clamping. Yoda's short off clip contains LengthScale-to-zero channels but no MaxParticleSize-to-zero channels. Its source-derived residual is the tiny velocity term; the other three end with zero draw count. Do not add a false blanket hide to claim source off parity.

## Owner integration

The primary provider/main owns confirmed account scope/ownership, actor acquisition, original weighted skin, pose and room conversion. This package cannot select an account, issue requests, spawn a replacement actor or change a model's anatomy.

1. Verify the source/audit asset hashes above through the existing asset resolver.
2. Ask `attachmentFor({source,audit},{modelKey,modelSha256,rootTransformPathId,exportedSourceTransformIds})`. It picks the **nearest exact source transform-ID ancestor** present in the current original model bindings. No model/bone-name substitution is accepted. The returned `sourceLocalChain` contains the original matrices between that ancestor and the VFX root.
3. Resolve that exact exported source-ID bone/object in the existing dynamic/static provider. Compose its actual world matrix with each chain matrix, then the layer node's original local matrix. The result is supplied to `resolveEmitterMatrix({modelKey,modelSha256,effect,node})` each existing frame. The owner already applies its N*inverse(M), one handedness reflection and current native pose; do not repeat those conversions here.
4. Create the working player:

```js
const player = await createConstantBladePlayer({
  THREE, source, modelKey, modelSha256, rootTransformPathId,
  resolveEmitterMatrix, // exact source attachment -> CURRENT world matrix
  unitsToWorld,         // explicit original room/stage units, never human-height fit
  textureProvider, signal,
});
if (player.ready) actorEffectsHost.add(player.object);
// After existing native actor pose/matrix update, using the SAME clock:
player.update(deltaSeconds, camera);
```

`textureProvider(meta)` returns `{texture,pngSha256,release}`. Validate original PNG bytes; texture is raw NoColorSpace, original bilinear/Repeat/one-mip sampling, no generated mipmaps. Keep native texture orientation, no premultiplication/color conversion on decode. The owner may cache/refcount textures; the player releases its lease but never disposes a shared texture itself. The pilot is an exact example of texture and source-binding projection.

`player.object` can be under an existing effects host; generated world corners are transformed back into its actual parent space. One existing renderer and updater are used. No renderer/mixer/timer/poll loop is created. Call `setPaused`, `setVisible`, `setReducedMotion`, `playOff`/`playOn` and `dispose` at the existing view/actor lifecycle. Initial reduced motion holds the original fully ignited state without a flashing entrance. Hide/pause holds time, camera-facing geometry can still update. Abort, including late texture resolution, releases owned resources. Disposal is idempotent and does not touch the actor's skeleton/material/texture/mixer.

`diagnostics().last.bounds` is the currently rendered glow's **world** envelope. `renderedGlowRadiusSourceUnits` conservatively covers point movement, glow width, all original Hermite ignition/off curve convex hulls and signed stretch; multiply by `unitsToWorld` for the world reservation. Vader/Ben/Luke's pilot glow radius is about1.43983 source units. This is FX footprint, not anatomical height/body width. Keep weapons when computing displayed group spacing. For a full idle swept envelope, union these source-relative reservations along the existing exact hilt motion or sample the native cycle. `fullNativeFxBounds:null` honestly excludes unsupported moving TronTrail strips; do not add them to anatomy or pretend they are rendered.

`library.mjs` also retains the independent strict original-vertex-stream shader receiver for future native CPU replay. Its lack of such a stream does **not** block the functional source-derived constant player. Do not accidentally mount only that stricter diagnostic receiver and call the blade task blocked.

## Validation and scope

```
node --test tests/roster-room-native-weapons*.test.js
node tools/roster_room_native_weapons_browser.mjs
node tools/roster_room_native_weapons_pilot.mjs
```

The portable16 tests cover source bytes/identities/curve boundaries, nearest source-ID attachment, disabled/random branch rejection, signed dimensions and explicit room scale, Local moving/turning emitter (no reverse inherited streak), camera/pause/hidden/reduced-motion/off and late cancellation/shared-resource cleanup.

The independent original pixel-instruction interpreter versus float GPU output has maximum fragment error0 and native RGB-only additive blend error1.21e−8. The diagnostic texture quad screenshot is explicitly **not** a blade preview. The actual four-rig pilot uses the current real provider, original weighted skins and own idle cycles, original model/texture bytes, authored display lights/camera. It adds13,369 visible blade pixels, samples121 positions across each of four full source idle cycles, and checks2,096 generated particle attachments: maximum emitter-to-near-end distance0.00200008 world units (the original speed*lifetime motion), axis residual3.77e−7. Camera change, pause, hidden/show, reduced motion and original off curves pass. Eight texture leases release, geometry returns to0, provider/idle bytes to0; only the pre-existing renderer-owned DFG LUT remains until renderer teardown. No errors, external requests, game/API calls or account operations occur.

Evidence: `work/roster-room-native-weapons/pilot/00-hilts.png`, `01-blades.png`, `02-native-idle-motion.png`, `03-camera.png`, `04-original-off.png`, `proof.json`; independent shader proof under `work/roster-room-native-weapons/browser/`. `validation.json` records sanitized tests/proofs. This is a functional isolated pilot; actual full-app ownership/attachment/spacing/lifecycle integration remains with the primary owner. It does not claim all94 candidates are enabled, original trail/particle CPU bit-parity, current native battle state, or private deployment.
