# Original roster idle cycles — bounded delivery

Base: `7bab30c93a72fa258127ab6b4a6bbe4451f1f323`; branch: `codex/roster-room-animated-idles`.
This package supplies moving source-local matrices for **309 of the 351 pinned models**: 206 native Humanoid body/default-hand evaluations and 103 direct Generic cycles. **42 remain pending.** This is catalogue coverage, not a measurement of the primary application's 214 account characters. No account data was read. Existing rooms, providers, lighting, layout and packages were not edited.

## Verified source and output

The serial exporter reads each original own Animator, effective override controller, selected own idle leaf, Avatar, complete Transform hierarchy, meshes, weighted binds and renderer attachments. Original bundle, GLB, controller, Avatar and clip hashes are retained per model. Exact source controller states, speed, feet-IK setting, clip timing/settings and overrides accompany the cycle. Selection establishes an original own idle, **not that it is the current live FSM state**.

Immutable read-only producer inputs are from `swgoh-cantina-patrons`: source/unit-basis `4958ec83079fcf0995979e5b15b799c4ec595301`, binding43 `bda206e09a719e06a0c7862db4a7d8f491b67d82`, matrix15 `4ce3db146ef686a6695f0ac9c78a9cdb4db70d52`. The source catalogue SHA-256 is `c7f9ea4ed5ed319060a8465d3cfd3eb75f8dea3f84382470d545c448a99e87d0`. Input catalogues, imported helper Git blobs and each original pose receipt are checked against immutable versions; only Git newline conversion is permitted for text. Imported entrypoints were never executed and bytecode writes were disabled before imports. Game/cache sources remain read-only.

Original UnityPlayer SHA-256: `3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324`. A private whitelisted Unicorn VM executes original scalar sampling and own-Avatar body/goal/feet-IK/remap routines, without loading the game or invoking OS/game callbacks. `source/sampler-proof.json` pins the original BB75F0, BB78F0, BB7B50 and BB7DC0 byte ranges. Sparse cache entries are `{time,a,b,c,d}`; cubic evaluation uses six separately rounded float32 operations. Discrete values hold `d`; dense interpolation preserves the original float32 subtraction/multiply/add and clamping. Native comparison includes non-key times and backward seek.

Local rotations use original hierarchy-setter normalization and SIMD matrix arithmetic, **not ordinary quaternion-to-matrix TRS**. `source/native-matrix-proof.json` retains native goldens/constants and the prior proof hash. The 15 raw-quaternion/Euler/path cases are not silently decomposed/recomposed. Original Euler conversion executes the bounded native order-4 sampled-curve leaf. Exact CRC, ancestor path and reference matrix identify bindings; channels with no own runtime slot stay unbound. No target is selected by leaf-name similarity.

Output is **36,141 source-grid frames**, with 28,713,280 variable-channel float32 bytes, gzip-compressed to 24,037,325 bytes. Constant matrix columns are stored once. There are no duplicate model GLBs, rebaked geometry sequences, synthetic gestures or shared replacement rigs. Original matrices are sampled across each entire source span (1.1667–11.7333 seconds). All admitted clips have authored LoopTime enabled.

## Parent consumption contract

Import `assets/roster-room-animated-idles/player.mjs`. It imports neither Three.js nor an app/provider. The parent supplies original skin restoration, actor lifecycle and the root adapter; there is no second renderer, mixer, camera or stage.

```js
const store = createNativeIdleStore({
  catalogue,                       // caller-pinned catalogue.json, read-only
  resolveAsset: path => base + path, // receives assets/roster-room-animated-idles/...
  fetcher: fetch,                   // Fetch Response contract, signal supported
  maxBytes: 128 * 1024 * 1024
});
const player = await createNativeIdlePlayer({
  store, modelKey, modelSha256, skinReceipt, adapter, signal,
  phaseSeed: stableActorIdentity     // application-authored, not a native FSM offset
});
// Each parent tick, after its lifecycle/lease checks:
player.update(deltaSeconds);
// THEN parent updates matrixWorld, skeleton and render/shadows.
```

`resolveAsset(path: string): string|URL` receives only pinned package-relative paths, with no leading slash or device/origin. It works with `/starwars/` or loopback hosting. The module makes only package-file requests. `fetcher(url,{signal}): Promise<Response>` is injectable. Catalogue bytes themselves must be pinned by the parent; the store verifies each model JSON and compressed/decoded matrix SHA-256. Do not mutate returned metadata/data.

`skinReceipt` must contain exactly applicable values:

```ts
{
  mode: 'parent-weighted-original-restored';
  originalWeightedSkinRestored: true;
  basisReceiptSha256: string;       // model variants[].receiptSha256
  priorSourcePoseSha256: string;    // variants[].priorSourcePoseSha256
  sourceBundleSha256: string;
}
```

