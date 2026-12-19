# Original weighted social actor provider

`cantina-social-actor-provider.js` creates dynamic, unbaked exact AHSOKATANO and
VADER rigs for the immutable `cantina-owned-interactions` standing-role player.
It restores the original weighted bind before native role matrices are applied.
It supplies no routing, pairing schedule, room conversion guess, automatic
animation tick, game request or account refresh. Main integration remains with
the scene owner.

## Admission and loader

```js
import {createCantinaSocialActorProvider} from './cantina-social-actor-provider.js';
import {createStandingPairPlayer} from './assets/cantina-owned-interactions/player.js';

const provider = await createCantinaSocialActorProvider({
  manifest: existingPublishedCharacterManifest,
  baseURL: existingCharacterManifestURL,
  loader: existingGLTFLoader,       // Optional; original bytes are checked first.
  prepareAvatarRender,             // Optional material/render preparation only.
  maxActors: 8,                    // Explicit range 1–16; only two source models.
  // Optional already-held exact bytes avoid duplicate static metadata GETs:
  sourceCatalogueBytes,
  interactionCatalogueBytes,
});

const actor = await provider.acquire({
  id: globallyUniqueSceneActorId,
  definition: 'AHSOKATANO',         // Exactly AHSOKATANO or VADER.
  modelKey: 'ahsoka',              // Optional identity assertion, never an alias.
  ownership: {
    source: 'confirmed-snapshot', confirmed: true,
    accountKey, revision, instanceId,
    definition: 'AHSOKATANO', type: 1,
  },
}, {
  signal: accountSceneLifecycleSignal,
  generation,
  isCurrent: ({generation, ownership}) => ownerStillConfirmsThisInstance(generation, ownership),
  stageBasis: {
    verified: true, id: verifiedNativeUnitStageId, sourceRef: verifiedRoomEvidence,
    nativeToStageMatrix: originalActorUnitsToStageMatrix,
  },
  placement: explicitWorldPlacementMatrix,
  motionAuthority: existingExclusiveActorMotionGate,
});
```

`supports(definition)` reports source capability only. It establishes neither
ownership nor placement safety. An actual nonzero native instance ID, exact
definition, character type and matching current account generation are required.
Shards, portraits, borrowed/loaned/preview/NPC units and other variants cannot
establish ownership. Inputs are copied into a small immutable ownership record;
no account envelope or credentials are accepted or persisted. Actor IDs are
unique across both pending and live acquisitions.

Default static bases are siblings of the supplied same-origin character-model
manifest: assets/roster-room-source-evidence/ and assets/cantina-owned-interactions/.
They can be explicitly supplied under the same protected origin. The loader
refuses API/query/credential/cross-origin URLs, traversal and external GLB buffers
or textures. The pinned catalogue validates exact model/Avatar/source-bundle/
original-skin/own-controller relationships. Model bytes and all receipts/matrix
buffers are SHA256 checked. The original two model hashes are required; newer
same-character rigs or corrected replacement packages need separate proof.

Exact source Transform IDs, full paths and GLTF node indices are validated
against the original reference hierarchy. Original own-Avatar weighted skin and
prior own-controller pose are restored through the existing proved helper.
Duplicate sword mesh names do not select pose targets. Subsequent social frames
must exactly match the pinned library's Float32 frame, source time, index, clip
hash, matrix-space identity and Transform-ID order. No JS quaternion
normalization, TRS interpolation, root-height fit or borrowed generic rig is used.

Renderer preparation may adjust materials/settings, including asynchronous
preparation, but cannot replace the scene, alter source transforms, geometry,
weighted positions/weights/indices or original inverse binds. Bind-space normals
are recomputed once from the restored original triangles for dynamic shading;
native encoded-normal parity is not claimed. Original UVs/materials/textures and
all held parts remain. Dynamic meshes disable frustum culling; caller admission
and the full swept bounds provide the small actor budget instead of stale
reference-pose culling boxes.

## Units, returned actor and reservations

The returned actor contains the exact identity fields consumed by
`createStandingPairPlayer`, plus `root`/`object`, `adapter`, `originalSkinVerified`,
`priorPose`, `originalSkinAudit`, `unitContract`, `outerScale`, `capability`, `currentFrame`,
`valid()`, `headAnchor()`, `measure()`, `sweptWorldBounds()` and `release()`.

Its transform chain is `placement * nativeToStage * modelToNative * originalRig`.
The unchanged exporter normalization remains inside the rig. `modelToNative`
comes from the pinned original unit-basis receipt; it is applied exactly once.
No universal human height, Classic/Modern multiplier or floor offset is inferred.
The caller supplies a level, positive uniform stage/placement and mounts the
world-placed root under an identity host. Additional parent scale must be included
in the explicit world contract rather than silently applied twice. A changed or
tilted/reflected parent revokes a running pose lease.

`capability.sweptBounds` is the union of the complete original role idle/gesture
body and weapon envelopes in source-native RH authoring units. `outerScale`
converts distances; time remains unchanged. `sweptWorldBounds()` transforms all
eight corners through the current world placement and explicitly returns
`reservationConfirmed:false`. It does not choose a guessed radius, partner
spacing, table/cup contact point or safe navigation spot. The caller still must
reserve both complete sweeps and maintain that reservation.

