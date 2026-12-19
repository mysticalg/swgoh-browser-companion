# Separate 3D Roster Room

This module supplies a separate 3D collection scene, strict confirmed ownership
projection, measured school-photo rows and a bounded original-source provider.
The current real eight-account capture contains **214 unique characters / 770
ownerships**: **all 214 render in original source poses with zero pending**. Captain Rex
retains a clearly disclosed captured static helmet; dynamic restoration of that
part is not claimed. All 351 published models now have matching
native unit-basis receipts. Missing scale evidence is no longer the reason for
pending collection members. Primary still owns the actual app mount/feed/view
selector; the isolated full-collection render is not a claim that mount is live.

Use createRosterRoomSourceProvider for the current source package. The earlier
two-character compatibility fixture remains a regression check, not the final
coverage result. Native species dimensions are restored in a deliberately
authored native-unit photo stage, separate from Classic/Modern Cantina units.

## Integration API

```js
import {createRosterRoom} from './roster-room/index.js';

const room = createRosterRoom({
  host: emptyDedicatedViewportHost,
  catalogue: existingNativeRosterCatalogue,
  modelProvider: existingOrAdaptedExactNativeProvider,
  privacy: existingPrivacyPreference,
  maxConcurrent: 2,
  maxResident: 512,
  maxCache: 8,
  maxLabels: 24,
  onState: state => updateExistingViewStatus(state),
  onPrivacyChange: value => requestGlobalPrivacyMode(value), // Optional owner.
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
styles. With optional onPrivacyChange(value), the local Privacy button requests
the global owner change and retains its confirmed value until room.update({privacy})
acknowledges it. Without this callback the isolated view keeps its standalone
local toggle. This prevents a Shadow DOM setting from contradicting global
privacy. Primary owns the discoverable view selector/mount and must hide the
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

## Current original-source provider

    import {
      createRosterRoom, createRosterRoomSourceProvider,
    } from './roster-room/index.js';

    const provider = await createRosterRoomSourceProvider({
      catalogue, bindings, manifest,
      baseURL: publishedCharacterManifestURL,
      // Optional if these static assets live at another same-origin prefix:
      evidenceBaseURL: originalRosterSourcePackageURL,
      maxTemplates: 8,
      maxBytes: 512 * 1024 * 1024,
      maxTextureSize: 256,
    });
    const room = createRosterRoom({host, catalogue, modelProvider: provider});
    await room.show({frames, scope, privacy: true});
    await room.whenSettled();

The transferred artifact is pinned at SHA256
`afe9e912b5caebbc502b676ef88dba54086f78379b6cbbcf2d69cbe12de8d9bd`
and 44,922,880 bytes. All archive members were checked for ownership, traversal,
links/devices, bounds and pre-existing-file collisions before extraction. Only
new source-evidence assets and matching tools/tests/docs/work were imported;
no archive provider or root application replaced active code. The source
catalogue is separately pinned at
`c7f9ea4ed5ed319060a8465d3cfd3eb75f8dea3f84382470d545c448a99e87d0`.
A package-local .gitattributes rule preserves exact source-package bytes.

The provider fetches that one static catalogue and lazily requests only admitted
model/idle/source-pose records. All source model and pose receipt bytes are
SHA256 checked. Original own-Animator/Avatar/controller and clip fingerprints
are preserved; they are not synthesized from legacy cache track names.
Missing own origin, sample or generic binding proof stays pending. No subjective
per-model approval flags or replacement characters exist.

The authored stage explicitly uses **one original Unity character-prefab
unit per stage unit**, Y up. These are authoring units, not proven SI metres or
an original Modern/Classic room transform. The original reference root scale
is 1 for 350 models and about 1.15 for Malak. The loader preserves the exact
signed inner normalization root and applies only
`K = originalActorScale / abs(exportRootScale.y)` outside it. Each character's
original species dimensions remain distinct; no 1.75-height human fit or
Classic NPC multiplier is applied. The source package's full reversal matrix
is retained for evidence; it is not applied a second time on top of K.

The legacy exporter baked reference-skinned vertices and replaced inverse binds.
Applying new bone poses to those weighted vertices can deform the character.
For each source-proven original skinned vertex this adapter reconstructs

    raw = inverse(sum(weight * referenceActorBone * originalBind))
          * inverse(exportNormalization) * exportedPosition

then restores the original binds in export coordinates before applying the
source-evaluated own pose. Weighted matrix inversion is per vertex, not a
single-bone approximation. Rigid original MeshRenderer attachments retain their
inverse-reference bind only after proving every vertex is exactly 100% one
matching native node; this affine special case is deformation-equivalent.
No arbitrary joint angles, floor offsets or borrowed Humanoid Avatar are used.
All source geometry is then baked once; source skeletons/mixers are released.

Exact source paths are preferred over duplicate leaf names. The Humanoid body
may additionally select the unique positive-weight anatomical subtree proved
by source renderer semantics; unresolved ambiguous bindings still reject.
Source-evaluated bones with no exported weighted descendants are recorded as
unexported, not silently applied to another similarly named joint. Native body
poses retain their documented default-finger / single-state qualification;
full Animator, finger, blend, graph and loop parity is not claimed.

A source-proven pose can be at any recorded nonnegative clip time within its
pinned clip. The provider retains pose.time/source receipt; it never extrapolates
an unsupported zero sample. Base records use zero; the overlay below also supplies two proved nonzero endpoints.
The final native-matrix overlay below supplies original hierarchy-conversion
proof for its exact 15 records. Other non-unit/Euler/ambiguous-path records are
not silently admitted or normalized without matching original source proof.

Source semantic vertex indices exclude weapons, FX, cape/cloak/backpack and
attached companion props from anatomical measurements. The selected posed
geometry supplies sole-to-head height; twelve unusual source rigs use explicitly
labelled body-only support/top-envelope probes instead of invented bones. The
provider retains soleMethod/headMethod in pose receipts and audit output. All
visible parts still contribute to collision/spacing radius. Feet are grounded
on the authored stage using measured posed probes, not a universal lift.

For the overview, native texture images larger than 256px are resampled at
runtime with preserved material/color-space/sampler semantics. This is a
source-derived overview texture level, not a newly discovered native LOD or
new art. Original encoded GLB/texture bytes remain unchanged on disk; obsolete
decoded source images close after replacement. Callers may choose another
explicit bounded texture size. Estimated retained memory counts geometry CPU
and GPU buffers, decoded RGBA and texture mip allocation; it is not total
browser-process memory or transient parser/evidence overhead. A 512 MiB
retained-data budget produces an explicit reason if exhausted; it did not cap
any member of the tested real collection.

sourceSummary, sourceReceipt(scope), poseAudit() and diagnostics() expose
account-free fingerprints, pose times, original-skin round-trip errors,
qualification/probe methods, resource bounds and retained-byte estimates.
Destroy the provider only after all room/shared leases have been released.

## 43-case exact source-pose overlay

The default source provider now loads the immutable roster-room-pose-gaps
catalogue and its 43 pose receipts. The base 4958 source package is unchanged.
Production initialization reads only same-origin static asset paths:

- assets/roster-room-source-evidence/catalogue.json
- assets/roster-room-pose-gaps/catalogue.json
- assets/roster-room-pose-gaps/source/primary-input-scope.json

The last file is the exact 207633-byte original source-only input, including
its CRLF bytes, SHA256 91b6df75937cbdd6d13ea4e54c719fd7de65ddba9f6c85e8555aa7a66b17b9da.
Its package-local attributes preserve bytes. No work/ path is requested by the
runtime. The overlay catalogue SHA is
5cbef08c8aff04a27dc0fa26e238010d0f203a38dd09669a47c860e999f99a2d.
For explicit base-regression/tooling use only, poseOverlay:false retains the
previous base provider; the app default admits the corrected records.

Exact original Transform IDs and GLTF node indices drive the full source
hierarchy, including roots/ancestors. Original renderer IDs/indices select
skinned inputs and rigid attachments; duplicate left/right props never match
by display/mesh name. Original weighted binds use the same shared per-vertex
inverse kernel as the base provider. Each posed renderer is independently
checked against original source bounds, after converting only the audit
points through modelToNativeMatrix. The actual meshes remain in export-local
space and receive only the declared authored-stage outer scale.

The original 773 unresolved channels classify as 16 exact own-target bindings
and 757 proved nonbinding inputs. Every nonbinding CRC is checked against the
complete own source hierarchy and Avatar IDs, retains null transform identity
and no exported-skin influence, and remains in its immutable receipt. Unknown
own-target channels still reject; none are remapped to similar names. Original
component-channel nonbinding proof is checked separately. Native Avatar rows
without an own runtime target are recorded without leaf-name substitution.

Cal and IG11 use new exact own-controller clips/pose receipt hashes. Legacy
idle SHA remains a relationship, never an assertion that those bytes contain
the new clip. Cache identity includes the actual source-pose SHA, and provider
revision identifies the overlay. Source clipStart/clipStop validate sourceTime
independently of the legacy sidecar duration. Enfys retains 6.083332061767578s
and Zombie 3.4583334922790527s; presentationTime 0 holds that exact sampled pose.
No guessed zero, unsupported interpolation or native looping graph is claimed.

Talon's weighted Euler uses its supplied original native conversion quaternion,
with original degrees and icall evidence retained. Exact native vector values
are preserved without normalization fitting. This overlay additionally has
independently checked whole posed original geometry; remaining base quaternion,
Euler and ambiguous-node cases lacking their own proof stay pending. All 43
local actual-GLB replays match the source bounds within 4.629859401972247e-7
source units. This does not establish full Animator/finger/graph parity.

## Final 15-case native-matrix photo overlay

The default provider additionally loads assets/roster-room-pose-remaining15/
through the same-origin asset resolver. It validates catalogue SHA256
946754a178ed34582faa8a950379877c7ff8f086fbfcbc07955f574f7d33b60a,
native-math.json SHA256
518a4bcc4cc19c9e8e308dfdb7618a1dbc4d354203152be3834b5eb8db52a85a,
and the exact 230745-byte CRLF source/primary-input-scope.json SHA256
adf83f1a6b4a5656756a49ddeb81abed0e775d2bf821317a28dd3fb2a2567a37.
Runtime never requests work/. The immutable base and 43-case packages are
unchanged. remainingPoseOverlay:false is a tooling/regression option only.

Each model and prior original-skin receipt remains SHA-bound. Native local
matrix columns from the proved original hierarchy boundary are copied directly,
without decomposition/recomposition, generic JS quaternion normalization or
Euler guessing. Only the root prefix N*inverse(originalRootWorld) changes its
coordinate basis. The 445 matrices include 17 proved Euler degree/order-4
samples and the actual native SIMD-normalization behavior for the 12 affected
quaternion records. No contact or conversion tolerance is widened.

Exact original Transform IDs and GLTF indices distinguish Iden's weighted human
head, weighted ID10 head and actor-space weapon mesh. The weapon does not receive
the skeletal transform a second time. Original weighted skin is restored from
the matching pinned prior receipt before baking; per-renderer posed bounds are
checked independently against original source. All 15 actual GLBs match within
9.933064894218635e-8 source units. The complete 58-overlay group matches within
4.629859401972247e-7 source units.

Captain Rex's commanderrex_helm_mesh (node 38, 1,531 vertices) is retained exactly
as its proved captured static reference. The pinned model lacks weights for
that part. Its explicit static qualification appears in the character list,
label tooltip, pose.staticRendererLimitations and state.renderingNote. No unit
weights, dynamic binding or replacement helmet are invented. This qualification
allows the source-proved photo, not dynamic full-character rig parity.

The lease API is unchanged; source pose binding is
original-native-local-matrix-source and cache identity uses the actual new pose
SHA. SourceTime 0 and presentationHoldTime 0 remain separate. All meshes are baked
for the still photo: full Animator graphs, clip-driven fingers, dynamic world
chains, native live rendering and Cantina locomotion are outside this proof.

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

Defaults are two concurrent loads,512 resident exact models, eight unused cached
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

## Responsive measured photo framing

The view evaluates a bounded 4–16 column range per native side for the actual
host width/height. It chooses the largest median projected anatomical
sole-to-head pixel height using the same fixed camera direction, FOV and
frame-all margins. This is not a measured face-pixel count. A one-percent
previous-choice band avoids column jitter from tiny resizes. All characters,
source relative heights, static envelopes and deterministic height/tie ordering
remain unchanged; no body scaling, cropping or identity removal makes the
photo fit.

Inclusive posed source bounds reserve tall weapons/props for framing while
anatomical height alone is scored. Light, Dark and center groups remain
separate. Loading batches and host resizes recompute rows; normal rendering
remains on demand. Frame all includes every source part. Focus still zooms to
the selected exact body, including after a resize.

The actual 214-character source comparison is recorded under
work/roster-room/framing/report.json. Before is sealed source milestone 3579534;
after uses the same exact source models/poses. All actual mesh bounds remain
inside the frame and every model scale/anatomical height/radius is identical.

| Host | Chosen columns | Median projected body height, before → after | Photo vertical band, before → after |
| --- | ---: | ---: | ---: |
|746×620 |7 |13.90→17.19px (+23.65%) |147.2→318.4px |
|1686×1080 |9 |29.90→34.47px (+15.28%) |320.0→504.4px |
|390×740 |4 |8.03→13.23px (+64.80%) |83.6→400.7px |

before-/after-746x620.png,1686x1080.png and390x740.png show that comparison.
All 214 remain present at narrow width; individual focus/zoom is still needed to
inspect small faces. The comparison has zero API/external/failed requests or
browser errors. It also exercises exact Yoda focus and complete teardown.


## Verification and exact remaining inputs

    node --test --test-concurrency=1 tests/roster-room-model.test.js tests/roster-room-provider.test.js tests/roster-room-browser.test.js tests/roster-room-source-evidence.test.js tests/roster-room-source-provider.test.js tests/roster-room-pose-gaps.test.js tests/roster-room-pose-overlay-runtime.test.js tests/roster-room-source-browser.test.js tests/roster-room-pose-remaining15.test.js tests/roster-room-native-matrices-runtime.test.js
    python -m unittest discover -s tests -p test_roster_room_source_evidence.py -v

The real cached check requires explicitly setting ROSTER_ROOM_CACHED_STATUS to
the authorized handoff-final-idle-status.json. There is no private-directory
scan. Only whitelisted public roster fields enter an isolated browser; no
credential/access file is read. Actual account names, codes and instance IDs
are excluded from screenshots/exported reports. The complete source catalogue
also receives an account-free texture-free GLB skeleton/skin audit in Node.

The final source fixture builds under work/roster-room/full-source/build and
runs an ephemeral loopback preview, without starting/querying the companion.
The original-cache/native-VM Python replays are opt-in using
SWGOH_REPLAY_ROSTER_NATIVE_SOURCE=1; the original producer already performed
that recovery. Portable local Python tests verify the pinned metadata and all
351 pose hashes without rerunning the native evaluator. Transferred replay
scripts retain their own held-cache/tool prerequisites.

Actual scene evidence is work/roster-room/full-source/browser-report.json and:

- actual-collection-1920.png and actual-collection-1280.png: the real eight-account
  union, native Light/Dark rows, Neutral center, all counts, real original poses.
- native-yoda-focus.png: short-species source dimensions and actual posed mesh.
- actual-subset-980.png and actual-subset-mobile.png: confirmed selected subset,
  responsive viewport without outer document overflow.

Recorded full-scope result: **214 total / 214 rendered / 0 pending**, with 770
ownerships and 8/8 confirmed accounts (124 Light / 89 Dark / 1 Neutral). The sealed source milestone
uses 942,693 triangles, 604 draw calls, 585 geometries and 475 textures at its
recorded viewport; responsive authored row geometry changes those stage counts. Estimated
retained model data is 238,845,706 bytes (about 227.8 MiB), below 512 MiB. Initial source
settling took 19.127s in this fixture; timings vary. Only two loads occur concurrently. There
are zero active animation mixers, API/external/unexpected failed requests or
browser errors. The deliberate in-flight generation-cancellation check records
its aborted static GETs separately; these are expected cancellation, not retries. Actual single-account/subset changes, complete generation cleanup,
hide/reentry, privacy, measured height ordering and provider teardown pass.

All 351 basis references pass. The explicit base-only audit admits 251 records
and diagnoses 100; the two disjoint overlays add their scoped 43 + 15 source
corrections. Actual collection coverage is independently measured, not inferred
from that catalogue arithmetic: all 214 confirmed identities render. No actual
collection definition remains pending. This does not certify all 351 natural
poses or dynamic rigs outside the measured scope. Earlier 58/15-gap artifacts
remain historical inputs, not current pending counts.

Single scope renders 30/30; the tested two-account subset renders 197/197 with 243
ownerships. Actual in-flight union-to-single generation switching retains only
the new single scope, with the same max-two loader budget. Privacy, height
ordering within all native sides, hide/reentry and zero-retained-byte teardown
pass. The compatibility fixture's old two-character / 230-entry synthetic tests
remain queue/admission regressions; they are superseded as coverage evidence
by the real 214-character source scene.

Primary owns actual application mount/view controls, confirmed feed and served
full-app QA. This isolated room now completes rendering of the supplied
confirmed collection; it does not claim a private application deployment, native
live Animator parity or full dynamic restoration of Rex's static helmet. No
game mutation, publication or deployment occurred.
