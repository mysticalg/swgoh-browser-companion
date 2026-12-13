# Individual native roster inspector

The collection detail viewer now uses the same hash-bound original weighted-skin/source-pose provider as Roster Room. `main.js` retains the existing `window.__swgohRenderRosterUnitModel(host, unit)` entry and its cleanup callback. Existing collection filters, account selection, gear, mods and stats are unchanged.

## Identity and evidence

`nativeInspectorSelection` requires a character's exact base definition and nonzero native instance ID in the current complete confirmed account scope. Native definition qualifiers may be stripped only to their identical base ID; different character variants cannot substitute for one another. Preview, borrowed, temporary, NPC and unowned entries are rejected. The provider separately verifies the exact GLB, source renderer/skin, source-pose fingerprints, anatomy and native-unit receipt before mounting.

The viewer displays a **verified native home idle for exact THEMANDALORIAN** and corrected **static native poses for other characters**. It never plays the old rebaked-skin/legacy-animation path. Both the 43-pose and final 15-pose source overlays are inherited from `createRosterRoomSourceProvider`; the Captain Rex static helmet qualification remains visible. Static pose coverage does not claim full original Animator playback.

Each character keeps its original source authoring dimensions, once-only source scale/reflection and anatomical sole datum. Camera fitting includes the full original model and held props, without scaling a character to a common height. These source authoring units are not a verified SI metre conversion.

## Lifecycle and controls

`createRosterNativeInspector({catalogue, bindings, getInput, portraitFactory})` exposes `show(host, unit) -> cleanup`, `hide`, `whenSettled`, `getState` and `destroy`. `main.js` supplies its existing cached `rosterRoomInput(latestSceneStatus)`; there is no new status poll, account refresh or game request. An optional injected `getProvider` supports a caller-owned provider; the inspector never destroys that shared provider.

Only the latest selection can attach a lease. Acquisitions are serialized, superseded queued selections do not fetch, and closing or losing the confirmed scope aborts pending work and releases the current lease. A wallet-only revision does not reload a valid character. Late results after close/destroy release immediately. A failed source receipt or unavailable model uses the supplied portrait and an explicit unavailable message.

One renderer and lazy provider serve the inspector lifetime. Its template cache is bounded to three models and 128 MiB, with original textures decoded to at most 512 pixels for this small viewer. Lease release does not dispose shared geometry/materials. Drawing is on demand; static poses do not add another continuous animation loop.

Pointer drag orbits, wheel/pinch zooms and right-drag pans. Buttons provide zoom in, zoom out and reset. A keyboard-focusable canvas supports arrows, plus/minus and Home. Resize adapts the viewer to the existing bounded detail scroller and reveals the model plus close/zoom/reset controls; longer stats remain locally scrollable. Global privacy changes are acknowledged without adding another privacy mode or storing account IDs in preferences.

## Verification

Portable focused checks:

```powershell
node --test tests/roster-native-inspector.test.js
```

The default suite uses synthetic owned IDs and checks every one of the 351 packaged supported character definitions. It also loads six original weighted models and source poses, validates their native dimensions and camera bounds at several aspect ratios, and tests rapid selection, cancellation, scope changes, failed mounts, missing evidence and late destroy cleanup. Node tests retain real source geometry/matrices but omit image decoding after byte verification; actual Edge checks decode the original images.

Owner-only cached-account projection is opt-in, never an implicit dependency or committed private fixture:

```powershell
$env:CANTINA_INSPECTOR_STATUS_FIXTURE = 'C:\private\confirmed-status.json'
node --test tests/roster-native-inspector.test.js
Remove-Item Env:CANTINA_INSPECTOR_STATUS_FIXTURE
```

