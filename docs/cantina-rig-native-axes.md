# Exact-rig native axes package

Local implementation, 2026-12-13. The running Cantina, its models, navigation, account selection, helper and jobs are unchanged. This package is ready for the primary owner's integration review; it is not a claim that the served scene has already been fixed.

## Result and admission

The old common-pose exporter sampled muscles with the source bar-patron Avatar and transferred the resulting rotations using source/target rest quaternions. That produces the observed folded/twisted arms. The new exporter uses each exact **target** Avatar's original native Human description, pre/post axes, body scale, reference basis and twist parameters. Fingerprinted installed Unity Human arithmetic is replayed offline on serialized inputs. No arm rotations, floor offsets, replacement rigs or invented animations are authored.

Four candidates are admitted:

| Exact target | Candidate | Lowest anatomical sole range, ×10⁻³ normalized GLB units | Full sampled XZ clearance radius |
| --- | --- | ---: | ---: |
| `VADER` / `vader` | `hmn_homescrn_any01` home idle | +4.494 to +4.517 | 0.985666 |
| `VADER` / `vader` | `hmn_cantina_standingfidget_lookleft` | -0.940 to -0.458 | 0.940411 |
| `VADER` / `vader` | `hmn_cantina_standingfidget_shoulder` | -0.570 to +0.123 | 0.942559 |
| `HANSOLO` / `han` | `hmn_pst_hansolo_homescreen_idle`, original direct-bone clip | -0.080 to 0.000 | 0.615468 |

These measurements use the existing normalized GLB units, not an asserted real-world height. The package records the per-model source normalization factor and accepts a declared positive uniform presentation scale. It scales the full swept bounds, radius and contact measurements by that factor. It does not change the primary owner's world-scale policy.

The contact gate is -0.008 to +0.012 normalized units for the lowest anatomical sole band. Measurements cover every emitted time and intervening midpoint, all original key times, and five explicit arm/head/foot landmark frames. The full renderer envelope includes original weapons/cape, with a 0.12-unit clearance margin. These are sampled playback bounds; final room placements, actor reservations, transitions and path validity still require the primary scene checks.

Unsupported cases remain disabled:

- Vader's corrected walk has relaxed arms but reaches **-0.045465** at the sole. Native Animator feet-IK/contact preparation is not recovered by this task. No offset is added to disguise it.
- The installed `han_meshAvatar` and `jediconsular_meshAvatar` are genuinely **Generic**: no Human nodes/axes and all 25 Human bone indices equal -1. Common Human muscle walks/fidgets have no valid target mapping. The loader supplies no such clips for them. Han retains its actual native direct-bone home idle.
- Consular's direct idle additionally has unresolved original path hashes and a +0.020151 sole maximum; its new diagnostic candidate is disabled. Preserve the existing verified fallback until its own binding evidence is resolved.
- Luke has a real 22-node/21-axis target Human Avatar and corrected native-axis diagnostic clips. Its walk penetrates by -0.045986; relaxed fidgets reach approximately -0.009752/-0.009593 and fail this gate. The original idle/walk also contain unresolved non-human source path hashes. All new Luke candidates remain disabled. Tolerances were not widened to admit them.

The disabled sidecars are available only through explicit `inspection:true` for isolated QA, after the same exact-identity, reference-rig and ownership checks. Never use that flag in production selection.

An admission rejection must select the verified standing fallback, **not retry the older borrowed-axis catalogue** for the same target. Otherwise the visibly incorrect arms return through the old provider. This package does not certify any walking candidate.

## Source and arithmetic provenance

The exporter reads installed Unity cache bundles without modifying them. Original target Avatar trees, original clip trees, decoded original curves and compact native-arithmetic references are retained under `assets/cantina/rig-native-axes/source/<model>/`. `manifest.json` records bundle, Avatar, original clip and emitted sidecar fingerprints, target reference bindings, contact measurements, arm landmarks and the exact blocker for every disabled candidate.

The exact existing model SHA-256 values are mandatory:

| Target | Existing served GLB SHA-256 |
| --- | --- |
| Han, owned poses v2 | `85015e46c94054ff689a1e8a1853c08a5a6ace0af3ad2d00dc7cdbfab259345e` |
| Vader, avatars | `8a75cc76d67cd88d39c41977eb62ca976f58c4542740493e6acb643117f8ae8b` |
| Consular, avatars | `cc847ab1f861a8313f3525dd08d97e2e90ee5a6bf0029bd4c154688f0540d2f6` |
| Luke, owned poses v2 | `933caef9d5674a698ed29003d049de78ab90283c2fa17f144ee6b9f6c80c1d59` |

The supplied grounded-package arithmetic adapter is reused only for the source-equivalent no-finger native Human layout. It is incorporated into the new exporter so reproduction does not depend on a temporary reference checkout. It verifies installed `UnityPlayer.dll` SHA-256 `3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324`, serializes the exact target Human, and emulates whitelisted animation/math instructions in Unicorn memory. The DLL is read as data, never loaded or executed as a Windows module. No OS, game callback, thread or request is available to the arithmetic oracle.

The actual operations include Human-pose-to-local-skeleton RVA `0xBD6450`, native twist `0xBD8790`, and original pose/world composition. Body position comes from original `RootT/RootQ`, target Human scale, native mass/reference calculations. Original direct non-human channels are preserved when they map exactly. Human body-root motion is composed into internal hips; the scene/nav anchor is never animated. No source-rest rotation transfer is used.

This package **does not call native Human IK, assign guessed foot weights, or implement the remote Mandalorian Animator/contact prepass**. The manifest's engine-method metadata includes inspected native method provenance; `admission.nativeFeetIKScheduling` is explicitly false. The independent grounded Mandalorian assets, clips and loader are untouched.

