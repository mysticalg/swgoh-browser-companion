# Separate 3D Roster Room

This milestone supplies an isolated functional3D scene, confirmed-scope
projection, measured school-photo layout, bounded lease controller and a general
exact native model/pose admission pipeline. It does not edit the Cantina,
account feed, navigation, shared provider, hosting or selector. Primary wiring
and full live roster coverage are still outstanding.

**Current evidence distinction:** all351 character model/idle records exist in
the held published package. The real fixture renders exact native Vader and Han
home poses. In its realistic230-character union,228 remain pending because that
fixture supplies model-specific native unit-basis evidence for only those two.
Those models are not described as missing or universally broken. This is not
completion of all230/351 native characters in the final integrated scene.

## Integration API

```js
import {createRosterRoom} from './roster-room/index.js';

const room = createRosterRoom({
  host: emptyDedicatedViewportHost,
  catalogue: existingNativeRosterCatalogue,
  modelProvider: existingOrAdaptedExactNativeProvider,
  privacy: existingPrivacyPreference,
  maxConcurrent: 2,
  maxResident: 48,
  maxCache: 8,
  maxLabels: 24,
  onState: state => updateExistingViewStatus(state),
});

await room.show({frames, scope:{mode:'single', accounts:[allyCode]}});
await room.update({frames, scope:{mode:'union', accounts:selectedAccountCodes}});
await room.update({privacy:true});
room.hide();                 // Cancel generation; no background rendering.
await room.show();           // Reenter held scope through bounded cache/queue.
await room.whenSettled();    // Queue settled; unsupported/budget rows stay pending.
room.focus(exactDefinition); // Focus a rendered actual character.
room.retryPending();         // Local asset availability only, not account refresh.
const state = room.getState();
room.destroy();              // Idempotent; releases own leases/UI/GPU/observers.
```

The host must be empty and exclusively owned. The module creates its own open
Shadow DOM, renderer, OrbitControls, camera and authored photo stage. Its UI
inherits `--game-ui-font` / `--game-ui-heading-font`; it does not change global
styles. Primary owns the discoverable view selector/mount and must hide the
Cantina's active rendering while this separate view is shown.

`update`/`show` resolve after scope projection and scheduling, not after every
asset loads. `whenSettled` is useful for tests, not a request to block UI on all
351 assets. The module performs no RPC, account switch, poll, refresh, spending,
session write or persistence. The only optional network work belongs to the
injected static model provider.

## Confirmed roster and exact identity

Each input frame is `{source:'confirmed-snapshot',confirmed:true,profile}` using
the already-held full own-account profile: allyCode, snapshotRevision, syncedAt,
rosterCount and roster rows with true instanceId, exact native base definition
and optional full definitionId. Complete cached self snapshots may be viewed;
they are not relabeled as a fresh game read. Partial, opponent, missing-instance
or ambiguous duplicate rosters cannot establish a complete account scope.

Single mode requires one explicit account. Union mode intersects only the
explicit selected subset/all-alts account codes. No global selected account,
portrait, substring or model-supported character is substituted. Entries merge
only by exact native base definition; distinct real variants remain distinct
even when their displayed names or rigs match. Each entry contains a distinct
owner/instance record per account and an ownershipCount. Shards, inventory
balances, loaned/borrowed/preview/temporary/NPC rows and ships do not create owned
character bodies. Missing native unit types are diagnosed, not invented.

The native enum is verified in held
`../../work/analysis/bonus-decomp/DiffableCs/ProtoOutput/Protos/ForceAlignment.cs`:
NEUTRAL1, LIGHT2, DARK3. Light occupies the left stage; Dark the right; verified
Neutral and explicitly unknown alignment share the center. Alignment is not
inferred from names, weapons, factions or portraits. Unknown is not labeled as
verified Neutral.

`counts.total` is unique confirmed owned characters; `ownerships` sums distinct
per-account ownership. Confirmed/requested account counts and completeScope
prevent an unavailable alt from silently reducing an apparent full union. Every
projected entry has a rendered or explicit queued/loading/pending disposition.
No identity is dropped to make a total match the render budget. Privacy removes
account names/codes from displayed text, titles and diagnostics. No source
account data is persisted; destroy clears held input and scope references.

The original primary cached feed lacked instance IDs. The primary subsequently
supplied its final idle public capture with eight accounts and857 actual native
instance IDs. Its exact projection contains214 unique type1 characters and770
character ownerships;87 ship rows are excluded. All eight accounts are confirmed,
with no unclassified/ambiguous identity diagnostics. Tests can use that explicit
capture without exposing or inventing identities. Main feed/view integration
remains with the primary; zero-ID snapshots still remain not-ready.