This is a parent attestation after it has actually restored that hash's original weighted skin. The library does not infer it from a flag on an untouched frozen mesh. A frozen/baked provider mesh must be dynamically leased and restored first. It does not read or change the primary provider.

The adapter is:

```ts
{
  ownershipKey?: object; // use the stable actor/root object across adapter wrappers
  hasCompetingMixer?(): boolean; // parent must release competing animation leases
  captureSourcePose(): unknown;  // non-undefined opaque restorable token
  restoreSourcePose(token: unknown): void;
  applySourceLocalMatrices(input: {
    sourceTransformIds: readonly string[]; // native int64 IDs, NEVER JS Numbers
    matrices: Float32Array;               // IDs * 16, column-major, reused scratch
    sourceTime: number; frame: number; rootTransformId: string;
    space: 'original-unity-prefab-local'; prefixOwner: 'parent';
  }): void;
  applySourceRendererStates?(input: {
    channels: Array<{sourceRendererId: string; sourceTransformId: string;
      exportNodeIndex: number; property: 'm_Enabled'; renderer: string}>;
    enabled: boolean[]; frame: number;
  }): void;
}
```

Apply synchronously or copy the scratch array. Use `exportNodeBindings` to address original Transform nodes, not render-only aliases. Do not apply a source bone channel again to a mesh with the same label. If the source root has a channel, the parent composes its prefix there once. Preserve original local columns; setting Three nodes' `matrixAutoUpdate=false` and copying the supplied matrix avoids decomposition loss. Do not also apply a Three AnimationMixer. The stable ownership key prevents concurrent players on the same actor; other external mixers and leases remain parent-controlled.

Marrok and Quiggold additionally require `applySourceRendererStates`. Their original class25 Renderer.m_Enabled CRC curves resolve to an exact source GameObject/renderer and export node; the metadata contains sampled booleans and source IDs. Missing this callback rejects playback. The parent's captured/restored pose token must include these visibility states. Unsupported component curves reject instead of being silently ignored.

The parent applies **N * inverse(M)** at the source root and **one handedness reflection** in its existing stage conversion. This player does neither. It never recenters, grounds, rescales, applies the legacy 1.75 normalization again, or uses the Classic NPC factor. Own native species scale/root matrices and the original basis receipt are preserved. Proof bounds are in original Unity source space and include original props; they are not replacement anatomical heights or a swept collision hull. Use the existing unit-basis anatomical receipt for shoulder/height grouping.

For the legacy Mando GLB `53912c2f726ba6dcdd24440e9b291c73a99329e3b11378402864b23192e0886f`, original weighted restoration **was verified**, including deformed vertices at five times. Its replay maximum error is about 1.26e-7 native units. It is admitted with that restoration receipt. The distinct corrected 0a GLB `9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20` is identified separately and rejected by this variant receipt. Its parent-specific corrected node/skin/basis adapter still needs a separate proof; never unbake it twice or treat hashes interchangeably.

## Time, lifecycle and limits

`update(deltaSeconds)` accepts finite nonnegative seconds. Time is original clip elapsed seconds, not automatically state-speed scaled; parent control is explicit. `seek(elapsedSeconds)` permits deterministic source-time review. `setPaused(bool)` and `setVisible(bool)` freeze elapsed time while paused/hidden. `setReducedMotion(true)` holds proven source frame zero, independent of phase. `getDiagnostics()` reports frame, elapsed time, phase, state and limitations. `dispose()` is idempotent, restores the captured parent pose/visibility and releases its CPU lease. Abort also disposes. Failed setup releases ownership and resources; reentry is supported. It never disposes parent geometry/materials/textures/skeletons. Parent should retain stable ownership across visibility/lease changes.

Playback uses **left sample hold at the original sample grid**. It does not interpolate raw matrix columns or invent quaternion interpolation between native-baked frames. Off-grid source scalar interpolation is verified separately, but arbitrary off-grid Humanoid pose evaluation is not shipped as a browser Animator. Deterministic unsynchronized phase is application-authored. It is not the game's random/FSM scheduling.

All 206 Humanoid evaluations use their own original Avatar/body/IK data. Their own left/right-hand and TDoF flags are false. The clips still carry 40 finger-muscle scalar bindings; a complete clip-driven hand solver/finger-pack branch is **not certified** by this delivery. The original body/default-hand branch and direct overlays are the stated subset. Do not claim whole Animator or every muscle/finger/controller transition playback.

