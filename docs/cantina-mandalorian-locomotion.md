# Original Mandalorian run enabled with native feet preparation and restored source skin

Base `51d76a87dd92c9a94ecbd49ac1eb753904594526`, branch `codex/cantina-mandalorian-locomotion`. This is a positive **original own-run** asset/player milestone. It supplies complete native home idle, complete native run, and five explicitly local transition bridges. Slow walking remains disabled. Production holoboard routes, congregation, activation queues, gaze, account feeds and room sizing remain the primary owner's work; this package does not complete their scene integration or claim native Cantina AI behavior.

No previous tracked file was changed. Pre-existing untracked `output/owned-poses-v2/` remains untouched. No other checkout, account, helper, game/client process, RPC, refresh, spending, root build, push or deployment was used. Installed game/cache files were read only. The only executed installed code was audited arithmetic inside a bounded Unicorn virtual CPU, with no OS imports, callbacks, game globals, accounts or network.

## Identity and model handoff

The owner-confirmed mapping is **three owned-roster fallback representatives**, C3pee0/HandoCumriseian/HandSolo: `THEMANDALORIAN -> mandalorian -> unit.char_mandalorian_pre`, bundle `char_mandalorian_pre`. There is no selected native portrait. Runtime ownership remains a fresh caller-supplied boolean. The KelDor portrait-only Sebulbah proxy is a separate unknown model, and Beskar is a distinct rejected variant. This package does not infer ownership from appearance.

The owner's 32-bone reference rig **passes structurally**. However, a new complete-body comparison found that its rebaked vertices/inverse-current bind matrices do not reproduce the original skin under deformation. The largest run error is **31.812375 mm**, right-hand mesh vertex 127 at 0.533333 s, weighted to original right elbow/wrist/shoulder bones. Home idle reaches 35.377335 mm error. Feet alone did not expose this problem. This is measurable skin algebra, not a verdict based on different container hashes, and is useful evidence for the primary's independent arms diagnosis; it does not diagnose every reported crossed-arm actor.

**Use this package's `mandalorian.glb` for enabled playback.** It retains the exact same node/bone/reference tree, native unit-root placement, UVs, topology, semantic weights, original weapons/materials and 12 embedded textures. Only active original body meshes' POSITION/NORMAL accessors and skin bind matrices are restored directly from the read-only native mesh arrays and `m_BindPose`. No joint, proportion, weapon attachment, root offset or texture is invented. Previously inactive fist alternatives are excluded. The rigid weapon skin/mesh data is unchanged. Original source-skin evaluation and the restored GLB now agree over every body vertex in the complete cycles within **9.81e-9 m**. Source bind matrices are represented as their nearest float32 values in GLB.

The earlier owner GLB must be replaced for this player. `verifyMandalorian()` rejects its known rebaked geometry even though its bones match. Actual loaded mesh positions/normals, native skeleton binding order and inverse binds are checked too, so a receipt for the corrected bytes cannot accidentally enable an older loaded model. Three's generated mesh suffixes are not guessed: loaded meshes are matched by unique original geometry hashes, then their exact skin bindings are checked.

| Evidence | SHA-256 / exact binding |
| --- | --- |
| Original owner GLB, 745,952 bytes | `53912c2f726ba6dcdd24440e9b291c73a99329e3b11378402864b23192e0886f` |
| Restored original-skin GLB | `9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20` |
| Unchanged 32-bone/reference fingerprint | `cd46d2e9e7bfa567d9a1c34f52d4742b13d510a6bdbdff78167442b0db4b0c01` |
| Restored geometry/skin fingerprint | `c91c27cfd9245aed4699ee0489628b91caa6c18a8bdd62f45b331416f214bbbd` |
| Unchanged 12-image fingerprint | `9aaef09cc427b43307a2356d6f41cbb9e8028be4aa738a6ef302eb2053c9093c` |
| Original Avatar | `-1418653098093040224`, tree `be0263ba487c47458b5a97d3fd9014c85efd6a75093033126a0a963941a7f5f3` |
| Original controller | `3161179701736615174`, tree `851c8cf46e1978d64745f5eb7d7fe596b456126d79d12f33578ba0ce427c9803` |
| Native model bundle | `5ffc55905af3a99e4aa37fd8d8cd0d55fd705ad58f5e9415d4ea438b7c87351c` |
| Installed UnityPlayer | `3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324` |

