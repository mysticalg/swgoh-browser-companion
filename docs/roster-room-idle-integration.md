# Roster Room original native idle integration

This opt-in provider retains original weighted native skins and applies the immutable source idle package. Static source poses remain the default. The scene, layout, room controller, renderer, account feeds and deployment are not modified by this change.

## Parent integration

Create `createRosterRoomSourceProvider({...existingOptions, animateNativeIdles: true})`. The immutable `assets/roster-room-animated-idles/` directory must be served beside the source-evidence directory under the same origin/private prefix. `nativeIdleBaseURL` may explicitly select that same-origin directory. No game/API requests are made.

Acquire normally: `await provider.acquire({...entry, animationIdentity: stableDefinitionOrAccountInstanceKey}, {signal})`. Do not generate a changing identity each poll. The deterministic phase is an application presentation choice, not native controller state.

A dynamic lease must pass ALL guards:

```js
const r = lease.animation?.sourceReceipt;
const dynamic = lease.pose?.verified === true && lease.pose.baked === false
  && lease.animation?.verified === true
  && r?.schema === 'roster-native-idle-lease/1' && r.verified === true
  && r.modelSha256 === lease.modelSha256
  && r.sourceCycleSha256 === lease.pose.sha256
  && r.catalogueSha256 === '6488ee6e1c84dd23e3b3ee4975e1b7da1ef9bd835f33bb73ea64006eeb0adfae'
  && r.originalWeightedSkinRestored === true
  && r.matrixSpace === 'original-unity-prefab-local'
  && r.binding === 'exact-source-transform-ids';
```

The frozen receipt also pins basis receipt, prior source-pose and original bundle hashes. It is emitted only after matching the exact variant and actually restoring its positive-weight original source positions/inverse binds. `pose.sha256` identifies the idle metadata, not the previous static-pose file. The legacy pose hash remains `pose.legacyPoseSha256`.

The parent is the sole clock:

```js
lease.animation.setVisible(isVisible);
lease.animation.setPaused(isPaused);
lease.animation.setReducedMotion(reducedMotion);
lease.animation.update(deltaSeconds);
```

`deltaSeconds` must be finite and nonnegative. Paused/hidden/reduced-motion actors do not advance time. Reduced motion holds an original sampled frame; it does not synthesize a pose. `seek(nonnegativeSeconds)` is available for deterministic inspection. No timer, RAF or AnimationMixer is created. `getDiagnostics()` reports source frame, elapsed time, phase, pauses, source limitations and envelope; `lease.release()` disposes the player and its private skeleton exactly once. Parent should release leases on scope cancellation and stop its own clock before changing room. `animation.dispose()` alone is idempotent but does not release the model lease.

Unsupported cycles keep the existing verified static native pose with `pose.baked === true`, no `animation`, and `animationUnavailable: {reason}`. Do not reject or hide these characters because they lack a moving source. The entire collection remains represented.

## Matrices, geometry and scale

The adapter binds original Transform IDs to exact export node indices and native names. It copies original matrix columns, including native quaternion/Euler semantics already evaluated by the producer. It does not decompose these into Three TRS. Every original rest local is applied before changing source-frame columns. The existing normalization prefix is composed once as N * inverse(M), preserving the one original handedness reflection and per-model proportions. SkeletonUtils clones have independent skeleton matrices and player state while sharing template geometry/materials.

Original weighted source positions and inverse binds are restored from the exact hash-pinned source inputs before any dynamic admission. The legacy Mandalorian 53912c model is permitted only after this actual restoration; it is not silently exchanged for the distinct corrected 9b73 model. Original rigid one-bone attachments require exact source proof and 100% single-bone weights. Source renderer-enabled channels remain bound to their original renderer nodes.

Normals are regenerated from restored original positions. This is an explicit display qualification, not original native packed normal/shader parity. The parent retains material/output/lighting ownership.

## Body packing and motion envelopes

`lease.bodyBounds` is `{verified:true, space:'export-local', min:[x,y,z], max:[x,y,z], sourceRef, coverage, ambiguousIncludedRenderers, excludedPropRenderers}`. It is measured in the same original export-local frame as anatomy BEFORE outer scale, facing yaw and scene placement. Static bounds use every current native-pose body vertex. Dynamic bounds conservatively include EVERY emitted source-frame body envelope. Only source-semantic `role:'prop'` meshes are excluded. Ambiguous or mixed geometry is included conservatively and named in diagnostics; no guessed shoulder ratio or mesh-name-only body exclusion is used. Every original mesh, weapon and prop remains rendered.

