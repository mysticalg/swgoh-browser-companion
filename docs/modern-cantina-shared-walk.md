# Modern shared Walk integration bridge

Base: `96a20c500dcea5089cc899673081cd8738b76133`. This is an additive, tested owner integration bridge, **not an applied live-main change**. Only exact confirmed-owned THEMANDALORIAN/modelkey mandalorian is admitted. No Ahsoka/Vader/Luke or generic-proxy coverage is implied.

## Pinned dependencies

- Correct original weighted skin: `9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20`.
- Original Avatar tree: `be0263ba487c47458b5a97d3fd9014c85efd6a75093033126a0a963941a7f5f3`.
- Immutable shared-Walk manifest: `6516b2b1d9aa2fcfe3c0458dd99ebd968edc4ba5596a0b3ff8e15fd4f8c695cc`; its individual model/idle/walk/pre-Avatar bridge bytes are verified before use. Existing `assets/cantina/shared-humanoid-walk/player.mjs` is imported unchanged.
- Current parent snapshot head `5f5449a0fdb9b048e6add89d821757b955584e1e`; contract-manifest SHA256 `89a786602396a89d452ba9f90b1d0edb6707c68e5422cad83e7a5778b333ad86`. Coordinator-supplied archive SHA256 `0e24fda484f33033198192ce6de502a257acbc5c11a2df255ea0d483bc350a80` (archive not independently available here). Every staged source file independently matches its manifest; the informational native-motion excerpt matches after CRLF-to-LF only. No staged file is vendored or committed.
- Fixture original Modern room is read using `git show 62c7be0:<path>` from the other checkout, without modifying or executing its entrypoints. Scene SHA256 `aa715118ac31d1cc748de516a9422d5859a219970299edff22589d33e4e6acd1`; complete accessed asset hashes appear in browser-proof.json.

## Owner call sites

Create one `createModernSharedWalkAssets({resolveAsset,fetcher,baseURL})` per scene asset owner. Resolver must return same-origin static GET paths under `/starwars/`. Dispose it on owner destruction, after actor releases. Shared preparation caches source bytes/hash receipts; it does not fetch accounts or start a renderer/clock.

Replace only the existing conditional exact-Mando **prepareSpecial** branch:

```js
const special = await prepareModernSharedMandalorian({
  entry, prepareNativeMotion, sourceReceipt, roomMatrix,
  modernMandalorianContract, // import existing validated parent implementation
  assets: sharedWalkAssets,
  generation, isCurrent: g => g === sceneGeneration, signal,
  acquirePoseLease, reserveClearance, sampleFloor
});
```

The prepared native loader must supply the **unposed original-reference exact 9b template**, with `loadedModelSha256`. Its old Run `createMotion()` is never called. The new facade returns the existing `model/contract/radius/footprint/height/mount/release` shape plus truthful `motionSource/sourceCapability`. Do not run a normal idle mixer or head-pose writer on this model alongside its exclusive source pose lease. Its source head is returned for attachment/read-only label tracking; parent retains head/gaze priority policy.

Hooks are synchronous: `acquirePoseLease({entry,model,stand,generation,contract})` returns `{valid(),release(),onSupport?}`; parent must already suspend competing pose writers. `reserveClearance({...,envelope,footprint,radius,height,floorY})` returns `{release()}` only after reserving the complete transition/body/weapon/support envelope. `sampleFloor` returns `{verified:true,planar:true,coversEnvelope:true,id,revision,y}` from actual room geometry and current occupancy. Its floor is horizontal, upright, uniform-scale; unsupported changing/tilted floors refuse playback. Parent must retain route sweep checks, not use the reservation as a substitute for navigation.

`mount(stand,seed,floorY)` sets the existing parent's outerScale and attaches a child support wrapper. The stand must already lie on that floor. It returns `{motion,head,idleClip,walkClip,nativeSharedWalk:true}`. `release()` restores the stand's previously owned scale and removes this wrapper; it disposes clone skeletons only. Borrowed geometry/materials/textures and the shared prepared template remain owned by the parent cache. Reentry requires a fresh facade/mount/lease.

### Required narrow wander hooks (not a drop-in wall-clock replacement)

The exact reviewable patch is `tools/modern_cantina_shared_walk_patch.mjs`, exercised in memory against snapshot wander SHA256 `3244eeb2cc1b7b8af6d95c1cbc0763038026d90118cf97967cafa0b5dcf5bd6f`. It refuses changed source. Primary must review/apply equivalent edits to its current file, not run this as a source overwriter:

1. **After existing full straight/turn sweep succeeds**, call `planSharedTravel({from,to})`. If null, try another route. Otherwise replace target XZ with returned XZ and recheck the shorter sweep. Preserve requested target diagnostics. The accepted target only truncates the already-cleared path; no extension/clearance reduction.
2. Cap each accepted step with `motion.getAdvanceBudget(dt)` in addition to distance and `speed*dt`. Idle/entry/exit budgets are zero. Keep `canAdvance` gating.
3. Arrival requests idle and enters `settle`, retaining its mover slot until `motionSettled()` is true. This allows source exit bridge to finish without additional nav distance. Do not immediately plan a new route or rotate during exit.
4. Genuine blocked-stop timeout calls `cancelSharedTravel('source-sweep-blocked')` before ordinary wait. This instant APP fallback samples original own idle, clears pending stride and stops at the last safe position. It does not teleport or demand unavailable extra travel. No native transition claim is made for emergency cancellation.
5. Consume `consumeMotionReset()` before state processing; reset to ordinary idle/wait so reduced-motion cancellation cannot leave an old target active.