The staged full-app browser check uses a private-prefix static fixture, the held eight-account snapshot and mocked cached inspection responses. All external/non-GET game/helper requests are blocked. It verifies Mando, Vader, Ahsoka, Grand Master Yoda, Luke, Captain Rex and Admiral Ackbar; exact identity/owner, orbit/zoom/reset, keyboard/pointer controls, privacy, close/reentry, cache reuse, account switching and unavailable-selection fallback. Desktop and narrow layouts check the entire viewer and action controls against their actual local clipping panel, as well as document overflow. Evidence and build outputs are under ignored `work/roster-native-inspector/`; no deployed build is changed.

## Exact native motion integration

`roster-native-inspector.js` now lazily owns one `createRosterInspectorNativeMotionFactory` alongside the existing bounded static provider. The existing full-app renderer entry is unchanged; `main.js` needs no edit. After the same complete account/base/instance admission, the session passes the entire selected ownership tuple plus `confirmedOwned`, generation, abort signal and a current-selection callback into the factory. Wallet-only revisions do not restart the selected character; lost ownership/scope cancels it. Unsupported definitions go directly to static source admission. Failed native motion falls back to an independently verified static pose with a qualification, never a legacy retarget.

A dynamic lease must have the factory's private brand: only `mountRosterInspectorNativeMotion` may mount it. `mountNativeInspectorLease` still requires `pose.baked === true`; no static evidence guard was relaxed. An arbitrary `inspectorMotionVerified:true` object is rejected. The dynamic factory preserves the corrected `9b73f9…` original skin, its own native idle/Avatar, both pistol and rifle, native-unit outer conversion 1.0435076637991838, anatomical reference height 1.7829268323257565 and zero arbitrary floor lift. Frame/zoom/orbit operate on the camera and full-cycle bounds.

The existing visible renderer has exactly one owner tick, `mounted.motion.update(dt)`, with no second mixer or RAF. It caps delta at 0.1 s; hidden/offscreen/modal-hidden and paused views do not advance or catch up. Scroll/visibility/resize resumes drawing. The added Pause/Play button does not disable zoom/orbit/reset. Reduced motion holds actual source idle time 0, disables playback and remains observable through the existing `getState()` API. Close/scope changes abort acquisitions and release the exclusive pose lease; destroy drains the inspector's own lazy template. Shared static resources are not disposed by dynamic release. Static cache remains three templates/128 MiB and motion cache one template/one live instance.

Optional `getMotionFactory` is an injected-owner/test dependency; like an injected static provider, the caller owns its disposal. Normal full-app callers need no new argument. `getState()` adds `animation`, `reducedMotion`, `soleOffset` and bounded `motionFactory` diagnostics; privacy still removes account/instance identity.

### Local validation and packaging

`node --test --test-concurrency=1 tests/roster-native-inspector.test.js tests/roster-inspector-native-motion.test.js` covers ownership, fallback, unbranded rejection, cancellation, native size/skin/props/foot references and cleanup. The owner-only fixture remains explicitly opt-in through `CANTINA_INSPECTOR_STATUS_FIXTURE`.

The staged full-app Edge fixture under ignored `work/roster-native-inspector-motion/` uses the private `/starwars/` prefix, held account data and mocked cached reads. No helper/game endpoint is contacted and API writes are rejected. It checks actual animated-canvas changes, pause/readable controls, reduced motion, hidden hold, static Vader/Yoda and qualified Captain Rex, exact account switching, rapid selection, invalid ownership, zoom/orbit/reset, privacy, cache reuse and close/reentry/cleanup. Actual 980×620 and 390×740 screenshots and geometry checks cover the whole viewer and its local clipping panel. This is a local fixture check, not a deployed/audible/live-game test.

The motion factory resolves immutable original paths under `assets/cantina/mandalorian-locomotion/**`. Release packaging must include that exact directory in addition to the existing source-evidence packages. The current generic `nativeSceneAssets` allowlist does not copy it; the ignored QA build copies the pinned source package explicitly. The integration does not edit release/deployment files.

Only Mandalorian is animated here. Other definitions require their own exact corrected skin/Avatar/controller/clip evidence; all-214 animation, full Animator/finger/battle parity and slow walking remain unclaimed.
