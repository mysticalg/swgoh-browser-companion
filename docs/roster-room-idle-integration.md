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

The explicitly authorized held fixture `handoff-final-idle-status.json` contains a confirmed union of 214 characters. The opt-in audit admitted **198 moving native cycles, 16 honest static source poses, zero missing/pending actors** after the hash-pinned additive original-skin recovery integration. This is held snapshot coverage, not a promise about future unlocks or 309 owned units. The immutable catalogue contains 309 moving-source records and 42 source-blocked models across 351 definitions/models.

The 16 held static actors comprise 14 uncorrected original loop seams (including recovered Jango Fett), Anakin target mapping and Princess Leia attachment hierarchy. Ten previously static held units now have actual original recovered skin motion. Exact definition/reason rows are in `work/roster-room-idle-integration/collection-coverage.json`. The separate source skin recovery producer owns those missing inputs; this integration does not fabricate weights.

Focused tests compare original native probe vertices on Han, BB-8, Mandalorian and B1 at multiple source frames. Worst deviation was 2.05e-7 native units. Tests prove actual weighted-vertex motion, original relative body scale, source-frame envelope containment, private clone skeletons, pause/hidden/reduced motion, repeated teardown, cancellation during source payload load, catalogue substitution refusal, CPU-budget static fallback and source-semantic body/weapon preservation. Existing static provider/source tests remain passing.

The isolated Edge GPU test uses the same real provider/skins and actual embedded textures: 21,720 changed pixels across six native rigs (including recovered Captain Rex and Seventh Sister), no browser errors/API requests, 24 draw calls/35,792 triangles. After release the provider has zero geometry/payload leases and the renderer returns to its independently measured baseline (zero geometry, one renderer-owned Three DFG LUT texture); renderer/context teardown then follows. That global lookup texture belongs to Three, not the provider.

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


## Additive original skin recovery

The separately sealed `assets/roster-room-skin-recovery/` package is pinned by catalogue SHA-256 `dc71c9e5451af73757e37413325103fe461ebfa8b93ccde460ae33ecbc66097a`; its imported archive SHA-256 was `a8cc43a5afbefebe4a0962a4464bf3dc50275099e9d18b73d5cfe0252cd6d6d0`. Import validated all 188 NEW file paths/types and refused any overwrite. The original 692-file idle package is unchanged. Native source proof recovers literal weight1 plus the ORIGINAL stored UInt32 joint index for 47 parts of 35 source models, not fabricated weights from the old static fallback. Its 33 usable source cycles are distinct from actual account ownership.

With animation opted in, recovery is enabled by default; `recoverNativeIdleSkins:false` retains the prior base-only behavior. `nativeSkinRecoveryBaseURL` must be same-origin and end in `/roster-room-skin-recovery/`. Recovery data is not requested when animation is off. Parent deployment must include that whole immutable namespace.

The recovered parts use source-local positions transformed by N, original normals through its normal matrix, literal source weight1, original bind B*inverse(N), unchanged topology/materials/renderer IDs. Only exact explicitly supplied missing source nodes/ancestors are installed. The GPU palette explicitly compacts USED native indices with the original-to-compact table retained in `mesh.userData.recoveredOriginalSkin.nativeToCompact`; native source IDs are not reinterpreted. Original existing weighted bodies still use independently verified restoration. Rollback restores original nodes, geometry, inverse binds, culling and parser associations before any static fallback.

Recovered animation receipts add `recoveryCatalogueSha256`, `recoveryOverlaySha256` and `recoveredSkinsInstalled:true` to the existing frozen dynamic lease marker. Exact model and source-cycle hashes remain mandatory. The base `catalogueSha256` still pins the unchanged player dependency; the extra fingerprint pins its additive source data. Body source-semantic aliases transfer only from the exact replaced original mesh, not guessed names. All props remain visible.

The fixed total idle-payload allocation is split 11/16 base cycles, 4/16 recovered cycles and 1/16 recovered skin inputs (subject to integer byte rounding), inside the existing overall provider budget. Decoded skin arrays are copied into provider-owned geometry, so the source store may evict unleased arrays. Active geometry/player cleanup remains the same single model-lease release contract.

