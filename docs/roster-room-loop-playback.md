# Original idle-loop playback policy

The 0.01-source-unit seam cutoff is **an assistant diagnostic, not a native invalidity rule**. Existing moving source cycles can be repeated without inventing smoothing. This extension supplies an explicit `raw-source-repeat` display mode and an original-code-verified forward time leaf; it does not turn uncorrected samples into native LoopBlend output or change the parent's existing admission policy.

Base: `19fbd4acc591f69c065cbcb9d4afd893f279e081`; branch: `codex/roster-room-loop-playback`. All old model, pose, skin, player, provider and room files remain unchanged. No account data was read. Anakin/Leia bindings and primary's 198 moving actors/release path are outside this task.

## Findings and scope

Exactly **22** old `5a96f383914fbd2970eb9daa7c3cd7a3d1ef69ea` cycle receipts have `proof.wrapSeamMaxVertexDisplacement > 0.01`. The old finalize script simply copied the last emitted sample's maximum weighted-vertex displacement from frame0 into that metric. The old player itself contains no 0.01 cutoff; its wrapping and left-sample-hold policy are application choices. The source docs warned about LoopBlend but did not establish a native freeze requirement.

The requested 14 labels include Jango Fett, whose moving cycle belongs to later skin recovery `6c01ab393c66a859ea7c108982014b199073c9f3`. That receipt has no old `wrapSeamMaxVertexDisplacement` field. It is audited separately as the **23rd supplemental case**, not silently added to the old22. All 14 requested source identities are covered. This is source scope, not a remeasurement of held-account animation counts.

All23 selected clips have `m_LoopTime=true`, state `m_Loop=true`, no authored mirror, and original Animator `m_ApplyRootMotion=false`. Own prefab/Avatar/controller/clip hashes are verified against installed cache and immutable receipts. Original start/stop/rate, wrap/Legacy/compression/high-quality-curve flags, all root bake/keep-original/LoopBlend settings, state speed/offset/feetIK, default-vs-Homescreen selection, overrides, exact source hierarchy/skins and input dependency hashes remain available in the pinned catalogue and old receipts. `m_WrapMode=0` is not substituted for the explicit Mecanim loop flags. We do not have source `.meta` importer files; the installed imported clip data is the evidence.

Both original Batcher and Geonosian Soldier explicitly have **LoopBlend=false**. The original binary's LoopBlend-gated correction branch bypasses correction when its flags are false. Their original imported endpoint pairs are genuinely different (16 and105 scalar pairs respectively). Native looping does not imply identical endpoints or a mandatory zero-seam display. For these two, the label “missing original loop correction” is not supported by the authored LoopBlend flag. Geonosian Soldier is one of the requested14.

For the other **20 old cases plus Jango**, LoopBlend=true remains an explicit fidelity boundary. Raw source repetition is available and honestly labelled; complete native pose closure is not implemented. No endpoint shifts, artificial crossfades, easing, floor lifts, matrix interpolation or hand-authored motion is introduced. This pass exports **zero replacement cycles** and changes zero old matrices.

## Endpoint and body/prop measurements

The exporter uses `ceil(duration*rate)+1` samples. Tiny float32 stop-time differences often produce an extra terminal sample; the old modulo clock normally selects an earlier grid frame (and its `1e-7` frame-index bias can select the terminal frame extremely close to exact-grid boundaries). These facts must be measured rather than assumed to fix the seam.

Replaying the actual last selectable frame instead of the last emitted sample changes geometry by at most **8.18e-7 source units** in this scope. Thus duplicate/end-stop precision does **not** explain away these seams. All source/imported `m_ValueArrayDelta` first/last pairs match raw source scalar samples **exactly**, for all23 clips: the endpoint difference is already present in the imported original data. Original Unity code also samples clip start/stop to construct these pairs. The scalar sampler, pose evaluation and weighted geometry proof are distinct from the unimplemented loop-pose correction stage.

Maximum old-player last-frame→start weighted-vertex displacement, in original Unity world units (no metre assumption or universal actor scale):

