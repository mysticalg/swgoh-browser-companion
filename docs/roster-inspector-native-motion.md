# Verified native motion for the individual inspector

`roster-inspector-native-motion.js` is an optional dynamic lease factory for the
already-admitted individual character inspector. It currently supports **only
exact THEMANDALORIAN**, with the corrected original-skin model SHA256
`9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20`.
It never animates the old rebaked 53912 model, Beskar, portrait proxies, an
arbitrary supported biped or a static baked source-pose mesh.

The existing inspector/static source-provider/main files are unchanged. Other
characters retain their honest static source poses. This module does not claim
all 214 characters animated, native battle-pose parity or full Animator graphs.

## Factory and exact selection admission

```js
import {
  createRosterInspectorNativeMotionFactory,
  mountRosterInspectorNativeMotion,
} from './roster-inspector-native-motion.js';

const motionFactory = createRosterInspectorNativeMotionFactory({
  resolveAsset: existingProtectedStaticAssetResolver,
  loader: existingGLTFLoader,       // Optional; original bytes checked first.
  fetcher: existingStaticFetcher,   // Optional same-origin fetch, never game RPC.
  prepareAvatarRender,             // Optional renderer preparation, no resizing.
  sourceCatalogueBytes,            // Optional already-held exact source bytes.
  maxInstances: 1,                 // Default 1, explicit maximum 2.
});

// selection MUST come from the inspector owner's existing confirmed scope
// projection, including the exact owned native instance. Capability is not
// ownership and a portrait/model lookup cannot create this admission.
const lease = await motionFactory.acquire(selection, {
  confirmedOwned: true,
  generation,
  signal: currentSelectionController.signal,
  isCurrent: ({selection, generation}) => ownerStillAdmitsExactSelection(selection, generation),
});
const mounted = mountRosterInspectorNativeMotion(lease, selection);
scene.add(mounted.wrapper);
```

The selection contains exact `definition`, nine-digit `accountKey`, nonzero
`instanceId` and source `revision`. The owner retains `nativeInspectorSelection`
and its existing complete account/base/instance checks. The motion factory adds
strict shape/current-selection checks; it cannot infer ownership from assets.
`supports(definition)` reports capability only. A changed wallet revision need
not restart a character when the owner still confirms the same exact instance;
account/base/instance and selection generation remain the decisive identity.
The factory stores no preferences/account envelope, issues no status read or
refresh, and creates no timer, DOM, polling loop or animation-frame loop.

## Minimal later owner hook

The owner's static-source milestone can remain independently complete. A later
integration needs only these boundaries:

1. After the existing inspector session has admitted its exact selection, use
   `motionFactory.acquire(selection, context)` for a supported character. Keep
   latest-selection serialization, generation/abort guards and static fallback
   on unsupported/missing motion. Do not pass only `{definition}` to this path.
2. On ready, branch explicitly on `lease.inspectorMotionVerified`. Mount it with
   `mountRosterInspectorNativeMotion`; otherwise keep `mountNativeInspectorLease`.
   The dynamic helper brands/verifies the lease and exact selection. Never relax
   the static mount's `baked:true` guard to accept arbitrary legacy clips.
3. Give the existing visible inspector renderer exactly one motion updater:
   `mounted.motion.update(dt)`. Do not separately update a mixer; none is exposed.
   Render/RAF scheduling remains with the owner, and should stop when hidden,
   paused or reduced motion. Camera controls continue to operate independently.
4. Pass `setState({visible,paused,reducedMotion})` on visibility/user/preference
   changes. Release the lease on close, rapid selection or scope revocation.
   Dispose the factory only when its owning inspector is destroyed.

`mountRosterInspectorNativeMotion` returns the familiar presentation fields:
`wrapper`, full-cycle `bounds`, `height`, `outerScale`, `soleOffset:0`, exact model
hash/key, pose and `motion`. Its wrapper is already at the declared native-unit
scale/facing and must not receive a second scale or floor lift. Camera fitting
uses the full source idle/body/weapon envelope. Existing orbit/zoom/pan/reset
behavior can call the owner's current camera helper with those bounds.

The lease's `pose.baked` is deliberately false and its binding is
`corrected-original-native-home-idle`. Unsupported motion leaves a static source
pose; it is not labelled animated. The module renders no account labels, so the
owner's existing privacy event/text filtering remains authoritative.

## Verified original source and size

The runtime pins the immutable locomotion manifest bytes at SHA256
`deaee3d2aff4a6cb2f991c16d5dae49d29bdb94b3bdd70c03b362833f7433a51`.
It verifies model bytes, own Avatar/rig/embedded-image structure, actual loaded
original positions/normals, original skin bind matrices and reference bindings
through the existing immutable `verifyMandalorian` and
`createMandalorianLocomotion` player. The original bundle/Avatar/controller
relationships are also checked against the pinned native unit-basis catalogue.
Same-origin original static paths are required; API, cross-origin, query,
credential and redirect paths are refused. No native assets are regenerated.

