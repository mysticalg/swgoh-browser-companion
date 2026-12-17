# Exact Han native home/fidget player

This implementation supports **`HANSOLO -> han`, `hmn_pst_hansolo_fidget`**, the original complete 6.200000762939453-second homescreen fidget, returning to `hmn_pst_hansolo_homescreen_idle`. The native arms-up/spread motion, internal steps/pivots, pistol and holster are preserved. Ownership is supplied exclusively by the caller. `STORMTROOPERHAN` and other Han variants are rejected.

Work began at `f686cf9fee2823be12a6f13c66c623cc5b4187b9` on `codex/cantina-han-fidget-playback`. All changes are in the newly owned paths. No production scene, navigation, helper, account, UI, animation runtime, existing catalogue or other checkout was changed. The pre-existing untracked `output/owned-poses-v2/` evidence remains untouched. No live account data, game/helper RPC, refresh, spending, publication or deployment was used.

## Source binding and original motion

- Exact existing model: `assets/cantina/owned-poses-v2/han.glb`, SHA-256 `85015e46c94054ff689a1e8a1853c08a5a6ace0af3ad2d00dc7cdbfab259345e`.
- Native prefab: `unit.char_han_pre`, bundle `char_han_pre`, SHA-256 `a993b7d40864b8bb4ffeaea2bbe7b1678717527b41ae162df27a489e9b8099cc`.
- Exact Avatar ID: `3543163799147845521`; original Avatar tree SHA-256 `48a5373c2d67890bb7961bacde2a362bb0849574c75cd35a472186c2977a6bbd`.
- Controller ID: `4848380802294699615`; the full original controller tree is retained in `source/han-controller.json`.
- Home idle: native path ID `-2905476492041364722`, 69 decoded tracks, duration 2.9666669368743896 s, native loop true.
- Fidget: native path ID `-6579382171948798436`, 48 decoded tracks, duration 6.200000762939453 s, native loop false.

`assets/cantina/gesture-playback/source/` preserves the original clip and Avatar trees, including original compressed data. The two playback sidecars contain the exact unrounded decoded key times/values recovered from those original objects against this Avatar/model. Their byte hashes match the prior source audit. Original position, quaternion and scale channels are retained; source quaternion compression error is preserved. Three.js stores its track arrays as Float32 and interpolates those native decoded samples. There is no source-Avatar retarget, cropped gesture, manufactured palm pose, frozen foot, pelvis correction, hidden weapon or joint editing. Special Ability 2, attack and death clips are not bound by this player.

This is caller-driven local scene scheduling of a recovered character homescreen fidget. It makes no claim that native game AI schedules Han this way in the Cantina. Room congregation and occasional timing remain with the primary owner's scene scheduler.

## Native transition subset

The player follows the recovered 1x homescreen-state transition data:

| Transition fact | Original value | Implemented behavior |
| --- | ---: | --- |
| Idle → Fidget blend | fixed 0.25 s; source offset 0; no exit-time wait | Start at original fidget time zero, blending from the exact native home idle. |
| Fidget exit time | normalized 0.9145165085792542 | Begin the native return at 5.670003050912101 s. |
| Fidget → Home blend | fixed 0.7042446136474609 s | Keep the reservation until 6.374247664559562 s. |
| Destination idle offset | normalized 0.22653354704380035 | Begin home idle at 0.6720495841077216 s of its original loop. |

Every original fidget time through 6.200000762939453 s is evaluated. During its final portion the native return blend is already active. The non-looping fidget holds its original final sample for approximately 0.174247 s while that blend completes. No tail motion is invented. Native home idle then continues looping.

Cancellation for walking, account/generation changes, lost clearance, changed placement or caller stop is an immediate local handoff, with the fidget removed from the mixer. It is not presented as another recovered native controller transition. The module evaluates the handoff at zero elapsed time and refreshes world matrices, avoiding a stale previous-frame pose after the reservation is released. Walking/competing actions retain control rather than receiving an extra idle action with nonzero weight.

## Placement, contact and full swept footprint

The exact exported rig's rest height is 1.7500000537528965 units. The adapter uses nominal **1.75 m**, uniform external scale `0.99999996928406`, and one constant rest-floor offset `0.000000009593688207102482` m. Apply that placement before starting animation. Its parent anchor belongs on the actual level floor. An inherited arbitrary lift, tilted/scaled placement or a legacy 2.35 m normalization is rejected. No animated joint is changed to correct the floor.

Independent deterministic sampling covers the original idle, entry, full native fidget, exit and a further complete home-idle loop, at **120 Hz across 16 initial idle phases**. The fixture also measures actual GLTFLoader skinned geometry, static weapon geometry and real adapter playback at 120 Hz.

At nominal 1.75 m, the measured full-motion bounds, before the extra reservation padding, are approximately:

```text
X: -0.680069 to +0.821218 m
Y: -0.008868 to +1.737198 m
Z: -1.031887 to +0.576950 m
```