| Model key | Binding | LoopBlend | Maximum seam |
| --- | --- | --- | ---: |
| admiraltrench | Generic | on | 0.010013 |
| ahsoka_adult | Human | on | 0.021699 |
| batcher | Generic | off | 0.116459 |
| bobafett_old | Human | on | 0.011862 |
| bossk | Human | on | 0.012385 |
| captainithano | Generic | on | 0.023084 |
| captaintarpals | Generic | on | 0.029625 |
| chirrut | Human | on | 0.010427 |
| crosshair_s3 | Generic | on | 0.040312 |
| geonosian_poggle | Generic | on | 0.010076 |
| geonosian_soldier | Generic | off | 0.012338 |
| geonosian_spy | Generic | on | 0.012599 |
| grandinquisitor | Human | on | 0.018780 |
| han_tfa | Human | on | 0.019830 |
| kylekatarn | Human | on | 0.017247 |
| kyloren_tros | Human | on | 0.017702 |
| missionvao | Human | on | 0.024740 |
| pao | Human | on | 0.010889 |
| taronmalicos | Human | on | 0.015634 |
| troopershore | Human | on | 0.011290 |
| urorrurrr | Human | on | 0.013336 |
| wrecker | Human | on | 0.018265 |
| jangofett (supplement) | Human | on | 0.016571 |

Per-renderer measurements avoid pretending that the largest value identifies a body-wide defect. Geonosian Soldier body is 0.0055395, wings0.0123382, soldier mesh0.0082944, exact `unit.wep_rfl_geonosian_pre` attachment0.0103910. Bossk's body mesh is0.0123846; rifle0.0009097. Every renderer identity and metric is in the catalogue; names are retained without guessing anatomical categories for unfamiliar nodes. Jango uses its original recovered single-index skin inputs, not fallback GLB weights. Source-weighted replay error across all measured cases is at most **1.71e-7**.

`source/visibility-bindings.json` records original renderer enable/hierarchy-active flags, unchanged root basis, no-target channels and renderer-curve context for all23. There are no renderer-enabled curves in these selected cycles. Original prefabs include43 disabled/inactive renderers; among the old exported metric meshes, Boba Scion's aiming mesh is authored inactive (its0.00418 seam is not the global maximum). His missile mesh supplies0.01186 while his body is0.00630. The old maximum includes exported geometry independently of live visibility. Original108 unbound/no-target channel receipts remain unchanged and are not reassigned to similar bones. No current visibility or root-motion extraction is guessed.

## Original engine evidence

Installed `UnityPlayer.dll` SHA-256: `3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324`. `source/native-time-proof.json` pins exact RVA byte hashes/disassembly and406 numeric goldens. Original code ran only in bounded offline Unicorn memory; no DLL was loaded into the game or a live game process.

| Original RVA | Proven scope |
| --- | --- |
| `13EC400–13EC6ED` | Time wrapping/clamping, normalized offset, direction and optional rate-quantization leaf. Implemented subset: forward, unmirrored, rate=0. |
| `B99670–B9973E` | Reads original start `clip+5F8`, stop `+5FC`, clip cycle offset `+608`; invokes that leaf, then original `BB75F0` scalar sampler. |
| `13F1F83–13F2056` | Samples original start/stop and stores paired first/last scalar values in the `+938` array. |
| `13CE619–13CE66F` | Original serialization associates `m_LoopBlend` with `clip+952`. |
| `B9A4AC–B9A4D7` | Runtime-loop gate AND original `clip+952` supply a correction flag; the larger original caller passes it into `B99A70`. |
| `B99A70–B99B72` | With both correction flags false, original code returns without entering the correction path. Offline execution visits only `B99A70`, `B99A93`, `B99B5D`. |

The gate proof is a **specific original path**, not execution of the whole Generic/Human Animator. With LoopBlend enabled, native code gathers endpoint transforms and calls correction functions including `BC48F0`; full binding/muscle/root/IK composition is not certified here. No guessed correction is published. Candidate-call/ref scans in work are research traces; unrelated candidates are not asserted to be loop logic.

