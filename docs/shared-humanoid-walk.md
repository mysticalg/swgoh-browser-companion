# Exact Mandalorian shared native walk

Base: `6b6243d88c83219cfa6a14901549983d76f5633d`. Additive namespace only. This enables the existing original `hmn_barpatron_walk` Humanoid retarget on the **corrected original-skin Mandalorian**, with optional measured APP root support and distance-driven playback. It does not change the older disabled manifests or replace native Run. Parent integration is still required.

One exact rig capability can serve the three parent-confirmed THEMANDALORIAN representatives. This package contains no account data or ownership inference. Parent must confirm ownership before granting a pose lease. Beskar, Kel Dor portrait proxies, Han Generic and other rigs are unsupported.

## Immutable inputs and source boundary

| Input | Exact identity |
| --- | --- |
| Definition / prefab | `THEMANDALORIAN` / `unit.char_mandalorian_pre` |
| Corrected GLB | `assets/cantina/mandalorian-locomotion/mandalorian.glb`, SHA256 `9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20` |
| Target Avatar / tree | `-1418653098093040224` / `be0263ba487c47458b5a97d3fd9014c85efd6a75093033126a0a963941a7f5f3` |
| Target bundle | `char_mandalorian_pre`, SHA256 `5ffc55905af3a99e4aa37fd8d8cd0d55fd705ad58f5e9415d4ea438b7c87351c` |
| Shared donor / clip | `unit.char_barpatron_05_pre`, original clip `-613430701424065626`, `hmn_barpatron_walk` |
| Unchanged walk pose payload | `assets/cantina/mandalorian-locomotion/walk.json`, SHA256 `5b63f5f52651f08dd40b73f64b101ab8bab927f857c9d3954a495b995b71b6a1` |
| Original raw clip tree file | `assets/cantina/mandalorian-motion/source/walk-clip.json`, SHA256 `e0db4eb3208104fde7b5af7183296b25bd0439781538e81bf10f0afe3b69158a` |
| Original UnityPlayer used by inherited offline evaluator | SHA256 `3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324` |
| New pinned manifest | SHA256 `6516b2b1d9aa2fcfe3c0458dd99ebd968edc4ba5596a0b3ff8e15fd4f8c695cc` |

The prior relaxed-walk package proves source-compatible target HumanAvatar evaluation through the original feet preparation/solve/post path. Own-controller membership is **not required** for this shared retarget. The clip is not a Mandalorian-own Walk state or recovered Cantina FSM. Existing source hashes, caller trace and negative contact measurements remain intact.

The new manifest pins the original clips, Avatar, skin, source curves, native trace and evaluator helpers. Runtime independently checks exact model bytes, reference TRS, all 32 source-node parents, original POSITION/NORMAL/JOINTS/WEIGHTS, inverse binds, bone ordering and the existing normalization matrix. No model, images, rifle or original animation payload is duplicated. The old rebaked `53912c...` model is refused.

## Native motion and APP placement

The original nominal placement remains unchanged: `N * originalBoneWorld * originalInverseBind * originalVertex`, with the existing single handedness reflection. Existing `N` contains scale `0.9583063303619814` and translation `[0.09462610541083265, 0.014264830573804798, -0.3148876619739749]`. The nominal 1.75 m source package is reused, not normalized again. Parent may supply a positive uniform outer scale; distances, clearance, support and cadence scale together. No universal room factor is baked here.

The external support rule is:

```text
worldLift = max(0, floorY - baseY - outerScale * measuredOriginalSoleY)
```

The admitted floor is a parent-verified horizontal plane at `baseY`, covering the full reserved envelope. The minimum is evaluated from 245 original ankle/ball-weighted sole vertices after the actual pose is applied. Only the parent's **external** wrapper is lifted. Original local bones, skin, props, root curves and positive foot lifts are untouched. This is APP anatomy-based floor placement, **not recovered native foot IK**. It preserves original flight/heel roll and does not flatten both feet. `raw-reference` mode applies zero support and retains the negative evidence.

Full measured source cycle plus keys/off-grid samples (346 samples for Walk; 240 Hz grid) gives:

| Measurement | Nominal metres unless stated |
| --- | --- |
| Original duration / payload samples | `1.3333334922790527 s` / 183 |
| Raw Walk minimum-sole range | `-0.0421972666 .. +0.0037361181` |
| APP root lift | `0 .. 0.0421972666` |
| Supported sole range | `0 .. +0.0037361181` |
| Full supported Walk body/weapon bounds | `[-0.24182184, 0, -0.79548547] .. [0.64165363, 1.83013429, 0.39027221]` |
| Raw rifle/pistol minimum Y | `+0.294969` (not concealed or removed) |
| Walk endpoint maximum vertex-component difference | `0.0000002432` |
| Root-support maximum sampled vertical speed at original cadence | `0.962522 m/s`; source motion is not smoothed or foot-warped |
| Own Run reference sole range | `-0.0172921621 .. +0.2752227624`; natural flight retained |

