# Modern B7N5 / Gonk playback extension

This package enables **B7N5's own Humanoid idle** and **Gonk's own matched generic walk bindings** on the unchanged b904 Modern room. It adds no renderer, room, model, material, account actor, navigation or invented fidget. It is a supported default-state playback subset, **not a complete Unity Animator or full native loop-blend implementation**.

Base is `f712b478f0224f2c82f9ec70c3ec403cc4e549c7`; runtime is `b9040af366bb75357cfdc731f08c863859b8fe28`; original scene is `1e21851b8f3f6ac8711b7c41db4c126d496114c5`. Classic, Modern-default selection and primary integration remain owner work. Manual battles are paused. The permitted helper checkout was read only at its pinned commit; existing immutable files remain unchanged. No game process, account/helper API, credentials, deployment or additional worker was used.

## Exact parent contract

```ts
attachModernNativeNpcPlayback({
  room,                 // resolved, active b904 createModernCantinaRoom result
  THREE,                // parent's SAME Three namespace; only Quaternion is needed
  resolveAsset,         // (pinnedRelativePath:string) => string | URL
  fetcher?,             // fetch-compatible; default globalThis.fetch
  signal?,              // AbortSignal; abort after attachment disposes/restores it
}): Promise<{
  update: (absoluteRoomElapsedSeconds:number) => boolean;
  dispose: () => void;
  getDiagnostics: () => Diagnostics;
}>
```

Import `assets/cantina-modern-npc-playback/playback.mjs`. It imports only the pinned b904 pure scalar/clip-time helpers. It bundles/imports no second Three copy. Parent owns mounting, camera, renderer, clock, room disposal and actor/account state.

```js
const playback = await attachModernNativeNpcPlayback({
  room, THREE, resolveAsset, fetcher, signal,
});
// Explicit order, once per parent frame; absolute seconds, not delta:
room.update(elapsedSeconds);
playback.update(elapsedSeconds);
renderer.render(scene, camera);
// Scene replacement:
playback.dispose(); // restores its captured original local TRS
room.dispose();
```

`update` accepts finite nonnegative seconds, has no internal clock/timer/RAF/mixer, and supports deterministic seeking. State speeds and cycle offsets are source **1 / 0**. The two exact source clips wrap at their own durations; the unsupported loop-blend correction is explicitly diagnosed below. Do not also run another mixer on these same 31 targets. The original b904 `actorPlayback` diagnostics remain unchanged; combine them with this extension's diagnostics rather than overwriting that immutable runtime's report.

The resolver receives only `assets/cantina-modern-npc-playback/manifest.json` and `assets/cantina-modern-npc-playback/b7n5-idle-poses.f32`. It must retain the parent's loopback/protected `/starwars/` mount. No origin/device/API is hardcoded in the extension. Fetches use the injected fetcher, an internal abort signal and `credentials:'same-origin'`. SHA-256 checks guard the manifest and pose bytes; the manifest pins the original six serialized records, engine, source package and helper provenance. No game installation is read by the browser.

Attachment is all-or-nothing: pre-abort fetches nothing; late body/hash completion cannot attach after abort; corrupt inputs release the lease without posing nodes. A root-level Symbol lease rejects concurrent/duplicate attachment, including duplicate module instances. Identity guards require the original nine skins/1,723-node room and b904's two unsupported defaults. A newer factory already animating either actor is rejected, preventing double application. Every target must still have its source local rest TRS at attachment; the extension does not overwrite a pre-existing actor pose.

Only exact source target locals are written. It updates the two existing skeleton palettes after the parent room update; it creates/disposes **no** geometry, textures, images, materials, skeletons, renderer or WebGL context. `dispose` is idempotent, restores the captured local TRS while the room is alive, releases the lease/listener/table/curve references and permits reentry. If the parent has already disposed, update releases its references and returns false without restoring a dead scene. Update returns false after disposal. Caller must serialize lifecycle and rendering calls; no background work remains after load/dispose.

## Verified source identities and mapping

All source data belongs to installed `level2` / `sharedassets2.assets`, `env_home_pre`. Original serialized files are reused read-only from `assets/cantina-modern/animation/`; no duplicate room, GLB or texture package is emitted.

| NPC | Scene / renderer | Own Avatar / controller | Own state / clip | Enabled subset |
|---|---|---|---|---|
| B7N5 | actor **1680**, Animator **4392**, mesh node **1116**, skin **4479**, mesh **331** | Avatar **437**, controller **442** | `Idle`, clip **424**, `hmn_b7n5_cantina_idle01` | Original native CPU evaluation of 25 own Avatar bone locals; **3.000000476837158 s**, source 30 fps, sampled table nominal 120 Hz |
| Gonk | actor **880**, Animator **4391**, mesh node **696**, skin **4478**, mesh **333** | Avatar **441**, controller **446** | `Walk`, clip **434**, `gen_gonkdroid_walk` | **18** exact Transform bindings on six nodes, covering all **five** original skin bones; **1.3333333730697632 s**, source 30 fps |