The port's supported forward unquantized leaf is:

```
a = float32(start); d = float32(float32(stop) - a)
x = float32(float32(normalized) + float32(offset))
cycle = trunc(x); phase = float32(x - cycle)             // loop=true, x>=0
sourceTime = float32(float32(d * phase) + a)
// Non-loop branch clamps normalized to [0,1] and ignores offset.
```

It matches all406 offline original-code executions exactly (zero ULP), including nonzero clip starts, offsets >1, next cycles, near-boundary float32 values and large normalized times. The native function also has reverse-direction and rate-quantization branches; they are **not** silently inferred from clip sample rate or exposed as supported runtime modes. Current Animator normalized time, effective parameter overrides and quantization selection remain parent/runtime inputs. The helper composes elapsed time using explicitly selected serialized state speed/offset, not a recovered full FSM clock.

Five requested rigs bind float `IdleSpeed`, native ID/CRC `3698561316`: Bossk, Smuggler Han, Mission Vao, Shore Trooper and URoRRuR'R'R. Original controller float defaults prove value1. Bossk's authored state speed is `0.6000000238418579`, offset `0.699999988079071`. **Current live overrides are unknown.** The clock requires explicit `parameterPolicy:'serialized-controller-defaults'` for these cases. It rejects other dynamic/mirrored states rather than guessing active inputs. Default-state records, preferred Homescreen leaves and a caller-selected replay state are separate claims; none establishes current game state.

## Parent integration contract

`assets/roster-room-loop-playback/policy.mjs` is additive and has no Three import, renderer, timer, mixer, pose mutation, GPU allocation or actor lease. It fetches only its private-subpath catalogue. Parent retains source-weight restoration, exact source-ID mapping, model lease, original matrix columns, `N*inverse(M)`, one reflection, species scale, root motion/contact, account scopes and render-loop ownership. Existing player/store packages and payload bytes stay unchanged.

```js
const catalogue = await loadLoopPlaybackCatalogue({
  resolveAsset: projectAsset, // (projectRelativePath:string) => string|URL
  expectedSha256: PINNED_CATALOGUE_SHA256, // work/.../inventory.json
  fetcher, signal
});
const receipt = classifySourceLoop({
  catalogue, modelKey, sourceMetadataSha256,
  modelSha256, clipTreeSha256,
  mode: 'raw-source-repeat' // one explicit parent display policy, not 23 approvals
});
// May consume receipt with the parent's existing source-sample clock instead.
const clock = createSourceLoopClock({
  receipt, state: {machine: 0, index: 0}, // exact ID from receipt.states, not arbitrary
  parameterPolicy: 'serialized-controller-defaults',
  phase: 0, signal // nonzero [0,1) crowd phase is APP-authored
});
const selection = clock.update(deltaSeconds); // parent calls; no internal loop
if (selection) {
  // Existing parent source-local adapter applies the pinned old payload's
  // selected frame, including sparse/no-target/renderer-state semantics.
  parentApplyExactSourceFrame(selection.frame);
}
clock.dispose(); // logical clock only; parent releases/restores its actor lease
```

The example state ID must be replaced with the chosen model's exact `receipt.states` entry. `loadLoopPlaybackCatalogue(...)` returns a deep-frozen, SHA-validated catalogue. `classifySourceLoop(...)` returns a frozen `source-loop-display-receipt/1`, checks exact metadata/model/clip hashes and refuses `native-corrected` or substituted cases. `poseCorrection` is `authored-off` or `authored-on-not-reproduced`; `available:true` means the explicit raw-sample mode is available, **not** native correction certified. Already-verified parent metadata/data leases remain mandatory: this helper does not replace old matrix/payload/skin hash checks.

`nativeForwardClipTime({normalized,start,stop,offset=0,loop=true})` returns `{sourceTime,phase,cycle}`. It validates finite forward inputs, nonnegative start/time, positive float32 duration, offset `[0,2)`, and normalized time ≤2²⁰; large values beyond that explicit precision boundary reject. Explicit low-level `speed`/`quantization_rate` inputs accept only1/0 respectively; unsupported native branches reject rather than being ignored. It is a math leaf, not account state or full engine playback.