## Model-provider lease contract

`provider.supports(definition)` is an optional synchronous local lookup returning
true or `{reason}`. `provider.acquire(entry,{signal,generation})` asynchronously
returns a lease or `{pending:true,reason}`. No extra game request is authorized.
The lease supplies:

```js
{
  definition, exact:true, modelSha256,
  object,                         // Exclusive unattached Object3D clone.
  sourceValidated:true,
  scaleContract,                  // Constructed cantina-native-scale contract.
  anatomy:{verified:true,modelSha256,space:'export-local',
    soleY,soleToHead,headAnchor:[x,y,z],sourceRef},
  radius, radiusSpace:'export-local', // Measured body+weapon+prop static envelope.
  pose:{verified:true,source:'native-home' /* or native-standing */,
    name,sha256,baked:true},
  facing:{verified:true,yaw,sourceRef},
  release(),                      // Owner refcounts shared GPU/template resources.
}
```

The scene requires the exact native identity, original source pose, native scale
contract, semantic anatomy and an inclusive measured footprint. It will not
render a generic mesh, bind-pose fallback, wrong rig or wrong supported character
on admission failure. `object` is already baked/frozen in the export-normalized
template space. Only the separate positiveK wrapper is applied. Soles ground to
the authored stage using measured anatomical soleY; there is no universal1.75
height or arbitrary lift. No skeleton is driven by this view after baking.

Leases must be account-neutral character assets, not contain user-specific
decorations. Scope metadata updates can reuse the same exact character across
accounts. If a primary variant/provider selection changes source bytes, bump
`provider.revision`; the view invalidates old leases/cache instead of reusing an
old model for that base. Unchanged roster identities update metadata without
aborting loads or resetting the user's camera on each status publication.

## General original-record validation pipeline

`createNativeRosterModelProvider` is an optional adapter for the existing
complete published package. It consumes caller-held `catalogue`, exact
`assets/cantina/roster-models.json` bindings,351-row published manifest and
manifest baseURL. It is not a hardcoded two-character renderer.

```js
const provider = createNativeRosterModelProvider({
  catalogue, bindings, manifest, baseURL: manifestURL,
  provenance: verifiedOriginalExporterProvenance,
  referenceFor: async context => modelScopedNativeUnitBasis(context),
  semanticFor: context => optionalExactNonstandardBodyProbes(context),
  poseSnapshotFor: async context => optionalMatchingNativePoseSnapshot(context),
  records: optionalExactPackageOrVariantOverrides,
  maxTemplates: 8,
});
```

The original exporter was inspected read-only. `export_native_idles.py` loads
each exact `char_<key>_pre`, prefers its own native unit Animator, applies that
controller's native overrides and passes that Animator's own Avatar. It does
**not** supply the borrowed `sourceAvatar` used by the bad barpatron walk
retarget. Names such as Hondo's Hunter-named referenced idle cannot by themselves
prove a mismatch; shared native controller clips are allowed when actual source
bindings agree.

The held original sidecars include133 direct-bone and218 own-Avatar humanoid
outputs. Neither category is blanket rejected. The same deterministic pipeline
admits a supplied record when its actual proofs pass:

1. Exact native UnitDef→model key and fingerprinted manifest filenames; no
   portrait alias or substring substitution.
2. SHA256 of model and original idle bytes before parsing; only same-origin
   static GLB/JSON paths under character-models/assets. API, credential/query,
   cross-origin and unverified external GLB resource URLs are refused.
3. Native GLB header/asset sourceBundle, exact actor normalization root and
   original source scale/handedness.
4. Original-own-Animator/Avatar producer provenance and strict bone/channel
   binding for every track. Missing nodes, duplicates, malformed quaternions,
   borrowed retargets and actor-root scale replacement fail precisely.
5. Optional independently supplied native pose snapshots must match model+pose
   hashes, time0 and every animated channel. Missing channels or differing local
   values fail; an empty `verified:true` snapshot is not accepted as proof.
6. Actual posed, skinned native vertices are evaluated once. Sole/head skin
   semantics/probes exclude weapon/effect renderer conventions from anatomical
   height; all visible source parts remain included in the static radius.
7. The actual per-model native unit-basis reference constructsK through
   `cantina-native-scale.js`. There is no all-humans/Yoda/droid override.
