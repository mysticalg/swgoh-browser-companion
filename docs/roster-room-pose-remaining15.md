# Original source pose math: the new 15 cases

Base: `bda206e09a719e06a0c7862db4a7d8f491b67d82`; branch: `codex/roster-room-pose-remaining15`. Only new allowed files were added. The immutable 351-model basis and completed 43-case overlay, original models, primary provider/runtime/skin restoration, accounts and Modern/manual work remain unchanged.

**15/15 requested source-math/path cases have independently consumable receipts:** 12 raw quaternion cases, 2 Euler cases and Iden's duplicate-label case. There are **445 native local matrices** and **17 original Euler samples**. This does not measure final admission or rendering of the full 214-character room. The supplied snapshot reported 156 rendered / 58 pending, 214 unique / 770 ownerships / 8 accounts; those remain primary-owned measurements, not results claimed here.

## Immutable scope and provenance

Input: `work/roster-room-pose-remaining15/source-pose-gaps-actual58.json`, **230745 bytes**, SHA256 `adf83f1a6b4a5656756a49ddeb81abed0e775d2bf821317a28dd3fb2a2567a37`. Only the three new reason classes (12 quaternion-matrix, 2 Euler-order/units, 1 pose-node ambiguity) are selected. The other 43 records were not re-audited. The transferred input's original CRLF bytes are preserved with a scoped `cr-at-eol` attribute; generated pinned assets use LF.

All exact model/legacy idle/prior pose/source bundle/Avatar/controller/clip hashes are checked against those records. Original clips/states and exact zero samples are reread; original body/default-finger output is independently repeated through the existing pinned offline native Avatar tools. The old source receipts stay immutable. Original unit/body proportions and the source-to-export mapping are unchanged; no universal human height or Classic/Modern room multiplier is added.

Installed UnityPlayer SHA256: `3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324`. `source/native-math.json` contains exact method hashes/disassembly, original constants, registered entry points, bounded native block traces and adversarial native outputs. `source/provenance.json` pins supporting read-only source modules and coverage. DLL bytes are mapped only into whitelisted Unicorn arithmetic; no Windows DLL execution, original client, engine callbacks, account/game/helper calls or installation mutation occurs.

## Quaternion boundary recovered

The raw quaternion is a valid **pre-hierarchy-write source value**. Its double-precision norm is descriptive, not the native matrix admission rule. The 12 flagged norms range from **0.9952796937520108 to 1.00467049594284**. Raising a validator tolerance or feeding that quaternion directly to Three.js/ordinary TRS would preserve the wrong boundary.

Original native evidence distinguishes these paths:

| Stage | Original native entry/call |
|---|---|
| Animation pose quaternion write | `B623D9`, reading source TRS quaternion at offset `+0x10`, calls `5A2F0` |
| Generic animation rotation write | `B4DF09` also calls `5A2F0` |
| Registered `TransformAccess.SetLocalRotation` | `CFB10` calls the same `5A2F0` |
| Hierarchy quaternion assignment | `5A2F0`: four-lane squared norm, shuffle/add, `SQRTPS`, `DIVPS`, original epsilon mask |
| Registered `TransformAccess.GetLocalToWorldMatrix` | `CFBC0` calls SIMD hierarchy matrix builder `59580` |
| Raw `Matrix4x4.Internal_TRS_Injected` | `B2B60 -> 5798E0 -> 58CB00`; **does not normalize** |

The actual shared rotation-write leaf and matrix consumer are executed on a bounded private one-node hierarchy (parent -1), producing source-**local** matrices. Position and scale remain the exact pinned recovered source TRS inputs. This proves rotation assignment/local-matrix semantics; it does not claim complete Animator translation preparation, native multi-parent/world accumulation or renderer execution.

Component order is **x,y,z,w float32**. Local TRS storage is position at 0, quaternion at 16, scale at 32 bytes. Returned matrices are **column-major**, translation at elements 12–14. The native setter's sum order is retained:

```text
u = f32(q*q)
a[i] = f32(u[i] + u[(i+1)&3])
n[i] = f32(a[i] + a[(i+2)&3])
storedQ[i] = f32(q[i] / f32(sqrt(n[i]))) when n[i] > nativeEpsilon
```

The original squared-length epsilon is float32 `1.0000000031710769e-30`. The native mask has a tiny/zero fallback, demonstrated only with synthetic arithmetic tests. **None of the 445 character inputs uses that fallback**. No source quaternion is overwritten or replaced by identity. `rawQuaternion`, its exact float32 bits, `nativeStoredQuaternion`, native local columns and raw-TRS counterexample are all preserved separately. Per-lane rounding can differ from a JavaScript/double `normalize()`; the replay matches native results bit-for-bit.