Recovery descriptors do not supply the old producer's loop seam metric. The integration therefore measures EVERY original weighted vertex at first/last emitted frames after exact restoration and computes native-space endpoint displacement. A displacement above the existing 0.01 threshold remains static by default; no seam smoothing or threshold waiver is introduced. This newly identifies Jango's uncorrected original seam in the held collection.

Four recovered rigs (Captain Rex, Boba Fett, Seventh Sister and RACCOON) are independently compared with original native golden probe samples; maximum error 1.67e-7 native units. Captain Rex's helmet, Boba's jetpack, Seventh Sister's ID9 and RACCOON's eyes are actual moving SkinnedMeshes. Additional original source nodes and renderer-state channels are exercised. The held-collection audit and original static regressions pass together; the six-rig GPU fixture shows motion and returns all provider/skin allocations to the measured renderer baseline. The recovery producer's native PE/Unicorn extraction proof is preserved, not rerun as part of the browser provider test.


## Full-collection concurrent lease correction

The initial sequential coverage audit released every character immediately and did not expose a real cache lifetime race. The exact full-app failure was reproduced offline: with two concurrent loaders, maxTemplates8 and all 214 collection leases retained, 78 animation templates were evicted between insertion and the waiting acquire's Promise continuation. They were still refs0 during that window, producing `native-idle-template-released` (136 rendered =120 moving+16static). This is fixed by synchronous per-key acquisition reservations, respected by BOTH inactive-template eviction and memory-pressure eviction until the model/player lease is established or cancellation is complete. The template count limit remains a bound on inactive cache entries; active/reserved models stay pinned and the existing total byte limit remains enforced.

The revised opt-in held214 test holds ALL leases concurrently with two loaders, validates pause/hide/resume, then releases them: **198 moving+16static, zero pending**. An always-on deterministic 24-model/24-concurrent continuation fixture verifies the same cache race, live-clone safety under subset releases/reacquisition, and final bounded eviction/disposal. Original pre-fix coverage is preserved as `concurrent-before.json`; the current collection report is the full-held concurrent result.

The dynamic source preparation path now also applies the EXISTING configured overview texture resize policy (`maxTextureSize`, default256) before model-memory estimation, matching the static provider path. Native source image files remain unchanged. This closes an omitted display-LOD policy rather than raising the memory limit or admitting fake skins. Actual presented scene validation remains the parent's responsibility.

The final provider/source regression run passes 19 tests with zero skips, including the held214 two-loader test. Its estimated combined source-matrix/model bytes are 140,411,724 against the unchanged 536,870,912-byte total budget (texture-free CPU fixture; actual GPU-textured scene is a separate parent check). The revised six-rig textured Edge fixture also passes after applying the same overview texture policy.


## Bounded cold-load profile

A no-browser, texture-free original-source run holds all214 leases with two workers and the same maxTemplates8/512MiB budget. Wall time is16.659s. Of212 source-ready preparation attempts, summed stage time is2.686s for every-emitted-frame conservative envelopes,2.204s original source-skin restoration,0.088s recovered endpoint-seam comparison,0.299s recovered skin acquisition, and9.822s source-cycle acquisition (asynchronous hash/decompression/cache-queue waits overlap). Total summed preparation time is15.171s; source/model fetch, GLTF parsing, anatomy/bake and coordination also contribute to wall time. Maximum individual envelope cost was84ms. These are measured CPU/static-source timings, not browser/network/GPU timings.

This does not establish the cause of a3–4minute full browser room load. Precomputed bounds would remove only about2.7s of measured CPU work here, so no new envelope sidecar source package or bounds-admission waiver was added. Browser asset interception/embedded image decoding, incremental scene/layout rebuilds and GPU/shadow work require separate main-view measurement. `diagnostics().idlePayload.preparationTimings` retains at most512 model-scoped records, with stage milliseconds and no account identities. It uses the performance clock only for instrumentation and creates no timer or animation clock. Aggregate proof is `work/roster-room-idle-integration/cold-load-profile.json`.


## Opt-in exact reference-body packing metadata

`referenceBodyPacking:true` requests `lease.packingBounds`; default is false and existing rendering/layout is unchanged. This is an ADDITIONAL photo-presentation span, not replacement collision data. Both static verified source poses and moving leases keep their existing complete `bodyBounds`/`animationEnvelope`. Provider revision includes `reference-body-packing-v1` when selected.