The reserved union includes own idle, Walk and every transition, plus a 12 cm radial clearance margin. Nominal supported bounds are `[-0.26248441,0,-0.79548547] .. [0.64165363,1.83013429,0.39027221]`, radius `1.14201591 m`; support budget is `44.1973 mm` including a declared 2 mm numerical/continuous-sampling allowance. This allowance does not change source poses, measured contacts or the lift formula. Parent reserves swept route/weapon clearance before beginning and remains responsible for furniture/actors. Unsupported slopes, holes, uncovered planes, stale floor revisions, changed floor identity, tilted/sheared roots and scale changes are refused.

## Cadence and transitions

APP distance phase uses `phase += acceptedTravel / (0.7714141477 * outerScale) * originalDuration`. The recommendation is `0.5785605418 * outerScale m/s` at original cadence. It comes from original target ball-joint forward travel in alternating half-cycle stance windows: Left `0 .. duration/2`, Right `duration/2 .. duration`; the explicit measurements are in `manifest.cadence`. The original goal forward excursions `0.4864007454 / 0.4763303048 m` are also retained. Native averageSpeed zero means an in-place clip, not an absence of locomotion.

The phase always follows actual accepted travel, so a blocked actor does not treadmill. This is an APP phase-distance policy, not native root motion or a zero-slip solver. Ball-joint horizontal slip proxy after applying the recommended uniform translation is median `0.220474`, p95 `0.484775 m/s`; this includes native heel/toe roll and is not a planted-vertex contact certificate. Source-compatible shared retarget and whole-body root support do not prove perfect target-specific friction or complete Animator parity.

Five NEW 0.25 s / 31-sample transitions are **APP smoothstep blends of original body/goal/muscle/direct inputs BEFORE the original Avatar/feet evaluation**. No post-IK matrix blend or manual foot/arm pose is used. The four weapon channels absent from the shared clip use the exact target Avatar defaults, matching its unchanged raw Walk. Full source paths resolve the direct channels. Exact exported target scope matches the immutable 0a binding certificate; unexported non-weighted Avatar helpers are not added to the rig.

Entry waits for one of four original idle quarter phases (maximum wait about 2.133 s), plays `enter_0..3`, and lands on Walk time 0.25 s. Exit waits for the Walk cycle boundary, plays `exit`, and lands on own idle time 0.25 s. Endpoints agree within `8.681e-8 m` per vertex component. These bridges are not original controller transitions. Native home-controller transitions are recorded in the dependency but not falsely applied to the shared Walk.

**Parent freezes navigation during idle/bridges.** `state().navDistanceBudget` is zero there; Walk allows accepted distance, and pending exit clamps it to the next source boundary. Moving farther than that budget is refused instead of silently dropping travel. Parent plans/stops routes at the reported boundary; arbitrary immediate stops use cancellation/restore, not an invented arbitrary-phase bridge. Positive-duration bridge time comes from the injected clock.

## Parent import contract

```js
import {verifySharedWalk, createSharedWalk}
  from './assets/cantina/shared-humanoid-walk/player.mjs';

// Bytes supplied through the owner's existing static asset/cache loader.
const receipt = await verifySharedWalk({
  manifestBytes, modelBytes, clipBytes, // idle, walk, enter_0..3, exit
  definition: 'THEMANDALORIAN',
  avatarSha256: 'be0263ba487c47458b5a97d3fd9014c85efd6a75093033126a0a963941a7f5f3'
});
// Confirm ownership, stop the old pose writer, restore original reference TRS.
const player = await createSharedWalk({
  root: exactLoaded9bRig, receipt, outerScale,
  lease: {
    isCurrent: () => ownerStillHasExclusivePoseLease(),
    setRootSupport: ({worldLift}) => setExternalSupportOnly(worldLift),
    release: () => releasePoseLease()
  },
  reserveClearance: envelope => reserveWholeRouteAndWeaponSweep(envelope),
  ground: envelope => ({
    verified: true, planar: true, coversEnvelope: true,
    id: 'actual-parent-floor-plane', revision: floorRevision, y: baseY
  }),
  rootFrame: () => ({modelSha256: exactModelSha256, baseY}),
  support: 'measured-root', reducedMotion: false
});

player.update({now: seconds, distance: cumulativeAcceptedWorldTravel});
player.setMode('walk');
// Each parent tick: advance nav by at most state.navDistanceBudget;
// pass its ACTUAL accepted distance. Freeze nav while the budget is zero.
player.update({now: seconds, distance: cumulativeAcceptedWorldTravel,
               eligible: stillOwnedAndNoCompetingMotion, modelSha256});
player.setMode('idle'); // parent respects distanceToExit/navDistanceBudget
player.pause(true);    // modal; parent freezes nav
player.hidden(true);   // privacy; no pose advancement or queued catch-up
player.stop('account-switch');
player.dispose();
```

`reserveClearance` must return an idempotent `{release()}` or refuse. The floor callback is a geometry certificate from the parent, not a claim that this module discovers the Cantina floor. `rootFrame.baseY` excludes APP support; the actual wrapper Y must equal `baseY + worldLift`. New floor revisions may move the same horizontal plane if parent moves its base coherently. All inputs are source units before the declared uniform outer scale.