8. Posed static meshes are baked with native UV/materials and recomputed normals;
   source skeletons/mixers are released. Templates/refcounts are bounded.

`referenceFor` must return the exact model-scoped reference required by
`cantina-native-scale.js`: verified/unitBasisVerified, forDefinition,
forModelSha256, native actor transform/ID, actual room transform and sourceRef.
This is real source metadata, not a manual per-character visual approval flag.
The adapter can process all351 original records without changing its code when
their native references/probe metadata are supplied. It refuses absent evidence
before loading that model instead of guessing human proportions.

### Source-package contract for automatic admission

An exporter can write one common-basis receipt plus a model table under the
separately owned source-evidence package. The provider does not require a
handwritten approval for each character. When a source traversal proves that
many prefabs share the same native unit basis, derive their model-scoped rows
automatically from that common receipt and the exact manifest hashes. Do not
infer the shared basis from species, rendered height or a matching idle name.

`referenceFor({definition, modelKey, modelSha256, record})` returns this exact
consumed shape, or `null` for a genuinely absent reference:

```js
{
  verified: true,                  // Produced by the source-evidence validation.
  unitBasisVerified: true,
  forDefinition: definition,        // Exact native base UnitDef, not display name.
  forModelSha256: modelSha256,      // All 64 lowercase SHA256 hex characters.
  nativeActorId: sourceActorId,     // Native reference prefab/path ID.
  nativeActorMatrix: actorLocalMatrix16,
  roomMatrix: roomToSceneMatrix16,
  sourceRef: sourceReceiptPathAndRecord,
}
```

Matrices are finite column-major affine arrays, without shear or reflection,
with positive uniform scale. `nativeActorMatrix` is the reference actor's
**local transform before the room transform**, not its already-scaled world
matrix. `roomMatrix` contains the room-to-scene conversion exactly once.
`nativeActorScale` and `roomScale` are accepted instead of their matrices when
the source receipt explicitly measures those scalars; if both forms are given
they must agree. The accepted fixture's measured factors are
`2.752976417541504` and `0.72`, respectively. These values apply to another
model only after the original source/export chain proves the common unit
basis. The loader obtains each model's own signed export-root scale `S` from
its hash-verified GLB and computes `K = actorScale * roomScale / abs(S.y)`.
Source-relative proportions remain intact, including shorter species.

Retain these supporting fields in the source package, even though the adapter
returns only the fields above: exact definition/model key/model SHA, original
prefab and transform path IDs, original native root/local matrix, exported
normalization-node name and signed scale, source bundle/cache revision and
hash, exporter/converter hashes, measured reference actor/room paths and
matrices, and the evidence tying the original model units to the common basis.
Different original model/export revisions need distinct rows. A stale hash
must not inherit an older model's reference.

`poseSnapshotFor({entry, record, data})` optionally returns an independently
captured original native local pose. Its shape is
`{verified:true, modelSha256, poseSha256, time:0, bones:[...]}`. Every animated
bone/channel must have one exact-name row with the appropriate `position`,
`quaternion` and/or `scale` arrays. Values are native local transforms at time0,
before the outer presentation scale; quaternion order is `[x,y,z,w]`.
Optional `angularTolerance` and `positionTolerance` are finite, nonnegative and
at most `0.001` (defaults `0.0001` radians and `0.00001` local units). Empty,
partial, duplicate or differently fingerprinted snapshots fail admission.
This receipt can be generated for all original Animator/own-Avatar records in
one bounded exporter pass; it is not a per-model visual approval process.

For droids/creatures or ambiguous body structures, `semanticFor` can supply
verified role, actual soleVertices/headVertices sets or exact native bone-name
patterns per mesh. Missing soles/head remains
`native-anatomical-sole-or-head-probes-unavailable`; render bounds do not become
an anatomical height. General producer provenance/byte identity does not certify
every live Animator/IK state; this view freezes a source idle and does not claim
full game animation parity.

`assets/roster-room/original-source-evidence.json` records the inspected source
hashes, whole-package counts and the two fixture references. Existing original
GLBs/poses are reused byte for byte; none are copied/repackaged into these new
paths. Fixture Han deliberately uses the exact corrected owned-poses-v2 package,
whose hash differs from the legacy published Han export; that override is
explicit and still binds HANSOLO, never another character.

## Layout, camera and budgets

The authored stage is separate from Cantina navigation. Each alignment group
sorts measured world anatomical height ascending, with exact definition as a
deterministic tie. Shortest go in front, tallest behind. Row/column spacing uses
the inclusive static-pose radius, and low authored risers separate rows. Props
never determine anatomical height. Source native species proportions are
retained through each model's own scale conversion.