Each own controller has one default state, one directly selected clip, no outgoing/AnyState transitions, speed 1 and cycle offset 0. Both original Animators have `m_ApplyRootMotion=false`, `m_StabilizeFeet=false`, and preserve their own source placements. State `m_IKOnFeet` is **false for B7N5 / true for Gonk**. Gonk's Avatar has an **empty Human skeleton**, so its serialized flag does not supply a Humanoid solver or invented foot targets.

The source actor objects carry UnitAudioComponent records **5521** (B7N5) and **5613** (Gonk), retained with their original header/hash/decode gaps in `actor-script-evidence.json`. B7N5's idle has no animation events. Gonk's clip requests **`PostAudioEvent("Play_VO_SW_gonk_chatter_amb_01")` at 0.06666667014360428 s**. Exact original fields are in `assets/cantina-modern-npc-playback/source-events.json`. The extension does not dispatch this event; callback/media resolution and playback remain explicit audio gaps, not a substituted sound. No source NPC navigation script was added or inferred from the state's `Walk` label.

Exact hashes are in `manifest.json`: clip 424 `cfe719ccbc102463ab5d2f17565c7b2ed51d19faa11f54847405cb347e617e2c`, Avatar 437 `a01cfd113f3e4d902166ef8e3b1f3ecc79af199cd023cbc951279ec8e3b9c224`; clip 434 `41a1b478c01a1f69b29bb6d7d62ba741f6dd9909f7e87d52f4f998eefcf9589d`, Avatar 441 `788d1b2848ab25cf7fd8a34be1cf3150e1018bac03c43f235335e5f68c53e4b8`. These are original serialized-object hashes, not hashes of reformatted JSON.

B7N5's original Scaler is node **100**, Gonk's **868**, both local scale 1. Their original actor local TRS and placements remain untouched. B7N5's internal Human scale **1.067516803741455** belongs to its native Avatar conversion and is applied there once; it is not a scene/actor multiplier. No Classic `.72` or `1.982143` factor is imported. Every output local is in the original source basis under the existing single Z reflection, with original skin weights/inverse binds. Parent mounting transforms remain external.

B7N5 path resolution uses its own Avatar TOS CRCs and unique suffix paths beneath its own Scaler, never global bone-name matching or another character's rig. Avatar root row zero and its mesh row are not applied; the 25 actual bone rows are mapped to exact scene node IDs. Gonk uses its original six joint paths, including rootJNT, and never moves the outer actor root.

The prior whole-clip rejection was conservative. Gonk's extra hashes **3978723492 / 4091673000** have no target in its installed Avatar/hierarchy and are absent from its skin palette. Their six position/rotation/scale records remain in the manifest as **unbound**, and no replacement target is fabricated. The 18 admitted bindings cover every visible skin bone and their joint parent. B7N5's extra direct hash **1589009365** likewise has no own Avatar/scene target and is not retargeted. This is proof of absence/coverage in this source package, **not a recovered full native missing-binding dispatch implementation**.

## Original Humanoid computation and curve evidence

Installed `UnityPlayer.dll` SHA-256 is **`3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324`**. Its original bytes are emulated offline, not loaded by Windows. Selected code spans, bytes, RVAs, hashes and disassembly are in `work/cantina-modern-npc-playback/native-entry-evidence.json`; executed block RVAs and original CPU outputs are in `native-goldens.json`.

The reused pure classes were copied/adapted into this milestone's own `tools/cantina_modern_npc_playback_oracle.py` from immutable actor-checkout commit **`4958ec83079fcf0995979e5b15b799c4ec595301`**:

- `export_cantina_mandalorian_grounded.py`: SHA-256 `75c7667bc40dba992c090bc668af8d09102a812eca34c669ad737743fb5527c1`.
- `export_cantina_mandalorian_locomotion.py`: SHA-256 `525d957601737734bf355322b5441c6593ed009728a8fb1c8d4c7e89dd935d7a`.

Only the classes were copied, with the foreign dependency-path insertion removed. No foreign entrypoint, output root, scene, GLB, animation or WORK file is run or written. Naming metadata is read from that same immutable commit; its file hash is pinned in the manifest. The original b904 scalar-bank parser is imported as a pure read-only function.

The VM packs **B7N5's own** Human skeleton/axes/limits, Avatar/default poses, mass/index/remap arrays, RootT/RootQ, 95 named source muscles and four source goal channels. Its Avatar has neither finger rig nor TDoF; the original native body-muscle path consumes the 55 body slots. The native settings constructor is **0xB5F810**; preparation **0xBB33C0**, solve/hints dispatch **0xBB35A0**, post/twist **0xBB38F0**, full own Avatar remap **0xBB9130**. Actual Human math includes **0xBD6450**, **0xBD6F10** when dispatched and **0xBD8790**. Feet policy comes from this own idle state, not Mandalorian settings. Private buffers and audited instruction limits prevent OS/client callbacks or running-game state access.

