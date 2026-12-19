# Selected Visas portrait runtime adapter

`cantina-representative-motion-runtime.js` adapts the verified native Visas asset
package to the primary scene's prepared-asset interface. It is an **appearance-only**
binding: `PLAYERPORTRAIT_VISAS` / `VISASMARR` / `visas_marr`, exact native Avatar
`545065041599138601`. It neither requires nor produces roster ownership or unlock
evidence. It never substitutes another actor for an unsupported portrait.

## Ready-to-wire API

```js
import {createRepresentativeMotionLibrary} from './cantina-representative-motion-runtime.js';

const representatives = createRepresentativeMotionLibrary({loader, prepareAvatarRender});
if (representatives.supports({
  portraitId: account.portraitId,
  definition: 'VISASMARR',
  modelKey: 'visas_marr',
})) {
  const asset = await representatives.load({
    account, // account.portraitId must be exactly PLAYERPORTRAIT_VISAS
    definition: 'VISASMARR',
    modelKey: 'visas_marr',
  });
  // Preserve the primary owner's stale-load/account-generation check here.
  const root = skeletonClone(asset.template);
  // External scale remains 1; place with level yaw and translation only.
  stand.add(root);
  const motion = asset.createMotion(root, seed, {
    floorY: () => actualWorldFloorUnder(stand),
    onUnsafe: ({reason}) => revokeActorLocomotion(reason),
  });
  // Existing visible/unpaused frame loop, exactly once per actor:
  motion.sample(nowSeconds);
  // Navigation may request only these verified names:
  motion.play(asset.walkData.name);
  motion.play(asset.idleData.name);
  motion.play(asset.poses[0].name); // native one-shot look-left
}
```

The return value is `{template, idleData, walkData, poses, radius, createMotion}`.
`poses` contains native look-left and shoulder fidgets. `radius` is the maximum
native idle/walk/fidget swept radius plus the catalogue's 0.12 blend margin,
currently `1.1146011671732294` world units at external scale 1. Navigation must
reserve it along the entire route and while idle or blending. No translation,
scale normalization, turning, routing, animation timer, or game request is created
by this module.

`supports({portraitId, modelKey, definition})` requires all three exact strings.
`load(patron)` separately requires the account's actual `portraitId`; an optional
top-level `patron.portraitId` must agree. Missing/substitute identities are rejected
before any fetch. `rosterConfirmed` and `ownedDefinitions` are intentionally not
consulted. Unknown portraits, including `PLAYERPORTRAIT_KELDOR`, must remain on the
primary owner's honest identity fallback.

## Asset and idle integrity

The library lazily fetches the local manifest and only the five selected Visas
assets: model, exact idle, walk, and two fidgets. SHA-256 of every file is checked
against the manifest **before model parsing**. The manifest scope, portrait,
UnitDef, paths, exact Avatar, Avatar fingerprint, sidecar identity and complete
joint bindings are checked; invalid assets never produce a prepared template.
One shared template/promise bounds the cache. Concurrent accounts share assets
without sharing actor mixers.

`template.userData.nativeAnimation` contains the identical parsed, hash-verified
native idle bytes, including its native weapon position/scale tracks and its
grounded pelvis/contact data. The adapter does not regenerate the idle. This data
is compatible with the primary owner's existing native-idle footprint sampler.
Dispose that temporary sampler before creating this motion; do not run an extra
idle mixer on the same actor.

`template.userData.representativeMotionIdentity` is the cloneable receipt, with
portrait, UnitDef, model key/hash, Avatar ID/hash, `appearanceOnly: true` and
`ownershipEvidence: false`. Only a skeleton-aware clone preserving that exact
receipt may bind. There is no `ownedMotionIdentity` receipt. Shared sidecar data
is frozen; individual actors must not mutate or dispose shared template geometry,
materials or textures. Model preparation may adjust rendering but must retain
the exact hierarchy and external unit scale.

## Animation, contact, account switching and cleanup

`createMotion(root, seed, {floorY, onUnsafe})` exposes `name`, `mixer`,
`play(exactClipName, blendSeconds = 0.35)`, `sample(seconds)`, `dispose()`, and
read-only `currentClip`, `disabled`, and `contactState`. It owns one mixer and four
cached actions: exact looping idle, looping in-place walk, and the two one-shot
fidgets. Fidgets blend back to exact idle automatically. Unsupported names,
seating, or drinking return `false`; no chair, cup or substitute pose is created.
The same root/account/library reuses its existing motion, while another account
or library cannot attach a second representative mixer.

The adapter reuses `createOwnedContactGuard` strictly as a geometry/placement
primitive; that guard does not read or establish ownership. Combined actual sole
probes from the exact idle and all three motions bracket the one mixer update.
It refreshes moving ancestor and skinned-mesh bind matrices and adjusts only the
pelvis in parent coordinates, including interrupted/entry/exit blends. Root scale
must remain 1 with level yaw. `sample` takes absolute seconds and derives a
nonnegative delta capped at 0.1; the first delta is zero.

`floorY` must be a finite actual world-floor height or `(root) => finiteHeight`,
without an arbitrary lift. Missing probes, invalid floor/placement, or correction
greater than 0.15 world units disable motion, restore the exact native idle,
and call `onUnsafe` once. The callback supplies `{reason, portraitId, definition,
modelKey, modelSha256, avatar, avatarSha256, appearanceOnly, ownershipEvidence,
contactState}`. The owner must revoke navigation/root locomotion when called.
The adapter never moves the root to hide contact failure. It also disables a
retained actor if its bound account identity or selected portrait changes.

Dispose actor motion before removing its cloned skeleton. This releases contact
correction, all four actions/bindings, finish listeners and root registration.
After actor removal call `representatives.dispose()` to release shared template
geometry/materials/textures/skeletons; both disposals are idempotent. Pending
loads fail closed when disposed or when the selected account/portrait changes.
The primary owner retains scene-generation cancellation and clone cleanup.

## Verification and evidence boundary

```powershell
node --test --test-concurrency=1 tests/cantina-representative-motion.test.js tests/cantina-representative-motion-browser.test.js tests/cantina-representative-motion-runtime.test.js
```

The seven adapter tests cover exact appearance support without ownership,
byte-verification-before-parse, Avatar/path and clone-receipt failures, identical
native idle data, lazy bounded reuse, one mixer/four actions, bounded delta,
one-shot return, actual GLB hierarchy/geometry/skin weights/inverse binds and
sole contacts through blends under moving/rotating/translated parents, isolated
accounts, selection changes, unsafe fallback and pending/GPU/action cleanup.
The deterministic loader omits texture decoding only. Existing source-package
tests additionally cover the original GLTFLoader browser playback fixture.

Native asset provenance and unimplemented seated/drinking/contact and Kel Dor
identity evidence remain in `docs/cantina-representative-motion.md`. Primary
cached-account scene placement, actor identity mapping and visible locomotion
still require the primary owner's served-scene validation. This change edits no
existing catalogue, asset, scene, navigation, account UI/feed or index file, and
does not publish or call game endpoints.