The parent lease must suspend every other mixer/CPU pose writer on this rig. This module creates **no mixer**, renderer, timer, RAF, fetch, poll, ownership store or nav engine. Parsed immutable source clips are shared in one bounded seven-entry cache, including across four independent players. Initial hash/reference/skin validation runs once, not every frame; parent must retain immutable geometry/bind buffers. Per-frame model/generation changes revoke the lease or set `eligible:false`.

On normal stop/dispose, reference pose and zero external support are restored before lease release; parent resumes its prior mode after reacquiring control. On lease loss the adapter does not overwrite the new owner's pose/support. Invalid creation before ownership transfer leaves the caller responsible for releasing its offered lease; successful creation and later failures release their reservation/lease once. Reentry requires a fresh lease and reference pose. No borrowed geometry, material, texture or skeleton is disposed. Reduced motion holds the original idle sample and refuses Walk. Pause/hidden changes resynchronize injected time/distance without catch-up. Updates require monotonic values, at most one second and two strides per call; arbitrary dt should be split by the parent. `sampleReference` is an isolated inspection method, not another scheduler.

## Evidence and limitations

The following two errors have different meanings and must stay separate:

* Original source positions/weights/inverse binds versus the corrected GLB, under the SAME bone transforms: max `9.8082e-9 m`. Runtime reproduction of immutable poses also passes at original keys and off-grid times.
* Unchanged baked Walk versus the **later original native caller/matrix trace**, 162 full-cycle frames and four hash-verified native matrix goldens: max `0.010198657 m` at foot vertex 582 around 0.275 s; hand maxima `0.001624099 / 0.002134634 m`. This is retained source sampling/baked-pose discrepancy, not repaired by root support. This package does not claim native Animator bit parity. `native-replay-comparison.json` records each frame and original/baked worst points.

The old negative native-IK search is neither deleted nor relabeled. Its missing native contact correction is replaced here only by an explicitly APP-authored placement capability authorized by the user. No floor shift, new normalization, source-curve edit, weapon concealment, per-bone correction or tolerance waiver is used. The global root support can produce visible whole-body bob; it does not reconstruct foot roll/friction, dynamic terrain IK, fingers or a native social graph. Prior native Run remains available and untouched.

The local Edge/SwiftShader fixture loads the original GLB with embedded textures and rifle. It renders 161 frames over the entire cycle, captures eight phase frames, a foot closeup, and idle/bridge/distance-driven Walk/exit/idle frames at one fixed camera (plus explicitly closer feet camera). Independent whole-mesh browser measurements: raw minimum `-42.1972664 mm`; supported minimum `-1.5043e-7 mm` (floating-point roundoff), supported positive minimum-vertex maximum `+3.7361181 mm`. Run / raw shared Walk / supported shared Walk use identical assets and scale. Review floor, lights, shadows, camera, side-by-side positions and navigation are APP-authored; no native Cantina/environment parity or live integration is claimed. Browser errors/external requests: zero; outstanding reservations/shared-resource disposals after player teardown: zero; renderer geometry/texture counts after fixture cleanup: zero.

Evidence: [raw versus supported feet](../work/shared-humanoid-walk/feet-raw-vs-supported.png), [full-body phase](../work/shared-humanoid-walk/comparison-0.833.png), [entry midpoint](../work/shared-humanoid-walk/handoff-0.125.png), [returned idle](../work/shared-humanoid-walk/handoff-idle-return.png), [browser proof](../work/shared-humanoid-walk/browser-proof.json), [full frame metrics](../work/shared-humanoid-walk/frame-metrics.json), [independent native comparison](../work/shared-humanoid-walk/native-replay-comparison.json).

The [complete scoped file/hash inventory](../work/shared-humanoid-walk/handoff-inventory.json) includes the additive player, five bridges, pinned manifest, seven tools, test, documentation, source-input/native traces and visual evidence. Generated decoder import copy and redundant intermediate bridge-input log remain local and are not shipped. The focused Node suite passes all 11 tests, including full-cycle support, off-grid raw vertex reproduction, all four entry phases, distance/variable timestep, scale/dynamic floor guards, stale identities, competing/lost leases, abort/reentry, four-instance shared cache and borrowed-resource lifetime.

Reproduce serially with low thread counts; no root build is needed:

```powershell
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
node tools/shared_humanoid_walk_inputs.mjs
python tools/shared_humanoid_walk_bridges.py
node tools/shared_humanoid_walk_measure.mjs
node tools/shared_humanoid_walk_native_compare.mjs
node --test --test-concurrency=1 tests/shared-humanoid-walk.test.js
node tools/shared_humanoid_walk_browser.mjs
node tools/shared_humanoid_walk_inventory.mjs
git diff --check
```

The source-input generator reuses hash-pinned original decoder `a0767295fa76b377707a314134a85227174c95c1b63a23e43369599f532eddd7` from existing local tooling, with generated import copy confined to this work directory. The Python bridge evaluator imports the immutable offline AnimatorCPU; no old entrypoint or output directory is executed. The browser starts one local static-GET server and one Edge instance, denies external/non-GET requests and closes both in `finally`. No game process, account data, helper/RPC, root source, old package, publication or deployment is involved.