The exact Han GLB has no left-weapon branch, skin influences or attachment; the six direct channels for `Left_wpn_offsetJNT`/`Left_wpnJNT` are explicitly recorded as unrepresented. Its original right-hand pistol and all rendered geometry remain unchanged. Unresolved source path hashes for other candidates are separately marked `unresolved:true` and prevent admission.

Original native spans, rather than decoder padding, are used: Han home 2.966666937 s, Vader home 2.166666746 s, walk 1.333333492 s, look-left 4.583335876 s, shoulder 3.083335876 s. Muscle/body curves retain native Hermite evaluation at 60 Hz plus original key times and endpoints; Three plays the derived quaternion/vector tracks. Full native Animator/controller transition parity is not established.

## Inert loader integration

`assets/cantina/rig-native-axes/loader.js` exports:

- `RIG_NATIVE_AXES`: deeply frozen source catalogue data; store actor state separately.
- `verifyNativeAxesRig(modelBytes, {definition, modelKey, avatarSha256})`: verifies the exact existing model bytes and returns an opaque receipt.
- `nativeAxesDecision({receipt, definition, owned, kind, presentationScale})`: reports admission, exact blocker, entry family and scaled clearance.
- `nativeAxesClipURL(modelKey, kind)`: URL for an available sidecar or null for unsupported Generic retargets. Static URL expressions allow Vite to emit sidecars without eagerly fetching/decoding them.
- `bindNativeAxesClip(root, clipBytes, options)`: returns an inert `THREE.AnimationClip` for the owner's existing mixer. No mixer, playback, clock, polling, model request or account inference is created.

```js
import {RIG_NATIVE_AXES, verifyNativeAxesRig, nativeAxesDecision,
  nativeAxesClipURL, bindNativeAxesClip}
  from './assets/cantina/rig-native-axes/loader.js';

const row = RIG_NATIVE_AXES.rigs[modelKey];
const receipt = await verifyNativeAxesRig(existingModelBytes, {
  definition, modelKey, avatarSha256: row.avatarSha256,
});
const options = {
  receipt, definition, owned: confirmedOwned, kind: 'lookleft',
  presentationScale, eligible: compatibleEntryAndAccountState,
  reserveClearance: scaledSweep => reserveActorSweep(scaledSweep),
};
const decision = nativeAxesDecision(options);
if (decision.enabled) {
  // Use the owner's existing cache/fetch path, not another poll loop.
  const clipBytes = await existingAssetCache(nativeAxesClipURL(modelKey, 'lookleft'));
  const clip = await bindNativeAxesClip(exactReferenceRoot, clipBytes, options);
  existingMixer.clipAction(clip); // Owner schedules playback/transition/lifecycle.
}
```

Before binding, stop conflicting actions and restore the exact reference rig, preserving the external actor position/yaw. The loader checks the complete native-bone set, parent relationships and local reference position/quaternion/scale. Placement must have the declared positive uniform world scale and level yaw; there is no obsolete unit-world-scale restriction. Ownership/definition are caller-confirmed per account; a portrait/species lookalike cannot select another rig. The source model and emitted clip hashes are rechecked before admission.

The owner must reserve the scaled full sweep, approve compatible entry/exit, avoid competing actions on the same actor, stop/release on account changes, freeze its existing mixer when hidden/modal, and dispose actions through the same existing mixer. Home and room-standing `entryFamily` values are distinct. No automatic cross-family transition is certified; any local blend requires its own sweep check. No synthetic arms, props, floor-plane correction or native social scheduler is supplied.

## Tests, visual proof and reproduction

```powershell
node --test tests/cantina-rig-native-axes.test.js
python -m unittest discover -s tests -p test_cantina_rig_native_axes.py
node tests/cantina-rig-native-axes-browser.test.js --capture
```

Seven JS tests and six Python tests cover exact identity/fingerprints, Generic rejection, target axes, source spans, original native arithmetic references, scaled reservations, reference-pose rejection, caller ownership/eligibility, no unsafe inspection bypass and disabled contact/binding gaps. The isolated browser test loads original GLBs through the real loader and caller-owned mixer. It fulfills all requests from local bytes at an intercepted localhost origin; no helper, account, game or external request occurs.

An additional isolated production build under `work/cantina-rig-native-axes/bundle-verification/` verifies that all ten emitted sidecar URLs resolve to their exact original SHA-256 bytes. It does not build or overwrite the application's `dist/`.

Private visual evidence under `work/cantina-rig-native-axes/`:

- `before-after-start/quarter/half/threequarter.png`: previous Vader/Han borrowed-axis walk beside corrected Vader walk (still contact-disabled) and Han's honest native home fallback.
- `relaxed-start/one-second/two-seconds.png`: corrected Vader home/look-left/shoulder poses, with diagnostic disabled walk clearly labelled.
- `browser-report.json`: exact local reads, no page errors/mutation/external attempts, per-frame shoulder/elbow/wrist/head points.
- `inputs.json`, `decoded.json`, `native-poses.json`: private full offline source/curve/arithmetic trace.

For full regeneration, use the existing UnityPy/numpy/Pillow/pefile environment and install Unicorn only in the isolated ignored tool directory if absent:

```powershell
python -m pip install --target work/cantina-rig-native-axes/python unicorn==2.1.4
python tools/export_cantina_rig_native_axes.py
```

`--reuse-inputs` avoids rereading cache bundles but still validates fixed target model/Avatar fingerprints and original clip-tree digests before arithmetic. Only the new package and ignored work directory are written. No installed asset, original exporter, scene/runtime, navigation, helper, account job, server, deployment or publication is changed. No game-dev adapter was installed; these are reproducible local source/geometry/browser checks, not a full native Animator parity certificate.