Original LoopBlend settings are preserved, but the Animator's loop-pose correction is not implemented. Five-time vertex proofs include endpoint seam measurements. 22 models have raw endpoint seams over 0.01 source units; the largest is Batcher at about 0.11646. The parent can inspect `proof.wrapSeamMaxVertexDisplacement` and withhold cycles that require this boundary to be solved. No fitted correction or synthetic crossfade is hidden in this package. Native root-motion extraction, full FSM blending/interrupts, live IK/look targets and game-driven transition scheduling remain outside this bounded single-leaf cycle implementation.

The store serializes loads, shares decoded cycles, checks the caller's payload budget and evicts unleased entries. Default budget is 32 MiB; a 214-model fixture needed about 45.7 MB of accounted JSON-byte/float payload, so that fixture used 128 MiB. JavaScript object/allocator overhead is additional, not precisely bounded by that payload counter. The largest matrix-only decoded cycle is about 346 KB. All cycles total about 28.7 MB of variable floats. GPU geometry, original textures and skeleton-update/render cost belong to the parent and are not included in store statistics.

## Pending evidence, not animated coverage

`work/roster-room-animated-idles/source-coverage.json` enumerates all 351 identities and exact pending IDs/hashes/reasons. Categories for the 42 pending models are:

| Boundary | Models | Required input/proof |
|---|---:|---|
| Original GPU attachment weights unavailable | 35 | Exact recorded source renderer/mesh's original weights or a separately verified corrected skin/attachment export; no guessed attachment bone. Includes CAPTAINREX. |
| Own Avatar skeleton ID has no proven source Transform target | 3 | Anakinknight CRC765197939; Embokeibu/Jarjar CRC3716940616: exact original runtime target/path mapping, not a foreign rig substitute. |
| Source clip has no weighted vertex movement | 1 | Astromech R5D4 selected original idle is constant in this output; no animation claim or fabricated fidget. |
| Unskinned attachment in pinned export | 1 | CX-2 left-hand mesh's actual dynamic skin/restoration proof. |
| Source skin/attachment outside own Animator hierarchy | 2 | Leia Princess rigid Transform5219189901674145982 and Palpatine GL source weighted hierarchy: original own actor/attachment relationship and bind proof. |

Thus the whole collected roster is **not yet proven animated**. Primary owns mapping this source catalogue to the actual 214 characters and deciding admission for the stated subset/loop boundaries.

## Validation and files

Four Python checks cover all 351 identities/payload hashes, finite full-cycle shapes, five-time original-weighted vertex replay, native scalar interpolation at non-key and backward times on four rigs, native matrix goldens and distinct Mando receipts. Eight JavaScript checks cover timing/pause/reduced motion, private subpaths, hash/model/skin rejection, shared cache/budget, abort/reentry/ownership, failed apply cleanup, required renderer state callbacks, cancellation/disposal during an unfinished load and no post-disposal writes.

For every admitted model, the exporter compares all exported weighted vertices after true weighted unbake with the original mesh/weights/binds at source start, quarter, half, three-quarter and endpoint. Worst replay error is **1.111e-5 source units**. Five-time bounds/probes and movement are recorded; this does not certify every-time foot contact or swept bounds. Scalar/native checks also use non-key times; entire source-grid matrix cycles are emitted.

`work/roster-room-animated-idles/browser-proof.json` and before/after/mobile PNGs show actual GPU-skinned Han, BB-8, Mandalorian and B1 at different source times. Desktop is 1280x720; mobile 390x844. Fixed front-view output changed **25,304 pixels**, RGB absolute difference 630,877; each rig has measured skinned vertex displacement. The review rendered 27 calls / 40,468 triangles, 14 geometries / 25 textures, no page errors. Original geometry/textures were served read-only from the actor checkout; native proportions and source placement/contact were preserved. Review camera/lights, regenerated normals and display materials are authored fixtures, not a native-lighting claim or production layout. No API/external/helper traffic is allowed by the fixture. Its server and browser were stopped.

The CPU benchmark emits source matrices for the first 214 admitted **catalogue fixture** models for 600 steps, without account mapping, Three skeleton updates or GPU rendering. Measured mean update was about 0.0646 ms per all-actor fixture step on this machine; this is not an application frame-rate promise. The JSON records payload and process memory explicitly.

Owned files: `assets/roster-room-animated-idles/{catalogue.json,player.mjs,models/*.json,cycles/*.f32.gz,renderer-states/*.json,source/*.json}`, six `tools/roster_room_animated_idles*` helpers, the two matching test files, this document and `work/roster-room-animated-idles/**`. `work/.../file-inventory.json` lists exact files, sizes and SHA-256 hashes (excluding itself). Nothing was deployed or pushed. The four historical quest reports remain untracked and untouched.