Pass these optional fields on shared-Walk actor records; other actors retain their original behavior:

```js
canTurn: () => motion.canTurn,
canAdvance: () => motion.canAdvance,
speed: motion.recommendedSpeed,
getAdvanceBudget: dt => motion.getAdvanceBudget(dt),
planSharedTravel: r => motion.planTravel(r),
motionSettled: () => motion.motionState.active === 'idle' && !motion.motionState.pending,
cancelSharedTravel: reason => motion.cancelToIdle(reason),
consumeMotionReset: () => motion.consumeNavigationReset()
```

Before `wander.update`, call `motion.setPolicy({visible,modal,privacy,reducedMotion}, elapsed)` on these shared motions. Apply accepted stand positions/yaws as usual, then call `motion.sample(elapsed)` **also during paused/reduced frames**. Policy freezes without catchup and primes the distance clock before resumption. Parent still owns actual privacy hiding of the scene. Do not advance stands while frozen. Idle/APP bridges use bounded elapsed time; the Walk phase uses measured accepted stand XZ distance only. Finite clock and budget/floor violations close the pose lease and throw for owner diagnostics. Parent should release/reprepare failed actors rather than continuing a disposed motion.

In population metadata use `special.motionSource || existingRunTag` and `special.sourceCapability || existingRunTag`, as in `patchPopulation`, instead of falsely labelling shared Walk as Run. No changes to account admission are required.

## Native versus APP policy

Original `hmn_barpatron_walk` targets the verified exact original HumanAvatar/skin; original own home idle and props remain intact. Source-local source poses, skin binding, normalization and reflection are unchanged. Native own Run remains available in its old independent package. No own-controller shared-walk membership, native social FSM or whole Animator parity claim.

Existing sealed bridges are APP pre-Avatar source-input blends. Optional sole support is the sealed APP measured-sole external root lift, not native FootIK. This bridge applies lift to an external child **without altering nav stand XZ/Y**. Parent `modernMandalorianContract` alone supplies outer scale `1.0435076637991838`; no duplicated normalization/Classic factor. Source stride `0.7714141476742843` becomes about `0.804975` world units; source recommended speed `0.5785605417859221` becomes about `0.603732` world units/s. Entry ends at source time .25, so the first target budget is `(1-.25/sourceDuration)*worldStride`; later complete strides follow. This is explicitly APP distance-to-phase policy.

## Actual integration evidence

`work/modern-cantina-shared-walk/fixture.mjs` imports the staged **actual parent population, scale contract, placement and wander**, applying only the above in-memory hook patch. Its floor is original mesh 912 with original floor triangles/furniture obstacles, not a plane stand-in. Four synthetic instances share one source cache and one exact template; no account data. Three had accepted travel during this bounded run; the fourth remained safely idle under current placement/planning. This does not claim every live primary route is reachable.

Edge/WebGL captured 1,273 trace rows, 539 with shared Walk active, maximum two mover slots, all recorded full footprints safe, fixed stand floor Y `-0.00019423553021624684`. First two actors each accumulated 6.792 world units by the normal checkpoint; normal return/settle paths are recorded. Maximum external support was 44.033mm at the injected outer scale. Original head transforms and scale were recorded every frame. An APP test obstacle was inserted ahead of one already-cleared route: travel stopped safely and own-idle cancellation completed; no source-clearance threshold changed. Privacy froze position and source phase, reduced motion returned own idle, and resume continued without catchup. Old Run factory calls: zero. Teardown: zero actor roots, leases or reservations; zero shared geometry/material/texture disposal. No page errors or external/API network calls; browser-local embedded-image blob URLs and a rejected unsolicited favicon are separately recorded.

Images: `01-entry.png`, `02-walk-close.png`, `02b-walk-close.png`, `02-walk.png`, `03-blocked.png`, `04-resumed.png`. Close frames show original textured body/rifle and changing gait in the real room. Camera/lights are APP review inputs, not original live-game lighting parity. Room's old immutable NPC rendering is outside this bridge. No live-primary mount, release or deployment was performed.

## Reproduce / inventory

```text
node tools/modern_cantina_shared_walk_browser.mjs
node --experimental-loader ./tools/modern_cantina_shared_walk_loader.mjs --test --test-concurrency=1 tests/modern-cantina-shared-walk.test.js
git diff --check
```

Requires the read-only staged parent receipt and immutable other-checkout room source. Browser tool starts one ephemeral local GET-only server/Edge and closes both in finally. Numeric tests load original binary skin, omitting image decode only; browser loads the full textured GLB. Tests cover source/hash/ownership/refusal, abort/cache/origin, exact clone/mount/support, stationary budgets, accepted distance, pause/resume, reduced motion, lost lease, resource teardown and actual parent-floor trace. No root build or unchanged broad source suites are rerun.

Owned inventory: root facade; three tools (guarded patch, Node loader, browser runner); one focused test; this handoff; owned fixture HTML/module, browser report/local notes, derived floor proof and six PNG evidence frames. Parent staging and pinned room/model bytes are **not included**. Primary's remaining work is to apply the reviewed call-site hooks to its evolving main/wander/population and perform its normal live release checks. This package does not hold that release or edit any primary file.