The owner archive `1de8b6770f944732619566e17b2a6bb63224835d1a5d354084daa08fecb0de5b` and its source files remain unchanged. Full before/after numerical evidence, worst vertices and weights are in `source/owner-skin-comparison.json`; the original native arrays/bind poses are in `source/native-skin.json`. No original source mesh is replaced by procedural geometry.

## Original Animator preparation recovered

This executes the original Animator preparation path, beyond the earlier direct `AnimationHumanStream.InternalSolveIK` experiment:

| Installed RVA | Observed operation |
| --- | --- |
| `0xB5F810` | Original evaluation-settings constructor |
| `0xB6751A` | Static Animator worker caller of preparation |
| `0xBB33C0` | Human pose preparation, scale/body conversion and feet flag dispatch |
| `0xBB1D10` | Actual per-foot preparation, called twice; parent-motion/history branches, spacing, foot goal and weights |
| `0xBB200F`, `0xBB2026` | Original prepass writes foot translation/rotation weights 1 |
| `0xBB35A0` | Native goal/hint preparation and solve dispatch |
| `0xBCC0E0` | Original bone-derived hints; their default weights stay zero |
| `0xBD6F10` | Native human IK solver |
| `0xBB38F0` | Original postpass/copy/twist orchestration |
| `0xBB9130` | Full native 35-node Avatar rebind to the exact reference skeleton |
| `0xB675C3`, `0xB675E1` | Static worker callers of solve/postpass |

The public stream API `0x149010 -> 0xB9E510 -> 0xBD6F10` is a different caller path. It is no longer used as proof of Animator defaults. The new replay records **296 executed basic-block RVAs** and refuses code outside audited preparation/math ranges. Each native call has a two-million-instruction ceiling, read/execute-only installed image, private bounded input/stack RAM and a return sentinel. PE bytes are never loaded into the OS loader or an original client process.

The constructor supplies byte `0x10=0`, byte `0x15=1` and its other original defaults. The original target states `Homescreen Idle` and `Run` both serialize `m_IKOnFeet:true`; that flag enables the observed settings-byte `0x13` branch. The actual prepass resets default constraints, then writes foot T/R weights **1/1**; hand weights remain **0/0** and all hint weights remain **0**. These values are measured at the solver entry, not chosen to fit a floor. Native bone-derived hint positions and the prepared goals are preserved per sample. Disabling the state flag produces zero weights and different native poses. Changing the positive timestep from 1/120 to 1/30 leaves the isolated in-place/default-history output identical.

Original body-relative clip goals are expanded to normalized character-root space by original RootT/RootQ, inverse to the observed `0xBD53A0` serialization. Native `0xBD6450` then applies the exact Avatar human scale **1.067516803741455** and foot-bottom/axis relation. The prepass, solver and full Avatar postpass execute their original arithmetic. There is no extra hand-supplied foot-roll correction, tuned hint, plane projection, global shift, planted-leg constraint or per-frame sole correction. Original direct cape/weapon channels override only their own original bindings after the Avatar remap.

`source/animator-preparation.txt` contains exact-span disassembly/hashes, including caller evidence. Excerpts/PE unwind fragments are labelled as such, not falsely hashed as entire methods. `source/controller.json`, raw original idle/run clips, decoded curves with original values/tangents, serialized foot-state evidence and independent native replay goldens are included. Native compressed RootQ/goal channel amplitudes are preserved as inputs; emitted Three/glTF rotation representations are unit-normalized. No source curve is rewritten to repair contact.

**Limits:** this certifies isolated single-state/default preparation and the local native-input bridges. It does not certify the entire live Animator, arbitrary history/stabilization settings, game callbacks, visibility events, root loop-blend stage or controller layers. Byte `0x10` is described by its observed history/stabilization behavior, not an invented recovered C++ symbol. The original controller's whole runtime state scheduling is not emulated. No claim of actual game output/frame parity is made.