Source quaternion compression can yield nonunit RootQ scalar vectors. Normalizing RootQ reproduces the original serialized `m_StartX` / `m_StopX` orientations within **5.97e-8**; this evidence is recorded separately. No positional/root/floor offset is fitted. The resulting first B7N5 skin matches the original authored scene skin within **3.72e-7 source units**; Gonk's first skin agrees within **9.22e-8**. This also checks the own unit basis/rest placement rather than assuming another character's scale.

`source-curves.json` retains the original streamed cubic coefficients, dense samples, constants and binding layout for both clips. Streamed polynomials are evaluated directly; dense interpolation uses float32 source arithmetic. B7N5 emits **361** original-CPU evaluated frames, 25 bones × 10 float32 values per frame (**361,000 bytes**). Layout is frame-major, then manifest bone order: position xyz, quaternion xyzw, scale xyz. Exact frame times span the source duration. Browser positions/scales interpolate linearly and quaternions slerp; no fabricated gestures or fitted motion are added. Gonk executes the original sparse/dense/constant direct channels through the unchanged b904 sampler.

The original Human preparation/remap and exact source endpoints are verified. A full arbitrary-time original clip-sampler/loop-blend engine was **not** executed; streamed-bank semantics are format-derived. The measured interpolation comparisons are six representative off-grid checks, not a universal mathematical error bound.

## Measured motion, contact and explicit loop gap

The independent numerical reference uses original vertices, weights, inverse binds and source hierarchy, replacing only the admitted native output locals. Browser skin positions then compare against that calculation, including the single reflection. Matching finite matrices alone is not the validation.

| Observed check | B7N5 | Gonk |
|---|---:|---:|
| Visible skin vertices | 5,420 | 3,612 |
| Fixed-camera 0 → quarter-cycle vertex movement | 0.01856124 units | 0.21304855 units |
| Changed pixels above RGB threshold 3 | 23,874 | 72,435 |
| Maximum sampled quarter-cycle movement | 0.03122773 units | 0.22506512 units |
| Raw final/first skin endpoint difference | **0.00150891 units** | **0.05285908 units** |
| Sampled lowest body Y | −0.013951 to −0.012625 | −0.022040 to −0.016544 |

The maximum browser/native-source skin discrepancy across the tested frames is **4.470786406632058e-7 units**. Maximum observed B7N5 off-grid interpolation skin error is **1.777578110669583e-6 units**. No non-target local TRS changed. Original lower-body/floor overlap is measured and retained, with no sole planting, grounding correction, root translation or invented locomotion.

**Both source clips declare `m_LoopBlend=true` and related root blend flags. That separate original correction stage is not replayed.** Current supported playback wraps unmodified source phase; the table retains the raw endpoint for inspection. The Gonk seam is material enough that this package must not be advertised as seamless/full native loop parity. Needed next boundary: the original selected-clip loop/root/pose correction before direct/Human output, with its original state/context inputs. Do not conceal the seam with a local crossfade or fabricated root compensation. Original wrap durations and deterministic phase wrapping are tested; the missing correction is distinct.

Other disabled/unproved behavior: script scheduling, offscreen Animator culling/history, audio events, unbound-target dispatch internals and broader graph/state interactions. No current account state is needed by the supported fixed single-state subset. If a parent changes the selected native controller/state, an exact new source policy is required rather than an inferred update input. Existing f712 active-fog/final-HDR and b904 unsupported materials/particles/dynamic-content gaps remain unchanged.

## Validation / review artifacts

```powershell
uv run --with pefile --with unicorn --with capstone python -B tools/cantina_modern_npc_playback_export.py
uv run --with numpy==2.4.2 python -B tools/cantina_modern_npc_playback_measure.py
uv run --with pefile --with unicorn --with capstone python -B -m unittest discover -s tests -p test_cantina_modern_npc_playback.py
node --test tests/cantina-modern-npc-playback.test.js
node --test tests/cantina-modern-npc-playback-browser.test.js
git diff --check
```

Four Python checks cover exact originals/helper hashes, own controller/default/IK identity, original native CPU replay/history independence, Gonk source-channel/skin coverage, interpolation and contact/seam evidence. Three JS checks cover table/native numerics, phase wrapping, private-path loading, single ownership, validation, pre/late abort, corruption, restoration, reentry and parent teardown. One isolated browser checks each actual skin's pixel/vertex motion, source skin numerics, no non-target writes, unchanged renderer/context and caller resource survival.

`preview.html` is an isolated review fixture, not app integration. Full-room captures use the original authored embedded camera and existing review output pipeline, f712 multiplier 5 and explicitly unselected/disabled fog. Per-NPC diagnostic images use a stationary local close camera and layer-mask other draws solely to attribute the pixels; the source skins, materials, coordinates and room objects are unchanged. These cameras are labelled local review choices, not source active-camera evidence. No screenshot plane, replacement model or procedural art is used.

Exact requests, numerical cases, draw/resource counts, diagnostics and lifecycle results are in `work/cantina-modern-npc-playback/browser-check.json`. It records zero page errors, zero external/helper/API traffic, zero parent-resource disposals before room disposal and all parent resource categories returning to zero afterward. The single browser/server/profile are stopped/removed in `finally`. Exact file inventory and final test/base-preservation results accompany this report.
