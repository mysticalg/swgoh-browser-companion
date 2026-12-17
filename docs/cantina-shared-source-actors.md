# Current provider integration: Ahsoka, Vader and Farmboy Luke

Base `ddee91b540fe3816a7087c66660052bedb308972`; this is an additive runtime bridge. The sealed Mando bridge and all parent files remain unchanged. The current staged parent snapshot is head `71c9cd3d955d9f7e057cb2c52a308ee6dcc31284`; its contract-manifest SHA256 is recorded in `work/cantina-shared-source-actors/browser-proof.json`, and its coordinator archive SHA256 is `9559bb15728a0982ac0387d56f57e0bd3b86632232fca67e8715158f74f8e88c`.

The canonical source gates are `AHSOKATANO -> ahsoka`, `VADER -> vader`, and `LUKESKYWALKER -> luke_ep4`. Entries must be complete confirmed ownership entries with matching model key; selected portraits and aliases are refused. The exact current served model hashes are Ahsoka `ab235338257dbbb88e118a02e45099f76afc4e14b290076d52bd672640a2854b`, Vader `8a75cc76d67cd88d39c41977eb62ca976f58c4542740493e6acb643117f8ae8b`, Luke `6686d8210114cb255c883f2ddd952a7ff726348cea8c1c0b0af35ba3751a7050`; the staged admission receipt says all three match their sealed walk/carry receipts.

## Parent mount contract

Create one `createCantinaSharedSourceActorAssets({resolveAsset, fetcher, baseURL})` cache using the same-origin `/starwars/` resolver. It loads only the already completed source catalogues, exact model/skin receipt bytes and matrix buffers. It does not fetch accounts or create a renderer. Dispose it after actor leases have released.

In the provider's special preparation branch, try this registry before the existing Mando branch:

```js
const special = await prepareModernSharedSourceActor({
  entry, assets: sharedSourceActors,
  acquireSourceLease: (entry, options) => provider.acquire(entry, options),
  sourceMetadataFor: ({ definition, modelKey, modelSha256 }) =>
    nativeIdleMetadataFor({ definition, modelKey, modelSha256 }),
  createNativeIdleMatrixAdapter,
  reserveClearance, sampleFloor,
  generation: actorGeneration,
  isCurrent: generation => generation === actorGeneration,
  signal
});
```

`nativeIdleMetadataFor` must return the current provider's metadata with its exact `basis.rootTransformId`, `sourceTransformIds` and export-node bindings. The adapter is the existing `createNativeIdleMatrixAdapter` and its `nativeIdleNodeIndex` tags; no name-based rebinding is accepted. The bridge checks that every source target Transform ID is present in the current provider metadata, then filters the full source frame to the provider's exact exported ID order before calling `applySourceLocalMatrices`. This preserves the source's extra transform channels while using the current weighted skin's actual exported forest.

`acquireSourceLease` must return the current exact provider lease: `exact`, `sourceValidated`, `originalWeightedSkinRestored`, `object`, `sourceReceipt`, `scaleContract`, `animation`, `valid()` and `release()`. The bridge pauses `lease.animation` before its source player writes. Its one pose writer is the source matrix adapter; the paused native-idle player is not sampled by the parent while this facade owns the lease. Release restores the captured source pose, unpauses the old player, and releases the provider lease exactly once. A generation, lease, model or floor failure disposes the source player and refuses further writes.

### Units and support

Walk/carry receipts are in source-native stage units. The current GLB has a legacy export normalization root and the provider's `C = lease.scaleContract.outerScale` converts that model to the native stage. The bridge passes `outerScale: 1` to the source player, converts accepted parent XZ distance to source distance by `distance / C`, and converts source stride, speed, full swept envelope and measured sole support to world by `C` exactly once. The stand retains the provider scale `C`; an APP support child moves by `worldLift / C` under that stand. No 1.75 m normalization, second `C`, floor offset, bone edit or prop hide is applied.

The returned shape matches the Mando integration: `{model, contract, radius, footprint, height, mount, release, definition, modelKey, modelSha256, motionSource, sourceCapability}`. `mount` returns `{motion, head, idleClip, walkClip, nativeSharedWalk}`. `motion` exposes `play`, `sample`, `setPolicy`, `getAdvanceBudget`, `planTravel`, `canTurn`, `canAdvance`, `recommendedSpeed`, `motionState`, `consumeNavigationReset`, `cancelToIdle`, `holdConversation`, `conversationHold`, `dispose`, `idleClip` and `walkClip`. The source facade never creates a mixer, RAF, timer, fetch loop or renderer.

Parent movement must use the accepted-distance hooks from the sealed Mando bridge: call `planTravel` after the original route sweep, cap each step with `getAdvanceBudget`, sample after stand positions are applied, hold a settle state until `motionState.active === 'idle' && !pending`, and cancel to source idle on a real blocked stop. The source phase is measured from accepted stand travel, not attempted distance or wall clock. Idle/entry/exit/reduced-motion budgets are zero. The exact in-memory population patch is `tools/cantina_shared_source_actors_patch.mjs`; it is hash guarded against parent population SHA `9db10ea70581b7589aae2522673d603b18dfa7625bb2fccf4ef64fa74323ac8b` and changes the three hardcoded special `modelKey:'mandalorian'` values to `special.modelKey || 'mandalorian'`, while preserving the existing dynamic `motionSource` and `sourceCapability` hooks.

## Conversation hold

`motion.holdConversation(reason)` succeeds only when the source actor is idle and settled. It pauses the same source player and returns a release token; it does not add a pose writer, turn the root, or claim a social animation. Parent's pair scheduler should use this as an eligibility/temporary hold hook, exclude a held actor from movement, then release before resuming its normal source idle. The current `safePairs` function still excludes all mobile actors; the parent should make this narrow hold-aware change in its own file rather than modifying it here: an actor with a valid idle hold may participate, while an active walk remains excluded.

## Browser evidence

`tools/cantina_shared_source_actors_browser.mjs` serves one local GET-only fixture. The fixture loads the three exact current GLBs and exact parent `native-idle-runtime.js` adapter, applies source matrices to provider-shaped restored leases, and uses floor mesh 912 from the earlier actual parent placement proof (`work/modern-cantina-shared-walk/parent-floor-proof.json`). It is not an account fixture; all ownership is synthetic and explicitly marked so.

The run captured idle, accepted source movement for all three, a pair idle hold, modal pause, resume and teardown. Ahsoka and Vader moved in the first two-mover window, then Luke moved after those slots returned to idle; the maximum active movers remained two. Source sizes were preserved through provider C (`Ahsoka 0.834021`, `Vader 1.111027`, `Luke 1.054595`), with visible original textures, weapons and body proportions. The report records source raw sole/lift, accepted distance, source clip, floor ID, model admission hash and request list. Teardown released all leases/reservations and disposed zero shared geometry/material/texture resources. Browser-local WebGL driver warnings are excluded; no page errors, external requests, account/API calls or mutations occurred.

The fixture is a provider-shaped integration proof, not a live primary mount. Primary still owns applying the reviewed preparation registry, `modelKey` population patch, wander accepted-distance hooks and hold-aware pair eligibility to its evolving runtime.

Run:

```text
node --test --test-concurrency=1 tests/cantina-shared-source-actors.test.js
node tools/cantina_shared_source_actors_browser.mjs
git diff --check
```