The local matrix is in original Unity source bone space **before the existing export root N**. Keep normalization/reflection inside the original rig and preserve the separate actor-stage transform. Do not flip each quaternion again, decompose/recompose these matrices through a generic quaternion routine, change body lengths or alter the room scale.

## Euler: original attribute branch, order and units

`BAILORGANA` and `SERGEANTMELSHI` retain their original typed transform attribute-4 channels and values. Fourteen Bail and three Melshi samples are covered, including nonzero wrists/cape/backpack angles. Source time remains the proved original zero sample; “nonzero Euler” refers to angle values, not a fabricated sample clock.

The original sampled-transform conversion distinguishes rotation attribute **2** (quaternion) from **4** (Euler) at `B36D70...B37226`. The sampled Euler leaf `B3726F..B372B5` multiplies original degrees by the original constant at `1F9A898` (`0.01745329238474369`, float32), explicitly loads rotation order **4**, and calls original `58BEC0`. The leaf itself is executed on the exact source vectors. All 17 results also agree bit-for-bit with the existing bda-proven original `Quaternion.Internal_FromEulerRad_Injected` path (`B37D0`, order 4). Thus the bda math proof is genuinely reused and extended to these exact typed source samples, rather than replaced by a generic Unity example.

`sourceEuler` preserves degrees, native radians, native quaternion, order, constant RVA and executed blocks. Euler-produced quaternions then pass through the same original hierarchy assignment and SIMD local-matrix consumer. No hand-tuned axis order, angle wrapping, joint correction or approximate retarget is introduced. This is the bounded default attribute-4 source-pose conversion; no loaded Animator graph/blend execution or universal claim about all legacy Euler modes is made.

## Iden: full original paths, weighted branches and exporter aliases

The original own hierarchy has **unique full paths**. The ambiguity appears when a consumer collapses them to duplicate leaf labels. Both heads below are genuinely weighted, so dropping either or choosing the first is incorrect:

| Source role | Transform ID (string) | GameObject ID | Exact GLB bone node | Positive influences |
|---|---|---|---:|---:|
| Iden head | `-2069399238036106088` | `1996570870716502260` | 17 | 1054, body mesh node 43 |
| attached ID10 head | `-9165300880560250524` | `1870646511541491715` | 0 | 221, droid mesh node 42 |

Exact paths:

```text
Rotation/Scaler/pelvicJNT/spine1JNT/spine2JNT/neckJNT/headJNT
Rotation/Scaler/pelvicJNT/spine1JNT/spine2JNT/DroidMarker/char_id10_pre/Scaler/pelvicJNT/headJNT
```

The own Avatar's recovered head output resolves to the first full path/source ID, not the ID10 head. The latter remains its original reference branch and continues inheriting its actual parents; it is not deleted or assigned the human head's quaternion. The same disambiguation is recorded for duplicate `pelvicJNT` and `Scaler` labels.

Each candidate has original Transform/GameObject/component IDs, reference matrix agreement, positive skin consumers and a full traversal proof: every exact path component has a unique matching child among the original ordered `m_Children` pointers. The result is independent of a “first duplicate” policy. Full source path, own Avatar binding and skin-joint identity supply the equivalent original structural proof; no fictitious ambiguous native source lookup is asserted.

The weapon label `rfl_idenversio_pre` additionally names two exporter roles: original native bone node **16** (Transform `-2078996837989927202`) and actor-space skinned render mesh node **41** (886 positive synthetic rigid influences). The mesh is not a second original Transform target. Apply source pose to the exact bone mapping; applying it again to the actor-space render mesh would double-transform the weapon. `pathAliases`, `exportNodeBindings` and source IDs preserve these distinctions.

## Exact parent contract

The dependency-free overlay owns no network requests, account state, mixers, listeners, scene objects or shared model disposal:

```js
const evidence = await createRemainingPoseEvidence({
  catalogueBytes, baseCatalogueBytes, inputBytes, nativeProofBytes
});
const scope = {
  definition, modelKey, modelSha256,
  sourceTime: 0, // required exact source time; not inferred from presentation
  sourcePoseReceiptSha256, clipTreeSha256 // optional additional guards
};
const receipt = evidence.receiptFor(scope);
const pose = await evidence.decodePose(scope, suppliedPoseBytes);
const matrix = evidence.matrixFor(scope, pose, sourceTransformId, {
  position: exactSourcePosition,
  quaternion: exactRawSourceQuaternion,
  scale: exactSourceScale
});
// For Euler slots provide original eulerDegrees, rotationOrder:4, units:'degrees'.
// quaternion may be omitted for Euler; if supplied it must match native conversion.
const targets = evidence.boneTargetsFor(scope, pose, sourceTransformId);
// evidence.verifyModelBytes(scope, actualGlbBytes) is available;
// keep primary's full hash + exact rig/bind checks enabled.
evidence.dispose();
```

Transform IDs remain **decimal strings**, never lossy JavaScript numbers. The factory pins the immutable base, current actual58 input, new catalogue, native proof and per-pose bytes. It rejects wrong model/definition, old pose/source/Avatar/controller/clip substitutions, source time, matrix/source TRS drift, Euler units/order and use after disposal. The original float32 input tuple must match; substituting an already-normalized quaternion for one of the 12 original raw inputs is rejected. The numerical replay supplements byte provenance, not replaces it.

Primary integration delta:

1. Prefer this exact new-15 receipt when present; retain bda's 43-case overlay and other source receipts separately. No broad quaternion tolerance change is needed. Only an exact matching receipt admits these raw source values through their proved native matrix conversion.
2. Use `localMatrices`/`matrixFor()` in source-local space on the exact `exportNodeBindings` targets, preserving original export normalization, rest/skin/pre-post bindings and the one existing authored-stage basis. Preserve the columns directly (`matrixAutoUpdate=false` or equivalent owned bake input); do not roundtrip through generic normalization/decomposition.
3. `sourceTime` and **`presentationHoldTime:0`** remain distinct. All new samples happen to be genuinely at source zero. No crop, freeze, sample substitution or new animation clip is required.
4. Do not identify source nodes solely by `bone`/name. Iden's two weighted branches must remain distinct. Unexported source renderer outputs and actor-space skinned mesh objects are not extra skeletal targets; retain their role qualifications.
5. Reuse the immutable prior pose's `originalSkinInputs` by its exact `sourcePoseReceiptSha256`, along with exact model/content hashes. Parent retains actual mesh restoration, account/union ownership, Light/Dark arrangement, heights, pose suitability, lifecycle and hosting. This overlay supplies input matrices/proofs, not a replacement production skin/runtime implementation.

## Geometry and inherited limitations

Independent checks replay every scoped model against original source vertices/binds and exact original hierarchy with the new native local columns. Max source reconstruction difference is **1.704981134054151e-7 source units**. The change from using the raw TRS constructor reaches **0.01642514417999576 source units**; the 12 affected cases range approximately 0.0061–0.01643. These are authoring-unit measurements, not asserted physical metres. No floor/contact tolerance is widened; no root shift, leg freeze or species-height fit is used. World-chain composition in this check is verification math, not a claim to have executed the whole native renderer/world hierarchy.

**CAPTAINREX rendering qualification remains separate from its completed quaternion proof.** The exact pinned GLB's `commanderrex_helm_mesh` at mesh node 38 has no GPU skin. Original mesh ID `-1396608604299347089` has 1531 decoded one-slot bone indices (all index 2), seven original bind bones and root bone ID `4805410487622035476`, while this decoder returns no weights. No implicit unit weights, replacement mesh or dynamic skin binding is invented here. Its source-reference geometry is checked and shown explicitly as a **static helmet**; its dynamic restoration/weight-mode boundary remains primary-owned. This is not classified as missing quaternion/matrix evidence, and the full-character dynamic-skin certificate is not fabricated.

Humanoid source outputs retain the inherited **body/default-finger** policy. Full clip-driven fingers, Animator graph/blend/time behavior, live engine globals and native multi-parent/render parity remain unclaimed. Original idles may crouch, cross arms or hold weapons; those shapes were not edited into an invented school-photo pose. No attack/death clip is substituted.

## Validation and exact scope inventory

Serial low-thread commands (`OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`, `UV_THREADPOOL_SIZE=1`):

```text
python tools/roster_room_pose_remaining15_native.py
python tools/roster_room_pose_remaining15_recover.py
python tools/roster_room_pose_remaining15_verify.py
python tools/roster_room_pose_remaining15_report.py
node --test --test-concurrency=1 tests/roster-room-pose-remaining15.test.js
python -m unittest discover -s tests -p test_roster_room_pose_remaining15.py -v
```

