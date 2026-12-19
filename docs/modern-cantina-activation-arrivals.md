# Modern Cantina activation scene hooks

This is an independent parent-scene adapter for the imported `cantina-activation-arrivals/index.js` controller. It is **not mounted in the live app**. It installs no observer, ledger, status poll, RPC, renderer, animation loop or navigation engine. Root owns confirmed snapshot/outbox integration and the normal account-actor pool.

## Exact supported source

Only a current confirmed-owned `THEMANDALORIAN → mandalorian → unit.char_mandalorian_pre` is supported. The factory requires the owner's exact ownership callback before and after loading, exact account/base/native instance, positive current rarity, matching source generation/presentation scope and the current Modern geometry key. Beskar, portraits, other rigs, missing ownership, stale contexts and unproved motion wait explicitly; no proxy is created.

It reuses `prepareModernMandalorian` and the existing caller-cached `prepareNativeMotion`. The model is the restored original-skin **9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20**, original Avatar **be0263ba487c47458b5a97d3fd9014c85efd6a75093033126a0a963941a7f5f3**. The old `53912…` skin is rejected by the immutable player. Native clip/model/geometry/bind fingerprints remain the existing package's responsibility and are verified by that player, not bypassed by this adapter.

Modern retains its scale-one room and one original Z reflection. Mando's positive outer scale is **1.043507663799… = 1 / original export normalization**, preserving the exact inner reflected rig. Classic's 1.982143 room multiplier is never used. The outer root stays at the actual main-floor datum (about −0.000194236 source units); no per-frame foot projection, bone offset, floor lift, body shrink or held-prop removal is applied.

## Source geometry and authored route

The route is an **app-authored safe inner aisle**, not a recovered native entry/NavMesh/AI/door-opening sequence. It derives its origin and inward/side axes from original door node **1423** through `nativeToRoomMatrix`, and uses the existing placement owner's original main-floor **912** triangles, higher-floor exclusions, actual furniture/native NPC bounds and current actor/corridor reservations.

Original door world position is approximately **(−4.050000191, 0, −11.239999771)**. The closed door/frame and stacked crates prevent certifying threshold traversal with the complete held-prop envelope. The first accepted route begins **4.2 source units inside**, with 0.45 lateral offset, around **(−4.500000558, floorY, −7.039999810)**; its destination is **(−4.500000689, floorY, −5.539999810)**. It travels **1.5 source units** continuously. Other bounded offsets/distances are considered only if their entire sweep also passes; occupancy failure returns waiting, never a different arbitrary spawn.

The full immutable idle/run/all-local-bridge source envelope, including cape and both original weapons plus the existing 0.15 export-unit clearance, is reserved at its actual orientation over the entire route. Geometry checks use the existing shared `sourceSweepClear` and `reserveSourceActors`; they do not introduce another nav system. Current reservations are checked before every displacement. The textured fixture additionally samples all original animated native NPC meshes and checks their actual skinned bounds against that complete arrival envelope.

Motion starts through the existing prepared actor API: original home idle, its **labelled local** pre-IK enter bridge, original Run, the existing **labelled local** exit bridge at its permitted run boundary, then original home idle. These bridges and their scheduling are app adaptation, not original native arrival transitions. External travel speed **0.7 × outerScale room units/s** is authored, matching the existing Modern crowd speed; it is not a recovered no-slip speed. Original source run flight/toe overlap remains visible and measurable.

## Owner integration contract

```js
const hooks = createModernCantinaActivationArrivals({
  room: modern.room,
  placement: modern.placement,
  actorRoot: modern.actorRoot,
  sourceReceipt: sourceProvider.sourceReceipt(exactMandoRecord),
  prepareNativeMotion,                  // existing shared cached preparer
  isOwned: exactCurrentConfirmedOwner,  // (event, context) -> boolean
  hasResident: exactPoolMembership,     // (event) -> boolean
  claimAdmission: claimExactInstance,   // synchronous lease below
  reserveMover: sharedMaxTwoMoverLease, // includes ordinary wanderers
});
const arrivals = createActivationArrivals({scene: hooks.scene, maxActive: 2});
// Use hooks.roomKey and hooks.geometryEvidenceKey in the controller context.
// Existing frame loop: arrivals.update(dt), then tick existing resident rows.
// Existing confirmed observer/outbox alone supplies genuine admitted events.
```