## Enabled motion and measurable contact

All cycles include the native endpoint, 120 Hz samples **and all original decoded key times**, against the same nominal placement and original skin. Sole probes are original ankle/ball-weighted near-floor skin. Bounds include the full body, cape and both original weapons. Internal steps, pivots, body COM travel and run flight are retained. External unit-root matrix change is exactly zero.

| Trace | Duration / samples | Lowest sole band at nominal scale | Status |
| --- | --- | --- | --- |
| `hmn_pst_mandalorian_homescreen_idle` | 8.533334732 s / 1,426 | +1.563..+4.112 mm | Enabled original home idle |
| `hmn_pst_mandalorian_run`, clip `-5257989826055437004` | 0.666667938 s / 89 | **−17.292..+275.223 mm** | Enabled **run**, original-source extent explicitly classified |
| `hmn_barpatron_walk` donor | 1.333333492 s / 183 | −42.197..+3.736 mm | Disabled adaptation; no verified target slow walk |
| Four local idle-to-run bridges | 0.25 s / 31 each | minima −6.027..−5.158 mm | Enabled local pre-IK transitions |
| Local run-to-idle bridge | 0.25 s / 31 | minimum −7.166 mm | Enabled local pre-IK transition |

The run's worst negative extent is original `mandalorian_mesh` vertex **582**, **96.77419% Right_ballJNT / 3.22581% Right_ankleJNT**, at **0.433333 s**. Only two samples go below −10 mm (0.425 and 0.433333 s); 24 union-grid samples have any negative extent, including submillimetre contact. Original mesh/bind-pose skinning independently reproduces the run's minimum within **1.40e-8 m**; restored GLB full-body error is below 9.81e-9 m. This is the source mesh under the recovered **native default** evaluation, not an unknown target-rig transform or a fitted threshold. It is retained and reported as original toe-skin overlap. The run is not represented as penetration-free, and this is not a measurement of the running original game. A consumer requiring zero toe overlap must decline this original motion rather than shift it. The larger donor overlap is not certified.

Run source average speed is **zero/in-place**, cycle frequency about **1.5 Hz**. Original left/right native foot-goal forward excursions are **0.908051 / 0.909113 nominal metres**. These are excursion facts, not an authored navigation speed or promised no-slip stride. `navigationSpeed:null` is intentional: source contact-phase velocity is variable, so a single precise native nav speed cannot be recovered from averageSpeed=0. Primary must choose and validate cadence/nav motion in its own room; the fixture's 1.6 units/s is explicitly illustrative. No artificial root travel is baked into the source clip. Heading remains actor **−Z**.

The run's upper body is the original tucked/two-handed source pose visible in the frames, not a newly relaxed social gesture. Native hand IK weights are zero. There is no generic human-rest subtraction, arm offset, mirrored arm fix or fabricated expression. Absolute native Avatar axes/remap supply the arm rotations. This does not claim that every perceived arm placement or separate character in production is fixed.

Existing home idle, look-left and shoulder findings from the grounded milestone are not reopened or re-exported here. The player schedules only this native home idle/run and its labelled local bridges. Original fidget/gaze scheduling remains owner work.

## Transitions and placement contract

The original controller has **no native home-idle ↔ run social edge**. Its retained home edges connect battle Idle/HomeScreen Idle: normalized durations 0.016513524577 and 0.021208563820, reverse offset 0.010456585325, exit-time false. Its combat SpecialTrans/attack routes are not played as ambient motion.

A 0.25 s post-IK bone-track crossfade failed an exhaustive sampled check: **−70.272 mm** minimum skin Y across 3,968 samples (16 run phases, four idle phases, both directions). That rejected result remains in `manifest.rejectedPostIKBlend` and tests. The production adapter does **not** use that crossfade.