**4 Node tests pass**: all 15 identities/445 matrices, adversarial native goldens, nonzero Euler order/unit/substitution guards, disposal, and Iden's distinct weighted heads. **3 Python tests pass**: freshly repeat all 15 original source/native matrix cases, all model geometry comparisons, adversarial original native calls and all 17 Euler conversions. Actual native outputs, not self-picked expected formulas, anchor the tests. Zero/tiny synthetic tests are arithmetic tests, not character inputs.

The bounded GET-only loopback fixture (`work/roster-room-pose-remaining15/serve.py`, port 5199) uses original exact GLBs and existing skin inputs without copying them. Two reviewed contact sheets (`visual-proof/shot-0.png`, `shot-1.png`) cover all 15 identities with one fixed orthographic stage/camera, original source units, Y=0 floor and no fitted placement offsets. The browser checks every mesh's bounds against the source verification record; max difference **9.933064894218635e-8**. Captain Rex's static helmet is labelled; no forged full-character skin claim is made. Original materials/textures are retained; normals are recomputed only for the isolated geometry demonstration. Final run has no page/console errors and only local static GETs. Browser and owned fixture server are stopped.

| Definition | Exact model | New case |
|---|---|---|
| BAILORGANA | bailorgana | Euler |
| CAPTAINREX | captainrex | quaternion matrix; inherited static helmet qualification |
| CEREJUNDA | cerejunda | quaternion matrix |
| FULCRUMAHSOKA | ahsoka_adult | quaternion matrix |
| KUIIL | kuiil | quaternion matrix |
| KYLEKATARN | kylekatarn | quaternion matrix |
| MISSIONVAO | missionvao | quaternion matrix |
| SERGEANTMELSHI | sergeantmelshi | Euler |
| SMUGGLERHAN | han_tfa | quaternion matrix |
| YOUNGLANDO | young_lando | quaternion matrix |
| AURRA_SING | aurrasing | quaternion matrix |
| BOSSK | bossk | quaternion matrix |
| FIRSTORDEREXECUTIONER | firstorder_executioner | quaternion matrix |
| IDENVERSIOEMPIRE | idenversio | exact weighted path/role resolution |
| MOFFGIDEONS1 | moffgideon | quaternion matrix |

**Remaining source-math/path definition IDs in this exact 15 scope: none.** Captain Rex's separate static-renderer boundary and the native parity limits above remain explicit. Primary must measure final 214-room coverage after integration; this package does not infer ownership or claim that full-room UI result.

Inventory: new catalogue and 15 per-model matrix/path receipts, native math proof/provenance, geometry report, `native-replay.js` and `provider-overlay.js`; four focused Python source tools; two tests; this handoff; pinned actual58 input, small fixture/actions, reviewed frames/state and verification/progress notes under the owned work path. No GLB duplication, existing package edits, root build, account/game RPC, refresh, credentials, spending, manual battle work, Modern worker interference, deployment or agents occurred. Pre-existing `output/owned-poses-v2/` remains untouched.


## Primary runtime integration

The source provider now applies all 15 receipts via
roster-room/source-native-matrices.js. Exact original source IDs/GLTF indices,
unchanged native local columns and the pinned prior weighted skins drive the
static photo. The actual eight-account collection renders 214/214 with 0 pending;
Captain Rex retains the disclosed static helmet qualification. Runtime uses the
exact copied input at assets/roster-room-pose-remaining15/source/primary-input-scope.json
(SHA adf83f1a6b4a5656756a49ddeb81abed0e775d2bf821317a28dd3fb2a2567a37),
not a work/URL. Its CRLF bytes are preserved by a package-local -text rule.

The imported four Node cases run against the primary dist/character-models
manifest; five additional actual-GLB tests exercise unchanged 445 matrix columns,
weighted bounds, Iden role disambiguation, explicit static helmet qualification
and failure without legacy fallback. Portable Python verifies hashes/all 15;
original source/native-VM replays remain opt-in via
SWGOH_REPLAY_ROSTER_NATIVE_SOURCE=1 and retain their held-cache prerequisites.
Full fixture evidence is work/roster-room/full-source/browser-report.json and
native-matrices/node-report.json. Source bounds max 9.933064894218635e-8 for the 15;
full 214 texture-retained scene estimated 238,845,706 bytes, with max 2 concurrent loads.
No API/external requests or game mutations were made. Main-mounted/private app
verification remains separately owned by the primary.
