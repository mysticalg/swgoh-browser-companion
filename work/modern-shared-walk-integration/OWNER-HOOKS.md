# Modern owner's reviewed shared-Walk closeout

**Not live and not applied.** No current controller/main/population/wander/provider/helper was edited by this review. Apply after the Modern owner's C1/metadata commit and rebase these small hooks; do not overwrite that commit with old source files. `reviewed-parent-hooks.patch` is a review-only two-file diff against exact current hashes recorded in `hook-review-receipt.json`. `review-hooks.mjs` only transforms source in memory for tests. It is not a new production scheduler/factory.

## Admission and compatibility

Both immutable tar SHA pins match;59new files were extracted only after validating every path/type/size and checking **all destinations absent**, with zero overwrites. Inventory: `admission-receipt.json`. Dependencies match the current parent: corrected original model `9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20`, existing Modern contract and native scale-one room, and current wander SHA `3244eeb2cc1b7b8af6d95c1cbc0763038026d90118cf97967cafa0b5dcf5bd6f`. `prepareNativeMotion(entry)` currently returns the correct **unposed** original template and cached receipts; it does not start Run until `createMotion` is called. The new facade intentionally never calls that Run factory.

Only exact confirmed-owned `THEMANDALORIAN` / `mandalorian` is admitted. Existing character selection, four-per-account cohort, instance IDs, model/Avatar fingerprints, source receipt, normalization, Modern scale contract and head anchors are retained. Do not substitute Beskar/other rigs, old539rebaked skin or portrait proxies.

## 1. Minimal population/wander diff

Apply/review `reviewed-parent-hooks.patch` after the current owner's commit:

- Population forwards `{generation, signal, isCurrent}` to its existing `prepareSpecial`. This is a **population generation**, not just a scene generation: a stale in-flight account/cohort preparation must be rejected. The new facade receives all three values; abort propagates through its existing lifetime logic.
- Population uses `special.motionSource || oldRunTag` and `special.sourceCapability || oldRunTag`, preserving the fallback's truthful labels and the owner's new actor metadata.
- After the existing complete straight/turn source sweep succeeds, call `planSharedTravel({from,to})`, accept only its shortened endpoint, then recheck the full shorter sweep. Null tries another route. Preserve requested/accepted diagnostic targets.
- Movement step is `min(remainingDistance, speed*dt, getAdvanceBudget(dt))`. Entry/exit bridge budgets are zero; `canAdvance` remains required. Phase is derived from actual accepted stand XZ displacement, never elapsed time alone.
- Route arrival requests idle and enters `settle`, retaining its mover slot until `motionSettled()` returns true. Do not turn/replan/advance during that exit bridge. Blocking timeout calls `cancelSharedTravel('source-sweep-blocked')`; reset reasons are consumed before state processing. Keep max2movers and all existing oriented furniture/actor sweep checks.
- Added `acquireIdleHold(key)` claims only idle/settled actors exclusively, prevents their wait timer/planner progressing while held, and keeps their collision footprints visible to other actors. Duplicate claims fail; release/dispose invalidates holds. This is used by the current conversation lease, not a second wander loop.

The review diff has no unrelated root/helper/native data edits. If a hook's exact source moved, the in-memory transform rejects ambiguity; merge those same operations explicitly rather than bypassing its hash check.

## 2. Existing controller's prepareSpecial call site

Add imports from `./modern-cantina-shared-walk.js` for `createModernSharedWalkAssets` and `prepareModernSharedMandalorian`; retain/import `modernMandalorianContract` from the existing `modern-cantina-motion.js`. Root's asset emitter must add ONLY `assets/cantina/shared-humanoid-walk` to its immutable namespace list. Existing `assets/cantina/mandalorian-locomotion` already emits the referenced exact model/idle/walk bytes. Do not emit historical source/native traces just for playback.

Use one lazy `value.sharedWalkAssets` per existing Modern room owner:

```js
value.sharedWalkAssets ||= createModernSharedWalkAssets({
  resolveAsset, fetcher: fetch,
  baseURL: new URL('/starwars/', document.baseURI).href
});
```

In the **existing** `prepareSpecial(item, context)` branch, keep its confirmed-entry construction, native source receipt lookup and room matrix. Pass them to the admitted facade:

```js
return prepareModernSharedMandalorian({
  entry, prepareNativeMotion, sourceReceipt,
  roomMatrix: value.room.root.matrixWorld.toArray(),
  modernMandalorianContract, assets: value.sharedWalkAssets,
  generation: context.generation,
  isCurrent: context.isCurrent,
  signal: context.signal,
  acquirePoseLease, reserveClearance, sampleFloor
});
```

The three hooks must be supplied by this existing room/population owner, using its actual native floor and chosen slot:

- **Pose lease:** synchronous `{valid, release}` for the freshly cloned model/stand, owned by the current population generation. Run's `createMotion`, a second idle mixer, social pose writer, procedural head writer and shared-Walk writer must never run concurrently on this clone. A WeakMap/token is sufficient because this branch clones a new exclusive actor and does not call Run. `valid` must include `context.isCurrent(context.generation)`, live signal and owner token. Dispose removes the token. Caption-only conversation does not acquire/write a second skeletal pose.
- **Clearance reservation:** use the slot/corridor already reserved by the current `choose` call for this actor's full `special.footprint/radius/height`. Do **not** call `placement.reserveSourceActors` on that same occupied slot: that would reserve it twice and reject its own existing slot. Verify the matching slot still belongs to this population generation and covers the requested full transition/body/weapon/support envelope; validate its oriented polygon with `placement.sourceSweepClear`. Return a release token tied to that slot's lifetime. Retain the actual wander whole-route/turn and other-actor checks. The supplied facade adds the .15source margin, and its height includes the declared2mm support budget; never reduce those values to fit.
- **Floor sample:** use the chosen slot's actual native floor ID/Y and geometry, not hardcoded y0 or a guessed plane. Confirm actual floor vertices under the entire reserved polygon share the admitted horizontal plane, the slot/source-floor identity and room matrix remain current, and `sourceSweepClear` covers it. Return `{verified,planar,coversEnvelope,id,revision,y}` with false values on missing/sloped/uncovered geometry. Native main floor912 has the supplied evidence; another floor requires its own actual proof. A stable room/floor revision is fine for static original geometry; changed floor/scale must invalidate/reprepare. The helper's source-floor summary alone (which tolerates35mm) is insufficient to assert exact planar support without checking the actual floor geometry.