The camera fits actual posed render bounds plus the stage. Native models face
the known converted source-forward direction. Orbit/zoom, per-character focus
and Frame all provide inspection. Readable nearby labels are budgeted; the
bounded local coverage drawer identifies every entry, including non-labeled or
pending ones. No clipped root page, account action or additional poll is used.

Defaults are two concurrent loads,48 resident exact models, eight unused cached
leases and24 projected labels. All remaining characters remain explicitly
pending, including `render-budget` when appropriate. A provider with validated
larger-roster performance may raise the resident limit up to1024; this is not
automatic unbounded eager loading. Unsupported/proof-pending entries do not
block later admissible ones.

All source poses are baked: active animation mixers are0. Rendering occurs only
on load/layout, resize or camera/selection input, not a perpetual hidden loop.
Geometry frustum culling remains active. Optional `lease.lods` supports up to
three provider-verified native/derived geometry levels, with identical exact
definition, sourceModelSha256 and poseSha256, baked objects, provenance and
increasing distanceInHeights. The view uses Three LOD at measured world-height
distances. It does not generate proxy characters or call an unrelated rig a
LOD. The real fixture uses original level0; no additional safe native LOD
packages have been supplied or claimed complete.

Generation switches abort pending loads. A provider ignoring abort still counts
against the global load cap until it settles; its stale result is released and
never mounted. Hide stops frames, detaches visible models into bounded cache and
releases excess leases. Destroy releases all owned leases, source references,
stage GPU resources, controls, listeners, observers and rendering context. It
does not dispose a shared primary provider. The creator owns that provider's
final destroy after all other views have released it.

## Verification and exact remaining inputs

```sh
node --test tests/roster-room-model.test.js tests/roster-room-provider.test.js tests/roster-room-browser.test.js
```

An optional real cached check requires explicitly setting
`ROSTER_ROOM_CACHED_STATUS` to the authorized `handoff-final-idle-status.json`.
There is no automatic private-directory scan. Only whitelisted public roster
fields enter the isolated browser; credential/access files are never read.

20 tests pass. The isolated browser fixture is built under ignored
`work/roster-room/build` and served on an ephemeral loopback preview server; it
does not start/stop or query the running companion. A dev watcher was avoided
because watching the large shared extraction workspace stalled startup.

The actual browser evidence is `work/roster-room/browser-report.json` and:

- `native-union-1280.png`: exact native Han/Vader home poses and correct native
  scale in Light/Dark groups, Neutral center, explicit total/rendered/pending.
- `native-230-scope-980.png`:230-base union with290 per-account ownerships;
  source IDs are clearly synthetic fixture IDs, not invented live history.
- `native-230-scope-mobile.png`: adapted390px view with no outer overflow.
- `actual-eight-account-union-1280.png`: when the explicit cached input is
  supplied, the real eight-account214-character union with privacy enabled.
  This scope admitsVADER from the supplied references;HANSOLO is not owned in
  this captured scope. The other213 characters have present source assets but
  remain pending their model-specific native unit-basis references.

The measured real fixture uses11 draw calls and13,439 triangles for its two
original characters/stage. The230-entry union/count/settling pass took88ms in
the recorded first run; subsequent report timings may vary. No API/external
requests, page errors, failed source requests or active mixer budget occurred.
Single-account switching, privacy, zero-instance refusal, unchanged-generation
updates, hide/reentry and complete provider teardown are checked. Synthetic
resource tests additionally verify230 entries with three admitted mock leases
and227 explicit budget-pending entries; that is not230 actual rendered models.

Primary still needs to supply:

1. Wire the matching captured native instances already supplied by the primary
   into the actual view feed; older missing/zero-ID snapshots stay not-ready.
2. Model-specific native actor/prefab unit-basis references for the rest of the
   original catalogue; the fixture's228 pending entries have present assets but
   no supplied matching reference. Do not relabel this as missing models or
   require subjective manual approval for every valid original idle.
3. Native semantic/contact probes for any nonstandard bodies where automatic
   source bone/mesh semantics are insufficient, and optional independent pose
   snapshots/native LOD receipts where available.
4. Discoverable mount/view selector, shared provider/variant wiring and a served
   local check with actual account rosters once the safe identity hook is loaded.

Until those inputs and full-coverage scene checks are supplied, report this as a
functional integration-ready milestone with explicit coverage gaps, not the
complete all-collected Roster Room request. Nothing was deployed or published.