`lease.animationEnvelope` supplies separate FULL geometry/prop `min/max`, plus `.body`, `.space`, `.frames`, `.coverage` and `continuousAnimatorClaim:false`. Parent transforms these bounds by the actual outer scale/yaw/placement. The full prop envelope remains appropriate for camera/clearance even when shoulder packing uses the body envelope. Bounds are conservative display clearance, not native collision geometry. Positive influence bounds are transformed at every emitted source frame; no five-reference-frame shortcut. A 0.0001 bound-only tolerance does not move feet or vertices. Fixed-world meshes retain full-cycle local culling bounds; moving mesh transforms disable mesh frustum culling to avoid false disappearance. Parent may apply tighter actor-level culling with the supplied full envelope.

This body-box envelope can exceed exact per-frame body surface width, especially for raised arms. It is not a claim that an AABB gap of zero proves anatomical shoulder contact. Parent layout owns crowd packing and must preserve readable faces and safe body overlap.

## Loop and memory policy

Twenty-two catalogue cycles have an original source endpoint seam above 0.01 native units. They remain static by default with reason `native-idle-original-loop-correction-unavailable`. `allowNativeIdleLoopSeams:true` is an explicit inspection option; it does not fix a seam and must not be called native loop-pose correction. Playback uses the source producer's held emitted frames, without invented interpolation/offsets/loop smoothing. Full Animator/finger/transition/controller parity is not claimed.

Default total provider budget remains 512 MiB. Opt-in divides it into 384 MiB estimated model geometry/material/texture storage and 128 MiB decoded source matrix payload. `nativeIdleMaxBytes` can change the bounded split. Idle store serializes loads and evicts unreferenced payloads; template/player references protect active data. `diagnostics().estimatedCombinedBytes` sums these explicit estimates; JavaScript object overhead and Three's renderer-global caches are not exact allocation measurements. CPU/model budget failure leaves an honest static source pose where available. Normal default static creation adds no idle requests.

## Verified scope and tests

The explicitly authorized held fixture `handoff-final-idle-status.json` contains a confirmed union of 214 characters. The opt-in audit admitted **188 moving native cycles, 26 honest static source poses, zero missing/pending actors**. This is held snapshot coverage, not a promise about future unlocks or 309 owned units. The immutable catalogue contains 309 moving-source records and 42 source-blocked models across 351 definitions/models.

The 26 held static actors comprise 13 uncorrected original loop seams, 11 original skin/attachment gaps, Anakin target mapping and Princess Leia attachment hierarchy. Exact definition/reason rows are in `work/roster-room-idle-integration/collection-coverage.json`. The separate source skin recovery producer owns those missing inputs; this integration does not fabricate weights.

Focused tests compare original native probe vertices on Han, BB-8, Mandalorian and B1 at multiple source frames. Worst deviation was 2.05e-7 native units. Tests prove actual weighted-vertex motion, original relative body scale, source-frame envelope containment, private clone skeletons, pause/hidden/reduced motion, repeated teardown, cancellation during source payload load, catalogue substitution refusal, CPU-budget static fallback and source-semantic body/weapon preservation. Existing static provider/source tests remain passing.

The isolated Edge GPU test uses the same real provider/skins and actual embedded textures: 31,137 changed pixels across four native rigs, no browser errors/API requests, 13 draw calls/20,233 triangles. After release the provider has zero geometry/payload leases and the renderer returns to its independently measured baseline (zero geometry, one renderer-owned Three DFG LUT texture); renderer/context teardown then follows. That global lookup texture belongs to Three, not the provider.

Run:

```powershell
node --test tests/roster-room-idle-integration.test.js tests/roster-room-provider.test.js tests/roster-room-source-provider.test.js
node --test tests/roster-room-idle-integration.browser.test.js
$env:ROSTER_ROOM_IDLE_CACHED_STATUS = Join-Path $env:LOCALAPPDATA 'SWGoHBrowserCompanion/private-hosting/handoff-final-idle-status.json'
node --test tests/roster-room-idle-integration.test.js
```

The last opt-in test reads the held fixture only, never contacts a game service, and writes only model/definition/reason coverage. No account payloads or credentials belong in source evidence.

## Missing original lightsaber blade evidence

Vader, Yoda, Old Ben and Jedi Knight Luke retain their original hilt meshes/materials. Their native idle hierarchies contain ACTIVE original blade VFX children with Outer_Glow/Inner_Glow, but the current GLBs have ZERO exported bindings and ZERO blade meshes/materials for those VFX nodes. No renderer-enabled idle track is hiding an already exported blade. Original blade VFX component/render program, textures and attachment transform export are the missing dependency; this provider does not create cylinders, guess offsets or force source visibility. Exact source paths/IDs/hashes are in `work/roster-room-idle-integration/lightsaber-source-gap.json`.