`createSourceLoopClock(...)` returns `{sample,seek,update,reset,setPaused,setVisible,setReducedMotion,getDiagnostics,dispose}`. `sample/seek(seconds)` and `update(deltaSeconds)` return `{frame,sourceTime,sampledSourceTime,phase,cycle,state,stateSelection,phaseProvenance,poseCorrection,mode}`. `sample` is pure; `seek` sets elapsed; `update` advances only while visible/unpaused/not reduced-motion; invisible returns null. Reduced motion holds the proven selected-state initial sample (including source offset), not a fabricated rest pose. Reset restores logical elapsed0; dispose/abort stops future updates; reentry creates a new independent clock. Negative/nonfinite inputs, unknown state/metadata/model/clip, unsupported parameter/mirror policy and forged receipts reject. No per-actor metadata duplication, smoothing or source-matrix decomposition occurs.

The optional clock's float32 source-time math and APP grid-hold choice can differ at an exact-frame rounding boundary from the old player's double-precision modulo. Parent can use **classification only** to remove its blanket static gate while retaining its already validated clock. No requirement here changes the 198 already moving actors or delays release. Proposed policy hook: choose raw-source-repeat globally for verified own moving cycles, keep quantitative seam/fidelity diagnostics, and reserve “native-corrected” for genuinely recovered correction. This hook is documented, **not applied to primary files**.

## Checks and practical boundary

Four JS tests and three Python tests cover all23 identities/old22/requested14, immutable old metadata and compressed payloads, exact native byte ranges,406 offline code executions, authored/default-vs-unknown parameter selection, start/near-end/next-cycle math, nonzero start, large delta, negative/invalid inputs, pause/visibility/reduced-motion/reset/reentry/abort and hash substitutions. Old351/skin catalogues, helpers and matrices were not changed.

The isolated browser consumes original Generic Geonosian Soldier and Humanoid Bossk model/skin/matrix receipts through an injected parent-like source-local adapter. Original held-out boundary vertex probes match within **9.95e-8** source units. Both move over the cycle (probe-component movement0.03086 /0.06160). Presented wrap comparison changes16,602 /14,682 pixels in the two viewport halves; that displays source stepping/seams, **not proof of corrected native closure**. Review materials/lights/shadows/camera are APP-authored and labelled. One renderer;13 draw calls /10,680 triangles including shadows/floor. CPU store ends with zero bytes/leases; zero browser errors. Requests are loopback `/starwars/` GETs only, no helper/API/external/game calls. Fixture browser/server stop in `finally`.

Reproduce serially:

```
python -B tools/roster_room_loop_playback_export.py
python -B tools/roster_room_loop_playback_native.py
python -B tools/roster_room_loop_playback_inputs.py
node --test tests/roster-room-loop-playback.test.js
python -B -m unittest discover -s tests -p test_roster_room_loop_playback.py
node tools/roster_room_loop_playback_browser.mjs
git diff --check
```

Read-only extraction uses pinned `4958ec8`/`bda206e`/`4ce3db1` source basis/pose helpers and prior `5a96f38`/`6c01ab3` receipts; exact imported helper Git/working hashes are preserved in `assets/roster-room-animated-idles/source/sampler-proof.json`, while each case pins metadata/matrix/catalogue bytes to this task's exact base. Existing own source probes are imported without entrypoints. No source assets or other checkout files are written.

**Advanced:** all22 old flags and the explicit Jango supplement now have validated unchanged-source repetition receipts, time-leaf proof and measured body/prop boundaries; all requested14 can use that parent-chosen display mode. **Native corrections newly implemented: 0.** Two authored-off cases no longer have a source basis for the blanket “correction missing” label. Remaining21 authored-on cases retain exact LoopBlend/FSM/IK/finger/current-parameter fidelity boundaries without requiring static display. Actual live214 admission remains primary-owned.