If an admitted shared-Walk dependency is unavailable, retain the **existing** original0aRun branch as an explicitly diagnosed fallback. Do not relabel Run as Walk or silently change identities. Abort/stale generation must not start fallback work. A failed mounted motion is released/reprepared rather than sampled after lease disposal.

## 3. Existing mover records and frame order

For the new shared motion, append these optional fields to the **existing** actor record; retain other actors' old behavior:

```js
canTurn: () => motion.canTurn,
canAdvance: () => motion.canAdvance,
speed: motion.recommendedSpeed,
getAdvanceBudget: dt => motion.getAdvanceBudget(dt),
planSharedTravel: route => motion.planTravel(route),
motionSettled: () => motion.motionState.active === 'idle' && !motion.motionState.pending,
cancelSharedTravel: reason => motion.cancelToIdle(reason),
consumeMotionReset: () => motion.consumeNavigationReset()
```

Do not use the old `.toWorldSpeed(.7)` for shared Walk: its source cadence is approximately.603732Modern world units/sec, with accepted-distance phase. Preserve the current wrapper/stand outerScale contract; never apply Classic's1.982143factor here. Account task/reward/conversation anchors remain attached to the same stand and actual source head.

Before existing `wander.update`, call shared `motion.setPolicy({visible,modal,privacy,reducedMotion}, elapsed)`. Wander's active condition must require all four policies to permit movement. Apply accepted state XZ/yaw to stands as before, then call `motion.sample(elapsed)` **even for paused/reduced-motion shared actors** so their policy clocks freeze/reset without catchup. Other legacy motions can keep their old reduced-motion guard. Hidden-view warm retention must freeze policy/clock and retain owner leases, not dispose/reclone simply for view changes. On true account/cohort replacement or room destruction, release actors first, then `value.sharedWalkAssets.dispose()`.

## 4. Remove permanent mobile conversation exclusion

Replace `a.mobile || b.mobile` in the existing `safePairs` with the tested condition in `idleMobileEligible` (`review-hooks.mjs`): a mobile handle is eligible only when its current wander phase is `idle`, its actual motion active mode is `idle`, no pending bridge exists, it is not disposed, and current ownership/root/generation checks already pass. Turning/walking/settling actors remain ineligible.

At the start of **existing** `requestConversation`, atomically acquire `wander.acquireIdleHold(handle.id)` for each mobile participant. Roll back prior holds if a later claim fails. Include all hold `.valid()` results in the conversation lease's existing `valid` closure; release all holds alongside `conversationClaims` in its idempotent release path. `claimIdleMobileHolds` is an executable tested example for those few operations, not a new conversation scheduler. Do not import the work helper into production; inline the operations in the owner's existing lease. Keep existing source-idle/attention-yaw locks; captions/audio may play while the existing native idle writer runs, without forcing a shared contact, head/facial pose or turn. Route planning resumes only after lease release.

## 5. Validation and remaining actual-app proof

17supplied focused tests pass against the admitted packages and current compatible parent contract. The historical native trace (not part of the new runtime package) was missing locally; exact539136bytes/SHA`6d4d724b7008d79f8ad54253cfbe2a1ef0e350c416782ae4f538e26e1f2e8be0` were recovered from the earlier hash-verified6c713b4archive into this NEW work directory. `test-loader.mjs` changes only that test's `fs.readFile` path in memory; all original assertions/provenance keys remain unchanged. No old source namespace was modified and no native code was generated.

Five additional current-parent tests pass: shortened route/zero bridge budget/bounded step/settle slot, blocked cancellation, eligible settled mobile exclusive hold/release, partial pair claim cleanup/teardown, and population generation/signal/truthful metadata. They run actual parent functions transformed in memory, without writing production source.

Commands:

```text
node --experimental-loader ./work/modern-shared-walk-integration/test-loader.mjs --test --test-concurrency=1 tests/shared-humanoid-walk.test.js tests/modern-cantina-shared-walk.test.js
node --test work/modern-shared-walk-integration/parent-hooks.test.mjs
```

The original producer's real-room evidence is retained, not relabelled as a new live-primary browser run:1273trace rows/539Walk frames, at most2movers, whole-floor/prop clearance, stable standY/scale/head identity, blocked stop, privacy/reduced-motion and clean teardown. Its original source was native floor912. Shared Humanoid binding is valid; source nominal toe overlap42.197mm is compensated by explicitly **APP measured external root support**, max44.033mm at the current Modern outer scale. Foot-slip remains qualified (median.220474/p95.484775m/s proxy), pre-Avatar transitions are APP blends, and full native FootIK/Animator parity is not claimed.

After applying the owner's current-source hooks, it still needs an actual served Modern multi-account walk/idle/bridge/conversation hold/release test, max2/zero bridge travel assertions, task/reward/head anchor correspondence, modal/privacy/reduced policy checks, account switching and warm room reentry/teardown. This review is a consumable integration closeout; **not** a claim that the scene is already live or that root can skip those final checks. No game RPC, helper restart, source regeneration, spending or manual-battle work occurred.
