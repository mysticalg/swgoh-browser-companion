# Exact owned-character motion runtime bridge

`cantina-owned-motion-runtime.js` connects the six verified v2 rigs to the primary
scene without retargeting, replacing an account character, normalizing the model
again, creating another animation loop, or issuing game requests. It changes no
primary scene, roster, helper, navigation, selection, or account UI file.

## Owner integration

```js
import {createOwnedMotionLibrary} from './cantina-owned-motion-runtime.js';

const ownedMotion = createOwnedMotionLibrary({loader, prepareAvatarRender});
if (ownedMotion.supports(patron.definition)) {
  const asset = await ownedMotion.load(patron);
  // Retain the primary owner's account-generation / stale-load check here.
  const root = skeletonClone(asset.template);
  // Keep exported unit scale. Do not run the old 2.35-height normalizer.
  stand.add(root);
  const motion = asset.createMotion(root, seed, {
    floorY: () => actualWorldFloorAt(stand.position),
    onUnsafe: ({reason}) => disableActorNavigation(reason),
  });
  // Reserve asset.radius continuously, including all blends and fidgets.
  // Per existing visible/unpaused frame, exactly once:
  motion.sample(nowSeconds);
  // Navigation chooses only the exact verified names:
  motion.play(asset.walkData.name);
  motion.play(asset.idleData.name);
  motion.play(asset.poses[0].name); // native look-left, one shot
  // Before the actor's skeleton/clone is removed:
  motion.dispose();
}
```

`patron` must contain an exact string `definition`, its matching `modelKey`, and
`account: {rosterConfirmed: true, ownedDefinitions: [...]}`. Supported definitions
are `LUKESKYWALKER`, `PRINCESSLEIA`, `HANSOLO`, `OLDBENKENOBI`, `MACEWINDU`, and
`REY`. This is an availability check, not ownership or account-avatar selection.
`load` rejects unsupported, mismatched, or unconfirmed ownership before fetching.
It rechecks ownership after asynchronous loading and before motion creation.

`load` returns `{template, idleData, walkData, poses, radius, createMotion}`. The
template contains the exact native idle in `userData.nativeAnimation` and an
exact-model receipt in `userData.ownedMotionIdentity`, retained by skeleton-aware
cloning. Only clones with that receipt may bind. The model's native exported
height is normalized to 1.75 at external scale 1; level yaw and translation are
allowed, tilted/scaled placement is rejected. `floorY` is required: a finite world
height or a function `(root) => finiteWorldHeight`. Do not pass an arbitrary lift.

The library fetches its manifest once on first use and only the requested rig's
model, idle, walk, look-left, and shoulder sidecars. SHA-256 is computed from the
actual bytes of **all five files before GLTF parsing** and checked against the
native evidence manifest. Model path, UnitDef, Avatar, idle name, clip identity,
joint uniqueness, track spans, and normalized rotations retain catalogue guards.
Only six supported keys can occupy its template/promise cache. Concurrent loads
for the same rig share the asset load but retain separate ownership checks.
Shared sidecar data is frozen; model geometry/materials/textures are shared and
must not be modified or disposed by an individual actor.

## Animation/contact contract

`createMotion(root, seed, {floorY, onUnsafe})` returns:

* `name`, `mixer`, `play(exactName, blendSeconds = 0.35)`, `sample(seconds)`,
  `dispose()`;
* read-only `currentClip`, `disabled`, and `contactState` getters.

It creates one mixer and four cached actions: native idle, looping in-place walk,
and the two native one-shot fidgets. It never creates raw-pose sessions or a
second mixer. Repeated creation for the same root/library returns the existing
motion. A different library cannot attach a second mixer to that root. Fidgets
blend back to the exact native idle on their mixer finish event. Unknown names,
including sitting/drinking, return `false` without changing animation.

`sample` derives a nonnegative delta capped at 0.1 seconds; the first sample has
zero delta. It removes the prior pelvis correction, advances the mixer exactly
once, then checks the combined verified sole probes and corrects pelvis elevation
in its parent's coordinates. The guard refreshes ancestor matrices and invokes
the skinned meshes' `updateMatrixWorld` overrides, so translated/moving scene
parents do not leave stale bind matrices. The same guard covers entry/exit and
interrupted blends. It never translates the root, scales the actor, tilts it, or
adds a prop. The returned radius is the maximum precise swept radius across all
three motion contacts, including the evidence's safety margin.

A nonfinite floor, missing/invalid probes, nonlevel/scaled placement, or required
correction over 0.15 world units disables motion and invokes `onUnsafe` once with
`{reason, definition, modelKey, contactState}`. It removes contact correction and
restores the exact native idle directly from its verified tracks without a second
mixer update, root teleport, fallback character, or pose substitution. Subsequent
samples can advance idle but never reenable walking. The owner must revoke the
actor's navigation `walkClip`/root locomotion when notified. A load rejection
likewise requires an honestly identified stationary actor or unavailable model;
it must not select an arbitrary supported character.

`dispose` is idempotent and removes contact correction, finish listeners, every
cached action/binding, and root ownership. Remove actors and dispose their motions
before `ownedMotion.dispose()`. Library disposal also cleans any remaining
motions, then releases shared template geometries, materials, textures, and
skeleton resources once. Pending loads fail closed if the library was disposed.
The primary owner still handles clone skeleton cleanup and stale account loads.

## Evidence and verification

Native model/clip provenance, exact fingerprints, and the explicit seated/drinking
contact evidence limitation remain in `docs/cantina-owned-poses-v2.md` and
`assets/cantina/owned-poses-v2/manifest.json`. This bridge adds no asset or claimed
native interaction. `cantina-owned-motion-catalogue.js` factors its existing
contact correction into `createOwnedContactGuard`; its existing single-pose
session continues using the same placement, probe, correction, and stop guards.

Run:

```powershell
node --test tests/cantina-owned-motion.test.js tests/cantina-owned-motion-browser.test.js tests/cantina-owned-motion-runtime.test.js
```

The seven new deterministic tests cover per-account ownership/revocation, lazy
six-rig reuse, all selected byte hashes before parse, exact path identity, one
mixer/four actions, bounded delta, one-shot return, all six real exported skinned
sole contacts during blends under moving/translated parents, unsafe fallback,
root position preservation, duplicate binding prevention, pending disposal, and
listener/action/shared-resource cleanup. They decode the actual GLB hierarchy,
geometry, skin weights, and inverse bind matrices with a texture-free Node loader.
The existing seven tests include the original built-browser GLTFLoader playback
fixture. The primary owner retains final cached-account Cantina browser and
navigation verification; these tests do not establish production account identity
selection, visible placement, or full-body collision parity.