`claimAdmission({event, identityKey, signal})` must atomically claim the exact `[account, definition, instance]` and return `{valid(), adopt({row,isCurrent}), release(reason)}`. The **normal pool must exclude claimed instances before it rebuilds**, and continue to recognize adopted residents. This is required to prevent a regular spawn from racing an arrival. `adopt` must be synchronous/atomic, recheck `isCurrent`, add that exact row to the existing pool and return an idempotent `{release(reason)}` handle. It must never create another model. The callback's `release` removes only its own pool membership; this adapter owns the arrival clone/pose/reservation cleanup.

The adopted row exposes `identity`, `anchor`, exact native `head`, `spot`, `update(dt,{visible,reducedMotion})` and `release(reason)`. Attach existing task/reward/account labels using its exact identity and native head; do not broadcast the event to unrelated actors. Tick `row.update` **once in the existing frame loop**, not its mixer or old prepared-motion clock separately. One handoff call is deliberately skipped so a row admitted during `arrivals.update` cannot receive a second pose tick when the same frame subsequently iterates the pool.

`reserveMover` returns a synchronous `{valid(),release()}` lease from the **existing global max-two budget**, never a separate max-two counter. The adapter holds it through travel and exit, then releases it at successful destination retention. `reserveSourceActors` must be the same synchronous, non-reentrant placement owner used by the normal crowd. Corridor-to-destination replacement performs no await/event/render between release and reserve; on failure it rolls back or cancels before admission. The destination alone remains occupied after adoption.

Signal/context/scope/ownership loss, invalid occupancy, timeout, bad handoff or disposal removes the new actor and releases only its pose, cloned skeletons, admission, mover and footprint leases. A late asynchronous motion bind is drained and disposed without attaching. Shared cached geometry/materials/textures are not disposed. Modal/hidden updates freeze the source clock and root position. Reduced motion reserves a destination and shows verified source idle without a mover or a simulated walk. Root must propagate visibility/reduced-motion policy to already-adopted pool rows, and call `arrivals.dispose()` plus `hooks.dispose()` on final room teardown.

## Verification and limits

`node --test tests/modern-cantina-activation-arrivals*.test.js` uses synthetic accounts/instances and original immutable source bytes. No private snapshot or game server is needed. Tests cover actual room geometry, exact scale/skin, independent original skin replay, continuous displacement, one pose updater, full occupancy, retained destination, global mover exhaustion, unsupported/unowned variants, account/context cancellation, pause/reduced motion, late binding and failed-admission rollback.

The isolated textured Edge fixture is `tests/fixtures/modern-cantina-activation-arrivals/index.html`; local staged outputs, screenshots and request logs are under ignored `work/modern-cantina-activation-arrivals/`. Its camera/lights are explicitly review presentation, not the game's active camera/output state. A silent historical baseline and one synthetic consecutive confirmed owned addition produce one arrival. Replayed status does not produce a second actor. The original room and NPC playback run during the fixture; body/props/head are measured from actual skinned geometry.

Reproduce from the checkout root (installed dependencies and Edge required):

```sh
node --test tests/modern-cantina-activation-arrivals.test.js tests/modern-cantina-activation-arrivals-source.test.js
node tests/fixtures/modern-cantina-activation-arrivals/build.mjs
node tests/fixtures/modern-cantina-activation-arrivals/browser.mjs
```

The eight portable tests include six lifecycle/geometry cases and two independent recorded-source replay checks. The browser checker launches its own bounded headless Edge, serves only local files through intercepted GETs, forbids API/helper/RPC requests, and closes the browser in `finally`. It records `browser-report.json`, baseline/entry/run/bridge/idle screenshots and final resource cleanup. Its staged fixture build is separate from `dist`, so these checks do not modify the running companion or its private release. `recorded-source-proof.json` contains only synthetic identities and original geometric samples; it contains no user snapshot, credential or real account event.

Still unsupported: native threshold/door traversal, a native arrival FSM, slow walk, other character rigs, arbitrary floor-step transitions and sitting/drinking. A fully occupied inner aisle can legitimately remain waiting. This adapter does not certify every future NPC/room geometry revision: the parent must invalidate/rebuild geometry context when its room/occupancy evidence changes. Root feed/ledger/admission integration and final full-app mounting are separate reviewed work; neither live production nor the sealed static-inspector build was changed here.