The receipt has schema `native-roster-reference-packing/1`, `verified:true`, `space:'export-local'`, frozen `min/max`, exact `modelSha256`, source `poseSha256`, `sourceTime`, source kind/ref and method `exact-visible-source-body-vertices-at-reference-pose`. Dynamic reference geometry is captured BEFORE its deterministic actor phase begins, at the actual verified original starting source frame. Static geometry is measured at its actual verified source-pose sample. No body-height shoulder band, humanoid width fraction, universal scaling, invented bone pose or reference-pose-only animation claim is used. Generic/species rigs use their actual original body shape as well.

Every visible exact source body vertex contributes; only source-verified prop meshes are excluded. Ambiguous/mixed meshes are INCLUDED and named in `ambiguousRenderers`; known prop names/IDs remain in `excludedProps`, and currently hidden source-reference renderers in `hiddenRenderers`. No render mesh/weapon is removed or moved. `geometryUnchanged:true` and `collisionSafeForAnimatedCycle:false` explicitly distinguish this metadata from a safety envelope. It describes WHOLE reference BODY, not a separately certified shoulder segmentation; robes, raised arms and nonhuman forms remain honest geometry. A parent using gap0 may place these reference bodies adjacent, but moving native arm sweeps may overlap; maintain the full original cycle/prop bounds for camera/safety decisions. It is not a no-intersection claim for arbitrary poses or rotated rows.

Seven exact original rigs show measured reference widths smaller than their conservative full-cycle positive-influence envelopes (Han about26%, Vader25%, Mandalorian22%, B1about14%, with BB8/Yoda/RACCOON separately measured). The final exact frame-zero values and source-type qualifications are recorded in `packing-reference-audit.json`. Tests prove metadata does not change native vertices, rendered weapons or complete safety bounds; static-source fallback and ambiguous mesh inclusion also remain valid. This is CPU geometry/contact-span evidence; the parent owns actual crowded-row visual/contact comparison and may elect not to use this opt-in until that check passes. No competing browser was started.


An additional seven-rig CPU probe compares EVERY emitted native frame's exact visible weighted BODY-X extrema (943 frames, about4.70million vertex evaluations), preserving the same source visibility channels/IDs/weights/binds and restoring the original player pose. Actual cycle widths are narrower than the conservative bone-box body widths: Han25.7%,Vader25.2%,Mandalorian19.6%,B110.8%,BB85.4%,Yoda16.6%,RACCOON10.1%. This removes loose bone-box padding WITHOUT excluding actual moving body-X extrema. It costs about2.28s for those seven rigs, so this expensive exact-vertex pass is an OFFLINE TEST/PROOF only, not added to all214 coldloads. The audit pins exact model/cycle/raw-matrix/basis/recovery hashes, all source-grid frame counts and body-role policy. Root may separately admit a sealed precomputed exact-cycle-X sidecar; none is silently enabled here.

Reference-only contact is narrower still: native movement extends beyond the reference by up to0.021export-local units for BB8,0.015 for B1,0.013 for Mandalorian and0.049 for RACCOON; Han isabout0.00004 and Vader0 in this source. Therefore `packingBounds` reference semantics MUSTNOT be presented as complete-cycle collision certification. Exact-cycle-X likewise is not a claim about between-frame interpolation, shader-generated displacement, body contact on other axes or arbitrary orientation; current native player holds emitted frames. Full3D safety/weapon envelopes are retained untouched.


Exact198 emitted-frame body-X sidecars are now implemented behind exactBodyPacking:true; see docs/roster-room-body-packing.md. Only packing X changes; original full3D/prop safety envelopes stay intact. Default remains false until parent scene/layout validation.


The next additive owned-binding/repetition pass is described in docs/roster-room-idle-expanded-integration.md: current native-idle opt-in defaults to200 moving+14 static; allowNativeSourceRepeat:true qualifies214 moving under explicit unchanged APP source repetition, without claiming native LoopBlend correction. Earlier198 coverage/body-X receipts remain immutable; new16 retain reference packing fallback.