The required conservative horizontal reservation radius is **1.4387831540525378 m**, including **0.12 m margin**. The descriptor also exposes padded, yaw/translation-correct world AABB bounds. The body, complete pistol/holster geometry, entry and return blends are included. The margin covers the dense sampling/interpolation and initial-idle phase sampling; this is a conservative scene reservation, not continuous collision IK. The reservation must remain exclusive throughout entry, motion, exit and any pause.

Original skeletal movement stays inside that reservation. Measured internal pelvis X/Z displacement reaches about 0.1712 m, right-ankle displacement 0.1833 m and right-ankle rise 0.0281 m. These source motions coexist with **zero external actor-root matrix movement**. The adapter preserves them rather than treating every changing foot position as global sliding.

The independent lowest-sole range is approximately **−8.87 mm to +1.25 mm**. Each foot's original deformation/lift is also recorded separately in the manifest. No sample crosses the declared **−12 mm penetration tolerance**, and the settled home pose returns to its original floor band. The browser result is approximately −8.85 mm to +1.13 mm, with zero vertices outside the reservation and a fixed actor root. These are transparent sub-centimetre original mesh/contact deviations, not a claim of mathematically perfect planted feet or physics contact. No unavoidable decoded defect blocks playback at this declared scale and tolerance, and no source curve was modified to make it pass.

`manifest.json` contains the exact body/weapon envelopes, per-foot metrics, internal joint trajectories, timing and sample evidence. The read-only source test verifies the installed native objects; an independent re-decode requires equality of every exported curve.

## Small integration contract

Import only the new adapter. The caller supplies the already parsed exact GLB bytes/root, one `THREE.AnimationMixer(root)`, cached ownership/generation state and the room reservation service. No account lookup occurs inside the adapter.

```js
import {
  loadHanNativeGestureAssets, verifyHanNativeGestureRig,
  placeHanNativeGestureRig, createHanNativeGesturePlayer,
} from './cantina-native-gesture-player.js';

// root is the skeleton-aware GLTF scene wrapper parsed from modelBytes.
// Its parent anchor is on floorY. Retain the original native child hierarchy.
await verifyHanNativeGestureRig(root, modelBytes);
placeHanNativeGestureRig(root);
const assets = await loadHanNativeGestureAssets();
const player = createHanNativeGesturePlayer(root, {
  mixer, assets, floorY,
  eligibility: getCachedHanEligibility,
  reserve: reserveWholeHanSweep,
  // Optional: idleAction, when the existing mixer already owns the exact home.
});

const attempt = player.start(); // false leaves the actor in its native idle
player.update(deltaSeconds);    // the sole mixer driver while using this adapter
```

`getCachedHanEligibility()` returns the following synchronous caller assertion, taken from existing confirmed ownership and scene state. The account key can include an actor/account generation; the module does not parse it as account data.

```js
{
  definition: 'HANSOLO', modelKey: 'han', owned: true,
  accountKey: actorGenerationKey,
  walking: false, modal: false, hidden: false,
}
```

`reserveWholeHanSweep(required, {accountKey, root})` must synchronously verify and reserve the **whole** `required.radius` at `required.center`, the world bounds and level floor support, against tables, props and other actors. It returns `{granted:false}` when the full sweep cannot be reserved. A successful lease has this shape:

```js
{
  granted: true,
  reservedRadius: required.radius, center: [...required.center],
  isValid: () => roomStillHoldsThisLease,
  release: releaseThisLease,
}
```

The lease callbacks are the caller's scene service, not a new room implementation in this module. The player rejects an undersized, shifted, malformed or immediately invalid lease, and rechecks eligibility/placement after reserving. The caller must keep other moving actors outside it; `isValid()` must turn false when that guarantee is lost. `player.footprint()` exposes the current required footprint for planning. Failed attempts do not launch the animation, reserve a point in place of the sweep, fetch data, or retry on a timer.

Without `idleAction`, an otherwise unused supplied mixer gets the adapter's exact native idle. With `idleAction`, `buildHanNativeGestureClips(root, assets).idle` can initialize that original home action, or an equivalent exact action can be reused. The supplied action's UUID bindings, Float32 curves, duration, name, mixer and root are checked. A different combat idle, another rig or an actively shared mixer without an explicit home action is rejected. One gesture player per rig is allowed. The implementation is tested with the repository's Three.js 0.187.0; its competing-action guard inspects that mixer's active action cache.

`player.update(dt)` advances that same mixer, caps elapsed input at 0.1 s, and splits only at native transition boundaries. Do not also call `mixer.update()` for that actor in the same frame. Source playback requires mixer time scale 1. Disable/dispose the walking pose session/contact-correction hook while gesture ownership is active; it must not apply another pelvis correction over these original channels. Active competing mixer actions prevent a start and cancel a running gesture. Navigation must stop root motion before starting. Any external root movement during playback cancels it without teleporting the actor back.

