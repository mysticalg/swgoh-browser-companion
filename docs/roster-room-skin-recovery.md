# Original roster skin recovery

Base `5a96f383914fbd2970eb9daa7c3cd7a3d1ef69ea`; branch `codex/roster-room-skin-recovery`.

**Recovered original skin inputs for all 35 targeted models: 47 meshes / 20,526 vertices.** These are the exact `missing-original-gpu-weights` cases in immutable 5a, not its other seven blockers. **33 additional source idle cycles are usable; two remain rejected for separate controller/export-target boundaries.** Combining disjoint source-model cohorts gives 309 + 33 = 342 source-cycle models, not a measurement of the primary application's current 214 account characters. No accounts were read and no app integration was performed.

## What the original bytes prove

The prior UnityPy/extractor result was an extraction gap. All 47 affected meshes are real original **SkinnedMeshRenderer** meshes. Their serialized vertex data has:

| Field | Actual source value |
|---|---|
| Channel12 / blend weights | dimension0, absent |
| Channel13 / blend indices | stream2, offset0, format10 (UInt32), dimension1 |
| Index stream | dedicated mask0x2000, stride4, 16-byte-aligned stream start |
| Compressed weights/indices | zero items |
| Variable bone count weight data | empty |
| External stream resource | empty path / size0 |

This is the installed engine's **implicit single-weight** encoding, not absent skin. Each vertex keeps its original stored bone index and has native weight1. Some meshes use multiple indices across vertices: Wrecker accessories use 2/20/23, for example. Nothing assigns every vertex to bone0 or copies weights from the normalized GLB.

The installed UnityPlayer SHA-256 is `3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324`. `source/native-branch.json` contains original disassembly and exact byte-range hashes. The registered `UnityEngine.Mesh::GetAllBoneWeightsArray_Injected` bridge at A42F0 calls 135CF40. Original attribute getters A2860/A2870 identify channel13's descriptor at mesh-data+3C (dimension at +3F, format at +3E). The decoder at 4CD7C0 follows the dedicated-stream mask0x2000 / UInt32 / dimension1 branch and returns the original index bytes at vertex-data pointer + stream offset (4CDBA5). The single-weight branch of 135CF40 writes literal `0x3f800000` and copies each original UInt32 index into `{float weight, uint index}` pairs, including its four-vertex loop and scalar tail.

The private offline Unicorn fixture executes that original code against every affected original serialized stream. All **47 native pair buffers and bones-per-vertex arrays match bit-for-bit**. Its mesh descriptor is reconstructed from original serialized channel/stream metadata, checked through the original getters; no game Mesh allocator or game process is invoked. Only the C ABI `memset` helper is stubbed, with its original count/value arguments recorded (bone counts filled with1). No allocator, OS callback, account or game RPC runs. This establishes the source branch, not a claim that a live native GPU buffer was captured.

An independent source check transforms each vertex by its original indexed bind pose and compares the resulting per-bone bounds with the game's serialized `m_BonesAABB`. All 47 meshes match; maximum bound error is **1.1359e-7 source units**. These original bounds corroborate the recovered assignments independently of a posed screenshot or GLB frame zero.

## Package and provenance

`catalogue.json` covers exactly the35 model keys/hashes. Each `skin-receipts/<key>.json` pins original model/bundle/CAB, Mesh and Renderer IDs, raw Mesh bytes and normalized typetree hashes, own Avatar/controller/idle clip hashes, prior 5a receipt hash, original bind table, source Transform IDs/paths and exact export-node bindings. Serialized byte fields in typetree hashes are represented by explicit length/SHA descriptors; raw Mesh-object SHA is separately retained. `work/.../serialized-audit.json` records original channels, variable/compressed/resource fields and original bone bounds for every inspected part. The original index-stream byte offset/length/SHA is retained per skin.

`skins/<key>/<rendererID>.bin.gz` contains original source mesh-local float32 positions, original normals, and UInt32 indices. Layout is positions `n*12` bytes, normals `n*12`, indices `n*4`, little-endian, totaling `n*28`; weights are implicit1 per the proved native branch. All47 compressed payloads total **266,439 bytes**. No duplicate GLBs, textures, fonts, sprites or music were exported. UVs/triangles/materials remain the pinned model's existing data.

All47 formerly appeared in the pinned GLBs as ordinary Mesh parts without GPU weights. The new inputs replace their source positions/skin; they are not a guessed weighted inverse of that static fallback. In the largest case, ID9's original source reference skin differs from the old static fallback by about2.068 source units. Do not hide that discrepancy with a body/root/helmet offset. Original bind tables and bone AABBs establish the replacement. The rest of each model's genuinely weighted body retains its prior verified original-weighted restoration.

Existing rigid MeshRenderer props remain rigid. Duplicate weapon labels are resolved by the actual original Transform ID, actual source MeshRenderer/MeshFilter and complete original vertex comparison, not a leaf-name match. Left/right blasters and nested saber parts therefore keep their distinct source attachments. Their proof is in cycle `skinRestorationProof`; no invented one-bone weights were substituted for the47 actual skinned meshes.

