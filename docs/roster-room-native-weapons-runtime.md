# Native roster weapon bridge

`roster-room/native-weapons-runtime.js` connects the additive source-backed constant blade family player (see [family coverage](roster-room-native-weapons-families.md)) to **existing original dynamic actor leases**. It does not acquire actors, run a renderer/RAF/animation mixer, select accounts, refresh rosters or call game/helper APIs. Main/view/provider remain owner integration points. The original v1 asset namespace is immutable; current source imports the additive `roster-room-native-weapons-families` prefix, including hash-pinned recovered Asajj/Seventh attachment support. The default lit display selects a present original on-clip as an app-authored roster policy; use `presentation: 'native-autoplay'` to retain the original default PPtr. Historical four-rig measurements below describe the first bridge, not full family or live ownership coverage.

```js
const weapons = createRosterNativeWeaponsRuntime({
  THREE,
  resolveAsset, fetcher, crypto,
  // Parent's verified ORIGINAL room/stage unit conversion. Do not supply
  // export-normalization outerScale or a universal human-height scale.
  unitsToWorldForLease: ({lease}) => lease.scaleContract.roomScale,
});
const effect = await weapons.prepareLease({lease, definition, signal});
if (effect.ready) {
  effect.setVisible(shown);
  effect.setPaused(paused);
  effect.setReducedMotion(reducedMotion);
  // Each EXISTING frame, after the original native actor animation update:
  effect.update(deltaSeconds, camera);
}
// Dispose the effect FIRST, then release the existing model lease.
effect.dispose();
lease.release();
// On final view destruction:
weapons.dispose();
```

Creation is synchronous and assets are lazy. `resolveAsset(path)` is the existing synchronous private/subpath asset resolver. `fetcher` defaults to fetch and receives GET asset URLs with an abort signal. `imageDecoder` can be injected for the owner's existing decode pipeline; the default uses createImageBitmap with no color conversion/premultiplication and the native texture orientation. The optional synchronous `effectsRootForLease({lease,definition,model})` defaults to `lease.object`. The generated corners are transformed into the effects root's actual parent space, so the actor's normalization/reflection/scale are not doubled.

## Exact identity and attachment

The bridge checks `lease.exact`, canonical definition equality, model hash, an original dynamic weighted-skin idle receipt, exact source-transform-ID binding, original matrix space and the pinned native idle catalogue hash. Static/baked or unsupported16 actors are unchanged and get an honest unavailable result. No namesake/static/fake bone attachment is attempted.

The source/audit bytes are SHA-guarded by their exported package constants. Native idle catalogue is pinned to `6488ee6e1c84dd23e3b3ee4975e1b7da1ef9bd835f33bb73ea64006eeb0adfae`; each per-model binding metadata file is guarded by that catalogue and the actor's source-cycle receipt, model/source-bundle/CAB identity, definition and original skin/pose variant receipts. Attachment candidates match **both** `nativeIdleNodeIndex` and the pinned `nativeBoneName`; the source transform ID comes from that exact metadata, not a bone-name guess. Ambiguous or absent ancestors return unavailable.

For every recovered source effect, the bridge finds the nearest actually exported source-ID ancestor and composes its current world matrix with the original omitted local chain and layer matrix. The parent retains its N*inverse(M), single reflection, native pose and outer scale. Only one private effects group is added; source meshes/materials/skin/pose/mixers are never changed. Duplicate preparation of the same lease returns the same handle, and an actor cannot get a second bridge group from another lease inside this runtime.

## Coverage and boundaries

There is no four-definition allowlist. Every exact audit-compatible dynamic actor is tried by model hash. The initial package contains complete effect source for Vader, Old Ben, Yoda and Jedi Knight Luke; the other90 of94 audited candidate models report `native-weapon-effect-family-source-not-recovered`. This is a source-delivery gap, not a CPU bit-parity gate or a human request to cap coverage. Later immutable source expansions use the same generic bridge. The94 audit candidates include nested/dual effect roots; unsupported/random/shape/trail/native shader branches remain separately typed by the actual factory. A multi-effect actor can return `complete:false` with each effect's specific availability rather than silently claiming both blades work.

The working branch is original-texture/program/parameter **source-derived constant particles**, not original CPU vertex/trail/full-controller parity. See `docs/roster-room-native-weapons.md`. No native blade is replaced by an arbitrary cylinder, color, offset or another character model.

`effect.diagnostics()` returns per-effect source attachment IDs, player diagnostics and `currentWorldGlowBounds`. These are weapon FX bounds, separate from body/anatomical height. The player also supplies a conservative rendered-glow radius in original source/world units. The parent must incorporate these in layout/swept reservations and retain weapons; this bridge does not change spacing itself. Unsupported TronTrail geometry is not silently treated as rendered or certified.

## Cache and lifecycle

Verified raw metadata input bytes are bounded to16MiB by default and decoded original textures to8MiB; both limits are configurable. Idle metadata is reference-counted and unused entries can be evicted. Textures are SHA-keyed and share one native texture across all eight four-rig glow layers. The decode dimensions match the source metadata. Cached input bytes are accounting units, not a claimed measurement of total JavaScript heap.

The fetch semaphore defaults to2 with backpressure (explicit maximum4). Requests coalesce; one caller abort does not abort a shared asset needed by another actor. Actor/root aborts, generation disposal and late decode completion cannot attach an obsolete group. No retry, account state, polling, animation timer or renderer is introduced. Each handle has `update`, `setPaused`, `setVisible`, `setReducedMotion`, `diagnostics`, and idempotent `dispose`; the runtime has `prepareLease`, `diagnostics`, `dispose`. Dispose the bridge handle before its provider lease. Runtime disposal cancels all pending preparation, frees its original textures/images and verified byte caches, and leaves source actor resources untouched.

## Verification

```
node --test tests/roster-room-native-weapons-runtime.test.js
node --test tests/roster-room-native-weapons-runtime.browser.test.js
```

Seven deterministic tests cover all94 audit attempts, exact four-model dynamic attachments, stale/wrong identities, static rejection, missing/duplicate source IDs, shared caching, per-actor controls, hash corruption, tiny budgets, delayed shared decoding, independent actor abort and full runtime cancellation. Synthetic unit actors are explicitly routing fixtures, not native skin proof.

The separate actual browser test uses the current original model/weighted-skin/native-idle provider and original source assets. It mounts the bridge **under each real actor root**, renders13,369 added blade pixels, follows native idle/camera changes, pauses and reduces motion, then restores each actor's original child count. Eight asset GETs serve the four-rig case; one original texture has eight refs. Runtime verified input bytes are2,634,834 and texture accounting284,907 bytes in that fixture. Cleanup returns all bridge/cache bytes and geometry to0; the renderer's pre-existing shared DFG LUT remains until renderer teardown. Zero browser errors or game/helper/external requests. Actual source/module hashes are frozen for the proof.

Evidence is under `work/roster-room-native-weapons-runtime/browser/`: `01-bridge-blades.png`, `02-bridge-native-idles.png`, `03-bridge-camera.png`, `proof.json`. The browser test explicitly skips if the real local native GLBs are absent; it does not substitute mannequins or use account refreshes. Primary full-app mounting, current owned collection coverage, world conversion and weapon-aware layout remain owner work. No deployment occurs here.