`headAnchor({world:true})` evaluates the current weighted source head-region
probes, excludes props and follows the actual hierarchy, including moving
parents. `world:false` returns original native-unit coordinates. `measure()`
exposes per-renderer native bounds and foot-dominant source Y;
`measure({feetOnly:true})` avoids full-geometry diagnostics. These helpers do not
shift an actor or solve contact. Released/stale actors reject anchor/measurement
reads so an old account cannot retain an apparently current caption.

The original role motions include negative foot Y: Ahsoka interaction reaches
about -0.010620 and Vader about -0.031501 source units. Those overlaps are retained
exactly, as are held objects. `zeroPenetrationCertified:false` remains explicit.
A scene requiring no sole overlap must decline the capability; it must not add
a floor lift or report a new native contact certificate.

## Exclusive pose lease

The injected parent motion gate must atomically pause/exclude every existing
native mixer, navigation/fidget player and other pose owner. Its
`acquire({actorId,owner,identity,generation,restoreRequired:true})` returns:

```js
{
  exclusive: true,
  mixersPaused: true,
  valid: () => thisGateStillOwnsTheExactActor,
  restore: reason => restoreSavedMixerTimesActionsAndMotionMode(reason),
  release: () => releaseThisOwnershipToken(),
}
```

These are caller assertions backed by its existing motion gate. The provider
creates zero mixers and cannot suspend an unrelated mixer it was never given.
If the scene cannot provide this authority, acquisition rejects. The provider
independently snapshots every local native TRS/matrix and auto-update flag.
Its player adapter then implements `acquire/apply/restore/release` exactly as the
immutable standing-role player requires. Frame failure automatically restores
and releases; external restore failure still releases ownership. Reentry,
generation change, abort, walking conflict and teardown cannot retain a pose
lease. Native node/source/geometry identity and fixed world placement are checked
while the lease is active. Moving actors must cancel the social player before
another owner changes placement.

```js
const pair = createStandingPairPlayer(provider.library, {
  eligible: actor => actor.valid() && parentOwnedStationaryEligibility(actor),
  reserve: footprints => reserveActualPlacedSweptEnvelopes(footprints),
});
pair.begin([ahsokaActor, vaderActor], {
  signal: pairLifecycleSignal,
  reducedMotion,
  outerScales: [ahsokaActor.outerScale, vaderActor.outerScale],
});
pair.update(dt); // Existing scene tick only; no internal timer/RAF/poll.
pair.cancel('walk-or-account-change');
pair.dispose();
ahsokaActor.release(); vaderActor.release();
provider.dispose();
```

Reduced motion holds the original role idle at source zero. The local player
policy is idle/full gesture/idle with hard phase boundaries, not native Animator
transition blending or a shared native conversation FSM. Fingers remain the
documented original native defaults. Native hand-to-partner, table/board/drinking
contact, controller transitions and full Animator parity remain unclaimed.

## Resources and validation

At most two exact templates/pending parses exist; simultaneous requests for one
model share the same promise. Actor count includes pending admissions. Actors
share immutable restored geometry/materials/textures and clone only their own
source skeleton/hierarchy. Release restores a live lease and disposes only that
actor's skeleton resources. Provider disposal releases actors, aborts pending
loads and finally disposes owned cached GPU resources once; a late parse is
disposed before it can become ready. Dispose players before their actors and
provider. All cleanup is idempotent, and source packages remain read-only.

```text
node --test --test-concurrency=1 tests/cantina-social-actor-provider.test.js tests/cantina-owned-interactions-player.test.js
node tools/check_cantina_social_actors.mjs
```

Node verification uses both actual byte-checked GLBs with texture-only parsing
removed after identity verification. It checks all 28 independent original
source geometry-bound frames and every one of the 2,886 original foot frames,
strict frame substitution, ownership, generations, abort/error/disposal,
competing mixers, shared resource release and exact prior pose restoration.
The separate browser fixture uses the complete textured dynamic GLBs, eight
captures, a full gesture cycle, pause/walk/abort/reduced-motion checks and final
teardown. Geometry is not baked for that browser demonstration.

Evidence is under ignored work/cantina-social-actor-provider/:
node-report.json, foot-report.json, browser-report.json, original-role-idles.png,
gesture-1.png through gesture-6.png and restored-original-own-idles.png.
The fixture explicitly mocks membership and never claims current game ownership.
Only local static GETs are allowed; no account status, RPC, spending, refresh,
helper restart or production scheduling is performed. This completes the isolated
adapter handoff, not its main-scene integration or all-character social support.


Final local result: 14 focused Node checks pass (9 adapter / 5 immutable player).
All 28 independent original-native geometry references differ by at most
7.267270413224836e-8 source units. Every one of 2,886 foot frames preserves the
source extrema. The actual textured browser passes 14 reference-bound checks
within 6.050593448492236e-8, produces 8 captures and 17 local static GETs, and ends
with zero templates/actors/loading/mixers/reservations. Both parent motion gates
restore/release 10 times each with no retained owner. No page/console/request
failure, external request, API call or non-GET occurs. The source captures and
reports remain ignored local QA artifacts; only the four adapter/test/tool/doc
paths are part of this integration milestone.