`pause()`/`resume()` and caller `modal`/`hidden` state freeze the mixer clock, curve time, blends and phase; no catch-up timer runs. The full reservation stays held during a pause. `stop({restoreIdle:false, reason:'walking'})` relinquishes native animation before the caller's walk action takes over. A live `walking:true`, generation change or lost ownership also cancels. `stop()` releases a reservation immediately; normal completion releases only after the native return blend. The caller can explicitly stop rather than hold a long modal reservation.

On actor removal or rebinding, call `player.dispose()` first. Disposal is idempotent, releases the lease and removes only the player-owned action/clip (and its idle if it created one). A supplied idle remains caller-owned. The player never disposes geometry, material, texture, skeleton, shared template or mixer. It creates no animation loop, event listener, poll, game request or refresh job. The caller retains overall resource and lifecycle ownership.

## Isolated evidence and tests

Only new owned paths were added:

- `cantina-native-gesture-player.js` — importable verified exact-Han player and placement/asset helpers.
- `assets/cantina/gesture-playback/manifest.json`, `han-idle.json`, `han-fidget.json`, `.gitattributes` — exact source-derived sidecars and stable LF hashes.
- `assets/cantina/gesture-playback/source/han-avatar.json`, `han-controller.json`, `han-idle-clip.json`, `han-fidget-clip.json` — original native source trees.
- `assets/cantina/gesture-playback/fixture.html` and `fixture.js` — tiny standalone playback scene.
- `assets/cantina/gesture-playback/evidence/` — twelve timeline frames, clearance rejection and machine-readable browser proof.
- `tests/cantina-native-gesture.test.js`, `tests/cantina-native-gesture-browser.test.js`, `tests/test_cantina_native_gesture_source.py` — deterministic source, geometry, lifecycle and browser checks.
- This report, `docs/cantina-native-gesture-playback.md`; generated decoder/build work stays under `work/cantina-native-gesture/`.

The isolated browser fixture uses one exact Han, a table, prop and actor clearance proxies. Its ownership flag/generation string is synthetic fixture input, with no account record. It demonstrates idle → full fidget → idle, actual obstacles rejecting starts, pause/resume, modal freeze, walking handoff, ten repeated cancellations, replacement/teardown and shared clone/resource survival. All scene geometry is sampled through the real player and GLTFLoader skinning. The fixture builds only itself, using installed Chrome/SwiftShader and one renderer process; no production game build or dashboard entrypoint is imported.

Seven deterministic JavaScript tests, one browser test and two Python source tests pass. The browser proof records 1,580 geometry checks, thirteen granted/released leases, zero player-caused geometry/material/texture/skeleton disposals, zero vertices outside the footprint, zero page errors, and five local static GETs. No API/non-GET/external request was attempted. Final fixture-owner cleanup leaves zero mixer actions/bindings and zero GPU geometries/textures. This is software-rendered functional evidence, not a hardware performance benchmark.

Reproduce serially from this checkout with the existing installed native decoder/Python dependencies:

```powershell
$env:PYTHONPATH='work/python'
$env:UV_THREADPOOL_SIZE='1'
$env:RAYON_NUM_THREADS='1'
$env:GOMAXPROCS='1'
python tests/test_cantina_native_gesture_source.py --export
node --test --test-concurrency=1 tests/cantina-native-gesture.test.js tests/cantina-native-gesture-browser.test.js
python -m unittest discover -s tests -p test_cantina_native_gesture_source.py
```

The exporter/source test is intentionally in the new owned test path. Export preserves original source data, uses a scoped decoder adapter under new work, then measures the sweep. It never regenerates the existing GLB or generic locomotion. OpenMP/OpenBLAS/MKL and build thread limits are one. No subagents or unrelated work were used.

Useful frames:

- [Native home/entry](../assets/cantina/gesture-playback/evidence/han-0.png)
- [Authored turn and pistol motion, 1.24 s](../assets/cantina/gesture-playback/evidence/han-1_24.png)
- [Authored arms-up/spread gesture, 3.10 s](../assets/cantina/gesture-playback/evidence/han-3_1.png)
- [Original gesture return, 4.96 s](../assets/cantina/gesture-playback/evidence/han-4_96.png)
- [Complete clip tail during native return, 6.20 s](../assets/cantina/gesture-playback/evidence/han-6_2.png)
- [Native home restored and lease released](../assets/cantina/gesture-playback/evidence/han-6_9.png)
- [Reserved-space rejection](../assets/cantina/gesture-playback/evidence/clearance-rejected.png)
- [Full browser/geometry/lifecycle report](../assets/cantina/gesture-playback/evidence/browser-report.json)

The primary owner still controls account character selection, wandering, actor counts, grouping, cooldowns, visibility policy and integration. This milestone supplies one usable native Han gesture with a verified placement/sweep contract. It adds no seating, drinking, paired interaction, alternate Han identity or native Cantina AI claim.