Instead the five local bridges linearly blend the unchanged source human scalar inputs and hemisphere-aligned root/goal quaternion channels before original native feet preparation/IK; direct original cape/attachment rotations use quaternion interpolation. Original endpoint input amplitudes are retained. These are local adaptation traces, explicitly named as such, not newly discovered native animation clips or recovered game transition timing. Their negative extents remain within the prior −8 mm local pose validation policy; the threshold is not fed into their generation or silently widened. Maximum bridge/native endpoint skin discontinuity is **9.24e-8 m**.

Entry waits for the next home-idle quarter-cycle (maximum **2.133334 s**) and plays its corresponding 0.25 s bridge. Exit waits for run phase zero (maximum **0.666668 s**) and plays the 0.25 s exit bridge. Each bridge ends at target clip time 0.25 s, then the complete unmodified target continues. A stop/conflict is immediate and releases the reservation. Pause freezes progression, pending phase waits and mixer work. Native run loop endpoint differences are retained; no separate original loop-root blending is claimed.

All normalization remains the owner's existing nominal **1.75 m** binding, including unit-root scale/reflection **0.95830633036** and its original ground/centering matrix. No new constant ground offset was added. Positive **uniform OUTER scale** is required and verified against the loaded GLTF scene root's actual world scale. It must be outside the native unit root; never bake it into the curves or apply it twice. Scale changes require rebinding. The primary's room factor **1.982143** scales every world bound/contact/excursion/speed consistently. At that factor, native toe extent is **−34.276 mm world**, not falsely still −17.29 mm.

`worldEnvelope(1)` covers home/run/all bridges plus 0.12 m horizontal margin: radius **1.409366** nominal. `worldEnvelope(1.982143)` gives radius **2.793564**, margin **0.237857**, height reference **3.46875025** world units. Owner must reserve this entire swept volume through furniture and other actors, then validate its route. No room, table, actor scale or navigation source was edited to make it fit. There are no seat/cup/pair claims.

`manifest.headNeck` retains the exact proved `headJNT -> neckJNT -> spine2JNT` chain and numeric local axes/actor-right-in-parent vectors. Its `lookDownEnabled:false` remains deliberate: head axes alone do not certify an extra bounded gaze overlay. Primary owns look-down and head labels. Applying a generic head-X rotation or an extra default/reference-pose arm correction is not authorized by this package.

## Minimal owner import

Runtime needs Three.js and this new asset directory only. The exporter may reuse the prior read-only oracle packer and source package; runtime never imports them. Load model/clip bytes on demand using the owner's shared asset cache, verify once, then clone the verified restored model. No account names or state need enter the adapter.

```js
import { MANDALORIAN_LOCOMOTION as pkg, verifyMandalorian,
  createMandalorianLocomotion } from './assets/cantina/mandalorian-locomotion/player.js';

// originalSkinModelBytes must be this package's mandalorian.glb.
const receipt = await verifyMandalorian(originalSkinModelBytes, {
  definition: 'THEMANDALORIAN', modelKey: 'mandalorian',
  avatarSha256: pkg.source.avatarSha256,
});
const clipBytes = Object.fromEntries(await Promise.all(
  Object.entries(pkg.clips).filter(([, row]) => row.enabled)
    .map(async ([kind, row]) => [kind, await ownerAssetCacheBytes(row.file)])
));
// Stop previous motion, restore reference pose, apply uniform outer scale,
// and use the loaded/cloned GLTF scene root, outside its native unit root.
const motion = await createMandalorianLocomotion({
  root: exactModelScene, receipt, clipBytes, outerScale: 1.982143,
  mixer: existingPerRigMixer, // optional; getRoot() must equal exactModelScene
});
const request = {
  owned: callerConfirmedOwnedTHEMANDALORIAN, eligible: callerStoppedOtherMotion,
  reserveClearance: envelope => ownerReserveFullSweep(envelope),
  // Must return { release() {} }, or false to reject. Released exactly once.
};
motion.setMode('idle', request);
motion.setMode('run', request); // phase-gated bridge, then original own run
motion.update(dt, { eligible: ownerStillAllowsThisMotion }); // dt 0..1 s
motion.setMode('idle', request); // bounded phase-gated exit
motion.pause(true);             // hidden/modal: no mixer work
motion.pause(false);
motion.stop('walk-conflict');   // account switch: stop then dispose
motion.dispose();
```