Three models need source nodes omitted from the old export: Omega Fugitive (3), Hutt-shaped model `raccoon` (2), Seventh Sister (13). The catalogue definition for `raccoon` is exactly `RACCOON`; no account-character association is inferred from its appearance. Their `additionalSourceTransforms` specify exact original IDs, parents, paths and rest local matrices. Add these original nodes under their exact source parents when needed; never attach them to a similar named bone. Full native hierarchy is also in the cycle descriptor. The original bone index table is preserved, including unused entries. A parent may explicitly compact used bones for its GPU representation if it retains the original-to-compact map; do not silently reinterpret native indices.

## Parent integration contract

The new module is `assets/roster-room-skin-recovery/recovery.mjs`. It imports the immutable 5a `player.mjs` by relative path and does not edit it or bundle another Three.js. Catalogue fields pin the base player byte hash, original engine hash and native branch proof hash. Parent must pin the catalogue/package/5a dependency; arbitrary interchangeable catalogues or model hashes are rejected.

```js
const config = { catalogue, resolveAsset, fetcher: fetch };
const skinStore = createSkinRecoveryStore({ ...config, maxBytes: 16 * 1024 * 1024 });
const cycleStore = createRecoveredIdleStore({ ...config, maxBytes: 32 * 1024 * 1024 });
const lease = await skinStore.acquire(modelKey, { modelSha256, signal });
// Parent dynamically leases/restores the ordinary weighted body first.
// Parent installs lease.skins and exact required source nodes (details below).
const player = await createRecoveredIdlePlayer({
  catalogue, store: cycleStore, modelKey, modelSha256, adapter, signal,
  skinReceipt: {
    ...existingOriginalWeightedSkinReceipt,
    recoveryOverlaySha256: lease.recoveryOverlaySha256,
    recoveredSkinsInstalled: true
  },
  phaseSeed: stableActorIdentity
});
// Parent tick:
player.update(deltaSeconds);
// Then parent updates matrixWorld/skeleton/render/shadows.
```

`resolveAsset(path:string): string|URL` receives `assets/roster-room-skin-recovery/...`, no hardcoded origin/root. `/starwars/` and loopback paths work. `fetcher(url,{signal})` uses the Fetch Response contract. The immutable5a module is a code dependency, while all new data resolves into this namespace. No helper/API/account paths are used.

`skinStore.acquire` returns `{receipt, skins, recoveryOverlaySha256, release}`. Each skin is `{metadata, positions:Float32Array(n*3), normals:Float32Array(n*3), boneIndices:Uint32Array(n), weights:Float32Array(n)}`. These are original source-local arrays; weights are generated **only for the proved native branch**. Data is shared/read-only. The store verifies compressed and decoded hashes, dimensions, finite values, original index range, model and source bundle identity. It serializes loads, shares cached arrays and enforces its accounted CPU payload budget. JSON object/allocator and transient compressed-buffer overhead are additional. `release()` is idempotent; `dispose()` evicts unleased data and rejects pending/late loads. Held parent/geometry references are parent-owned and must eventually be dropped; the store never disposes their GPU resources.

Parent installation must:

1. Start from the exact pinned model's unchanged vertex order/topology and dynamically restored original weighted body; do not use its frozen mesh as animated coverage.
2. Resolve each target via `exportNodeIndex` and each bone via native Transform ID/path, keeping render-only aliases separate. Construct only explicitly supplied additional original source nodes/ancestors. For an unused native table entry, retain its original identity or explicitly compact it away; never substitute an arbitrary target.
3. Replace the target's position and normal inputs with the recovered original raw inputs. Encode positions as **N * rawPosition**, and normals through N's normal matrix, for the existing 5a source-restored rig. Use original bone table indices/weight1 and inverse binds **B * inverse(N)**. In Three's four-lane GPU attributes, padding to `[nativeIndex,0,0,0]` / `[1,0,0,0]` is an equivalent adapter representation, not a change to the original UInt32 one-index encoding. Validate range before narrower GPU index conversion.
4. Preserve the parent's **N * inverse(M)** source-root prefix, its single reflection, actor stage/native species basis, and source root placement. Do not apply another normalization, 1.75 factor, Classic NPC multiplier, grounding, rescale or pose offset. N/M are supplied in the receipt; parent remains their owner.
5. Attest the installed overlay hash in the existing skin receipt before constructing a player. The wrapper requires that exact hash and `recoveredSkinsInstalled:true`; it does not pretend to inspect or mutate the parent's provider. The existing skin receipt still requires mode `parent-weighted-original-restored`, true restoration, exact base-basis/prior-pose/source-bundle hashes matching the cycle's variant.