The corrected model preserves the original signed inner normalization
`[-0.9583063303619814,+0.9583063303619814,+0.9583063303619814]`.
The separate native-unit outer scale is **1.0435076637991838**, reversing only
that export normalization against the verified native actor scale 1 and an
explicit authored identity inspector stage. It does not apply Classic's room
factor or normalize every character to 1.75. Reference anatomical height is
**1.7829268323257565 original prefab units**, excluding separate held props;
source idle stance/envelope measurements remain separate. Both original pistol
and rifle remain in the actual six-part dynamic rig.

Renderer preparation cannot alter native transforms, normalization, geometry
identity or original skins/normals. The immutable player checks the loaded
skin, not merely a receipt for different bytes. The wrapper keeps zero Y offset.
The native idle's original positive sole band is preserved without foot locking,
floor fitting, arm correction or a generic retarget. Full-cycle bounds include
all body, cape and held objects; camera fitting alone changes display size.

Only the verified native home idle is exposed. The immutable player requires
its seven enabled idle/run/bridge source byte records to construct and validate
the original player. They are loaded lazily, with at most two static fetches;
the inspector never selects run/bridges. Disabled `walk.json` is never fetched.
Unused actions retain zero weight. No combat state or native transition is
invented. The original source's isolated default feet preparation and explicit
Animator/finger/loop-root limits remain those of the source package.

## One updater and lifecycle

```js
mounted.motion.setState({visible: true, paused: false, reducedMotion});
mounted.motion.update(dt);          // Only owner tick, dt capped at 0.1 s.
mounted.motion.setState({paused: true});
mounted.motion.setState({visible: false});
mounted.motion.setState({reducedMotion: true}); // Actual source idle time 0.
mounted.motion.reset();             // Restart only this original home idle.
const state = mounted.motion.getState();
lease.release();                    // Idempotent; actions/bindings/own skeleton zero.
await motionFactory.dispose();     // Drains pending/binding work and own cache.
```

Pause/hidden retains the current source phase, with zero mixer updates and no
catch-up jump. Reduced motion resets to and holds the actual source idle at 0;
disabling it resumes from that source pose. The caller controls when to draw.
The factory owns one lazy template and serializes model/player construction;
at most one default live instance owns a mixer. Its exact physical rig cannot
be bound twice by the native player. Latest selection aborts stale consumers,
drains the abandoned build and never publishes a stale account model. Cached
rapid selection also serializes in-progress mixer binding before another clone
can become active. Source/model readiness and CPU parsing remain bounded.

Per-instance release stops and uncaches its own actions/bindings/root, releases
the inspector-only view envelope and disposes only the cloned skeleton/bone
texture. Shared geometry/materials/images are retained for bounded reentry;
they are disposed once by factory destruction after all binding work drains.
No shared static source-provider resources are ever disposed. The immutable
native player's fixed seven-clip parsed-source cache remains its own read-only
bounded cache. Scene navigation/contact reservation is not implied by the
inspector's empty standalone view envelope.

## Validation and gaps

```text
node --test --test-concurrency=1 tests/roster-inspector-native-motion*.test.js
```

Node tests use the actual byte-verified corrected GLB, omitting image decoding
only after source identity checks. All 1,426 native home-idle foot references are
checked: maximum measured difference 1.4534426002088714e-7 nominal model units;
lowest retained source skin Y 0.0015631958462164403. Actual native idle deformation
reaches 0.043483047724175564 native display-world units in sampled vertices at 1.5 s.
The exact root, original props, native size, pause/hidden/reduced motion,
ownership isolation, one-owner/budget, stale parse, cached rapid bind, byte drift,
old rebaked model rejection and own/shared cleanup are exercised.

The separate actual Edge fixture loads all original embedded textures and uses
orbit/zoom/reset/pause/close/reopen and narrow 390 px controls. It has no game/helper
route and blocks external/non-GET requests. Evidence is under ignored
`work/roster-inspector-native-motion/`: node-report.json, browser-report.json,
native-idle-t0.png, native-idle-t15.png and native-idle-mobile.png. Fixture
selection is synthetic and explicitly does not certify current account ownership.

Remaining integration is the owner hook above, after its static milestone.
Additional characters require their own exact corrected skin/Avatar/clip and
unit evidence. All 214 animated, battle poses, shared slow walking, facial/finger
parity and complete native Animator behavior remain unclaimed. No helper/game
calls, account jobs, deployment or publication are part of this milestone.