`update(dt)` is the **sole updater of the per-rig mixer**, supplied or created. Do not also call that mixer's update from another owner. A global shared-across-actors mixer is rejected. The adapter only stops/uncaches its own actions/clips; it does not call stopAllAction on a supplied mixer or dispose shared geometry, materials, textures, skeletons or asset caches. One-player-per-root registration prevents competing players. Parsed clip data is shared in a bounded cache of the seven manifest-enabled clips. It creates no actor, RAF, perpetual mixer loop, listener, poll, account request or nav displacement. Its reservation is held across mode changes until stop/dispose. Caller owns doorways, paths, facing, cadence, actor counts, activation ordering and any source-compatible fidgets.

Read `state().active`: `native_run` is the full run phase, `enter_0..3`/`exit` are local transitions, `idle` is home. `pending` exposes the phase wait. Owner must account for that bounded delay rather than teleports or competing walking actions. The loader rejects wrong identity/Avatar, old rebaked skin, arbitrary rigs/Beskar, mismatched actual loaded skin, nonuniform/wrong outer scale, corrupt clip bytes, missing reservation and unconfirmed ownership.

## Verification and files

With thread limits set to one:

```powershell
$env:OMP_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:UV_THREADPOOL_SIZE='1'
python tools/export_cantina_mandalorian_locomotion.py
python -m unittest discover -s tests -p test_cantina_mandalorian_locomotion.py -v
node --test --test-concurrency=1 tests/cantina-mandalorian-locomotion.test.js tests/cantina-mandalorian-locomotion-browser.test.js
```

The offline exporter requires the unchanged installed DLL, read-only Unity cache/source package and the already installed pefile/Unicorn/capstone/UnityPy dependencies in prior local work folders. It writes only new locomotion paths. Runtime/browser does not need any DLL/cache. **Eight focused tests** cover original channel/tangent replay, actual native preparation/flags/defaults/hints/full Avatar goldens, timestep behavior, rejected native calls, source/rig/loaded-skin hashes, complete finite/unit transform tracks, source-skin/contact evidence, original endpoints, phase-gated local bridges, outer scale, ownership/clearance, pause/resume/conflict, account-style disposal and repeated teardown.

The fixture-only Vite build uses `configFile:false`, low threads, and `work/cantina-mandalorian-locomotion/browser-build`. Browser requests are only local static GETs; no helper/API/game request is permitted. The real-model browser check captures eight meaningful run times at each scale, native-input entry, returned home, external nav and nominal/room comparison. It checks zero page/console errors, zero blocked requests, reservation release counts, zero retained actions/bindings after teardown, no shared resource disposal during animation cleanup and zero GPU geometries/textures after final fixture-owner cleanup. The develop-web-game deterministic client also passes. No root build is run.

Visual evidence: [frame gallery](../assets/cantina/mandalorian-locomotion/evidence/index.html), [original run flight](../assets/cantina/mandalorian-locomotion/evidence/run-nominal-0.1667.png), [worst toe extent](../assets/cantina/mandalorian-locomotion/evidence/run-nominal-0.4333.png), [returned home](../assets/cantina/mandalorian-locomotion/evidence/returned-home.png), [outer scale comparison](../assets/cantina/mandalorian-locomotion/evidence/nominal-room-scale.png), [browser report](../assets/cantina/mandalorian-locomotion/evidence/browser-report.json). Frames were visually inspected for full deformation, attached original weapons, body/foot placement and restored home pose. The fixture is deterministic: use Advance 1/12 s or `advanceTime`; no background animation loop is left running.

Owned committed paths are the two new tools, the three new focused test files, this document, and `assets/cantina/mandalorian-locomotion/**`: model, manifest, seven enabled traces plus disabled donor diagnostic, player/rig helpers, fixture, raw/decoded source and native evidence, gallery/report/20 PNGs. Temporary decoder/input/native sample dumps and static inspection helpers stay under the new ignored work path. Prior failed traces are retained in their old packages. Browser/server children are closed before terminal reporting. No further integration or unrelated work follows this milestone.