`adapter` is the unchanged5a source-local API: capture/restorable pose, synchronous `applySourceLocalMatrices({sourceTransformIds,matrices,sourceTime,frame,rootTransformId,space,prefixOwner})`, restore, stable actor `ownershipKey`, competing-mixer check, and source-renderer-state callback when the descriptor requires one. IDs stay strings; matrices are native column-major local columns, not decomposed Three clips or world-space poses. Parent owns visibility/skin/node teardown and actual account mapping. `player` retains update/seek/pause/reduced-motion/visibility/abort/reentry/dispose behavior. No second mixer, renderer, context, camera or account provider is created by the library.

## Proven moving scope and remaining boundaries

33 new cycles contain **4,296 complete original source-grid frames**. All weighted vertices are compared against original raw source positions, original weights/binds and source-evaluated hierarchy at five grid times and identity/rest; recovered parts also have three separate off-grid native idle checks (.113/.357/.719 phase). Maximum held-out parent-installation error against original native inputs is **2.15e-7 source units**. Existing bones keep the original raw quaternion normalization/SIMD columns, Euler/native path resolution, sparse/no-target semantics and source timing from5a. No channel is retargeted.

Original single-leaf body/default-hand scope is unchanged: not complete Animator/FSM/finger/IK-world parity. Phase and source-grid sample hold remain application-authored policy; native loop-pose correction/seam22 work was not changed. This delivery makes no promise about live current state or all214 actors already being animated in the primary app.

Weights are recovered but cycles remain rejected for:

| Model | Exact remaining dependency |
|---|---|
| `hondo_gl` | Native Avatar skeleton ID/CRC3716940616, Avatar TOS `pelvicJNT`, position/quaternion/scale bindings have no unique proven own Transform target. Need exact native binding/hierarchy mapping or native no-target proof; no channel was dropped. |
| `mazkanata` | Original Renderer.m_Enabled curves include `mazkanata_grip_r_mesh` Renderer1639218566650084634 and `mazkanata_grip_l_mesh` Renderer-3720394960443062195, absent from the pinned GLB's four mesh nodes. Need exact original renderer-variant installation/state consumers before whole-cycle playback; no renderer was replaced by a similarly named hand. |

`work/.../pending-cycle-boundaries.json` pins all relevant clip/controller/Avatar hashes, paths, source Renderer IDs and bindings. The original other seven blockers were not searched or changed.

## Render proof and checks

The bounded browser fixture installs the actual recovered skins on original source-hashed GLBs for Triple Zero, Captain Rex, Hutt model `raccoon` and Wrecker S3. It uses original source-prefix/one-reflection geometry, including `raccoon`'s additional source nodes, without changing root sizes/floors to hide discrepancies. Actual helmet/hand/eyes/accessory skinned vertices move at different source times. Desktop1440x850 and mobile390x844 captures use authored review camera/lights/materials, not a native-lighting claim or primary roster layout.

Fixed-camera presented output changed **80,823 pixels**, RGB absolute difference2,928,400. Draws:39; triangles:63,966; geometries:20; textures:32. Three off-grid native frames per rig are checked separately. WebGL2 transform-feedback readback reuses that same renderer/context and actual skeleton float32 matrices/skin inputs; maximum GPU error against **original raw native source positions/binds at those frames** is **2.906e-7 source units**. Temporary shader/buffer/feedback objects are deleted. The double-precision CPU parent-pipeline replay is a separate check, not mislabelled as GPU precision. No page errors, API/helper/external traffic or leaked skin/cycle leases were observed; owned server/browser were stopped.

Focused commands:

```text
python -B tools/roster_room_skin_recovery_inspect.py
python -B tools/roster_room_skin_recovery_export.py
python -B tools/roster_room_skin_recovery_bounds.py
python -B tools/roster_room_skin_recovery_boundaries.py
python -B tools/roster_room_skin_recovery_review_inputs.py
node --test tests/roster-room-skin-recovery.test.js
python -B -m unittest discover -s tests -p test_roster_room_skin_recovery.py -v
# Optional bounded loopback server + browser, stop server afterward:
python -B tools/roster_room_skin_recovery_server.py
node tools/roster_room_skin_recovery_browser.mjs
```

The exporter imports pinned immutable helpers read-only, never their entrypoints, verifies its5a source tool, and redirects all outputs into this namespace. In-memory adaptation removes CAPTAINREX's old rejection only after native skin proof, replaces the numerical fixture with actual recovered input installation, and resolves renderer states by exact source Renderer ID. No old producer/package is amended. Run bounds finalization after export to pin engine/dependency/proof hashes in the catalogue.

Five JavaScript checks cover all35 loads/shared cache, native branch/range/hash/model guards, budget, abort/disposal during load, source receipt/player/reentry/parent restoration and pending-cycle rejection. Four Python checks cover exact35/47 scope and stream hashes, original native decoding on all47 source meshes, rejection of unrelated layouts/invalid indices/external data, and independent original bone bounds. Detailed reports, native evidence, captures and exact owned file inventory are in `work/roster-room-skin-recovery/**`. Only the new allowed namespace/tools/tests/document changed. No game/account process, credentials, refresh, spending, deployment, push, authentication or manual-battle work occurred.
