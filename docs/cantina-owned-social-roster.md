# Additive original owned-capable social roster

Base/dependency: `246ec1ecceb5b039806743d864e70c2678173f46`, unchanged.
Branch: `codex/cantina-owned-social-roster`.

Two additional exact catalogue rigs now have complete original Humanoid standing
role idle and interaction01 playback. The fixture proves capability, not current
account membership. The user identifies Farmboy Luke as present; this package does
not invent ownership for the replacement Jedi Knight Luke target. Production must
admit each actor from its confirmed-owned roster, independently of appearance.

## Exact supported identities

| Catalogue UnitDef | Model/source prefab | Role | Original clips |
|---|---|---|---|
| `LUKESKYWALKER` | `luke_ep4` / `unit.char_luke_ep4_pre` | left | 912 idle, 914 interaction01 |
| `JEDIKNIGHTLUKE` | `luke_jediknight` / `unit.char_luke_jediknight_pre` | right | 913 idle, 918 interaction01 |

The requested labels `LUKEFARMBoy` and `JEDICONSULAR` are not newly invented
admission IDs. The pinned primary catalogue resolves Farmboy to `LUKESKYWALKER`
and Consular to `JEDIKNIGHTCONSULAR` → `jediconsular`. This mapping is checked
against `primary-6edcebc3/extracted/assets/cantina/roster-models.json`.

Exact required GLB SHA256:

* Farmboy: `6686d8210114cb255c883f2ddd952a7ff726348cea8c1c0b0af35ba3751a7050`
* Jedi Knight: `66c7c7851979f33fc94c472033da839fd377ec9f9710d4d4a0cd380ce516cce5`

Original Avatar tree SHA256:

* Farmboy: `b21057b20b6bbe3f5a30bb2137cb2e54ae2f5e09d4eda5c3af2132b527c69ff0`
* Jedi Knight: `0a7aa60783bc0d1e576d0e07524df48eb1f1b0c1bc2fc88af362b2dba334e10e`

Receipts pin exact original bundle/own-controller/skin hashes, native Human mapping,
source Transform IDs, full hierarchy paths and current export-node associations.
Farmboy has 32 own hierarchy nodes / 28 export bindings; Jedi Knight has 43 / 28.
No GLBs, donor clip trees or donor matrix cycles are duplicated here. Original
source input goldens/curves reference the immutable 246 package. New matrices and
goldens are target-specific outputs, not generic-bone substitutions.

## Priority rejections retained honestly

`source/rejections.json` gives the exact evidence:

* **JEDIKNIGHTCONSULAR:** original Avatar tree
  `6fb4494649a3b81f57866eb85e7885b0889258bb39a4f614c9d775145fbc55da`
  has all 25 `m_HumanBoneIndex` values equal to -1. The shared Human body channels
  have no valid native target mapping. Existing own Generic idles are separate;
  this is not a claim that Consular has no original animation.
* **THEMANDALORIAN:** evaluated only against corrected 0a GLB
  `9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20`, exact
  Avatar `be0263ba487c47458b5a97d3fd9014c85efd6a75093033126a0a963941a7f5f3`.
  Original positions, semantic weights, inverse binds, tree and native retarget
  pass. However, a 13-time diagnostic of the source standing policy (`feetIK=false`)
  reaches lowest foot-vertex heights +89.034 mm for idle / +97.000 mm for gesture.
  Those are not a certified stationary standing result. No floor shift, fitted IK
  override, corrected-pose invention or old rebaked GLB was enabled. This bounded
  social probe is not another locomotion audit. Full Animator/target playable
  standing contact preparation remains unproved for these foreign clips.
* **HANSOLO:** immutable Generic-Avatar rejection is reused; no forced Human schema
  and no new Han search. Its earlier own-controller gesture player is untouched.

Jedi Knight Luke is a confirmed **catalogue identity**, not an inferred owned unit.
The parent can use that capability only if its selected account scope owns him.

## What is original and what is local policy

Source clips, controller and installed engine are the unchanged 246 evidence:
`resources.assets` SHA256
`83f0811ad9222b45c80dcdbd022dbea468d106127a62a68efea34fe3ebb121b2`, original
controller 984 `hmn_cantinapatron_universal_ctrl`. Idles last 5.833333492279053 s;
both interaction01 roles last 6.1666669845581055 s, speed 1, cycle offset 0,
mirror false, original standing-state feet IK false.

The original sparse/dense/constant sampler, RootT/RootQ/goals, body muscles,
target Human scale/mass/limits/reference/pre/post/defaults, native preparation and
full Avatar remap are reused. Engine SHA256 remains
`3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324`.
Raw quaternions use the original hierarchy assignment/SIMD matrix semantics,
not a convenient Three.js normalization. Exact source generic weapon-channel
CRCs resolve through each target's own original Avatar/full hierarchy; no similar
bone-name mapping is used. Both original rifle and hilt remain attached/visible.

This is genuine foreign Humanoid retarget math, **not** a claim these clips occur
in either Luke's own controller. Both target Avatars lack native hand-retarget
mappings, so default hands remain; clip-driven fingers/palms-up are unverified.
No attack/death/damage clip is substituted. These are armed standing body gestures,
not an unarmed greeting or a new Han hands-up animation.

The unchanged 246 player supplies app-authored opposite-role timing: 1 s role idle,
the complete gesture, 1 s role idle, bounded total 8.166667 s. Placement, facing,
partner choice, cooldown, gaze and motion priority remain primary-owned. Native
controller transition constants are referenced as original evidence; native blend
graph/transition parity is still **not implemented**. Hard sampled phase boundaries
must not be described as native controller blends. Parent presentation blending,
if used, is a separate authored adapter policy.

## Full-cycle geometry and contact

Each additional target has 1,443 frames, total **2,886** frames at 120 Hz with full
original endpoints. **432,900** scalar samples match installed native evaluation
with zero ULP difference. Twenty-eight representative whole target outputs/local
matrix frames replay independently against original engine execution; their source
inputs are referenced from 246 rather than copied.

Original source vertices/weights/bind poses are checked against the exact current
GLB. Reversing the old reference-pose weighted rebake yields maximum coordinate
errors 1.191e-7 Farmboy / 1.100e-7 Jedi Knight source units; semantic positive skin
weights match exactly. Tests independently evaluate **every** matrix-cycle frame
against installed original skin vertices and rigid rifle/hilt geometry, including
foot/body/held-object bounds. Finite matrices alone are not the acceptance proof.

| Complete cycle | Lowest foot-dominant skin Y | Swept body + held-object bounds, min .. max, source RH |
|---|---|---|
| Farmboy left idle | -0.002015 .. +0.000224 | [-0.400277,-0.002015,-1.732071] .. [0.336286,1.836008,0.189992] |
| Farmboy left interaction01 | -0.005789 .. +0.000716 | [-0.430779,-0.005789,-1.763986] .. [1.562921,1.838159,0.192113] |
| Jedi Knight right idle | -0.008341 .. -0.005761 | [-0.383263,-0.008341,-0.278906] .. [0.390686,1.835674,0.175356] |
| Jedi Knight right interaction01 | -0.029958 .. -0.001066 | [-0.631057,-0.029958,-0.513941] .. [0.567233,1.842318,0.213421] |

Farmboy's left-role rifle stays above Y=0 throughout both complete cycles: minimum
1.034479 idle / 0.937240 gesture. The long rifle needs substantial clearance;
it is not safe to reserve only a torso capsule. This differs from the earlier
right-role Farmboy diagnostic, which remains excluded. No weapon is hidden to
make the left-role result pass. Hilt minima are 0.814517 / 0.816725.

Original donor foot overlap remains in immutable 246 evidence (male -41.294 mm).
Jedi Knight's -29.958 mm is retained, not concealed with a floor offset or a wider
silent validation gate. There is no zero-penetration or physical hand/contact
certification. A parent with a stricter floor policy must decline that capability.

All matrices are original Unity source-local column-major float32, little-endian
frame → own hierarchy transform → 16 scalars. Preserve `N * inverse(M)` at the
original Actor root and original weighted-skin restoration; outer source-unit
display uses `modelToNativeMatrix = Fz * M * inverse(N)` exactly once. The receipts
include N/M/conversion matrices. Do not reflect each bone, shift the floor or apply
another human-height normalization. Reference anatomical source heights are
1.845541 / 1.654904; reference pose height differs from animated stance/envelope.
No new species/body height is fitted. Caller uniform outer scale multiplies all
clearance/contact distances while time remains unchanged. RootT body excursions
are retained internally; the outer Actor root has no navigation travel.

## Parent import and adapter contract

Import `assets/cantina-owned-social-roster/player.js`:

```js
const lib = await createSocialRosterLibrary({catalogueBytes, baseCatalogueBytes});
// Both catalogues are mandatory and SHA-pinned. It exposes all four capability
// records (Ahsoka/Vader plus these two), without duplicating their bytes.
const root = lib.assetRootFor(modelKey); // correct base or additive asset prefix
await lib.addTarget(modelKey, receiptBytes, clipBuffersByPathId);
await lib.verifyModelBytes(modelKey, actualModelBytes);
await lib.verifySkinReceiptBytes(modelKey, originalSkinReceiptBytes);
const pair = createSocialRosterPairPlayer(lib, {
  eligible: actor => parentConfirmedOwnedAndStationary(actor),
  reserve: footprints => parentReserveCompleteTransformedSweeps(footprints),
});
pair.begin([leftActor, rightActor], {signal: lifecycleAbort, outerScales: [sL,sR]});
pair.update(dt); // existing owner tick only
pair.pause(); pair.resume();
pair.cancel('walking-or-account-change');
pair.dispose(); lib.dispose();
```

`createSocialRosterPairPlayer` is the exact imported 246 function, not a fork.
Parent adapter contract is unchanged: actor exact definition/model/Avatar/bundle/
skin receipt fields plus `originalSkinVerified:true`; atomic exclusive
`adapter.acquire({owner,identity,restoreRequired:true})` returns
`{valid(),apply(frame,context),restore(reason),release()}`. It snapshots/restores
the previous pose/mode, excludes competing mixers and binds by receipt Transform
IDs/export-node associations. `apply` consumes original local matrices and source
time; it must not normalize/reinterpret them into an unrelated rig. Restore must
also work after an apply exception. Releases never dispose shared model resources.

`eligible` must reflect confirmed ownership/account scope, idle eligibility and
motion authority on begin and every update. Revoke/cancel **before** another walker
claims that actor. Abort provides immediate lifecycle cancellation between ticks.
Reservations must affirm `{fullFootprintReserved:true,valid(),release()}` for both
idle/gesture whole AABBs after placement/facing/uniform outer-scale conversion,
including weapons, other actors, floor policy and furniture. No room/nav system is
hidden inside this module. Opposite verified roles are mandatory; record roles
cannot be relabelled to force a match. Cross-package Luke-left/Vader-right is tested.

The player/library introduce no renderer/context, mixer, RAF, timer, fetch, account
polling or game call. Loading is caller-controlled/on demand. Shared caches contain
immutable pinned source metadata/native frames; returned frame buffers are copies.
Abort, pause, walk conflict, reentry, failure, reservation revocation, end, reduced
motion and disposal reuse the tested original lease cleanup. Reduced motion holds
each actual source role idle at source time zero. Dispose players before library.

Dependency catalogue SHA256:
`167dd8155c1c1f8371264cd21d607b9fce0dbe7f0d3a62a4c2fbb8f8d48cbc0b`.
The additive catalogue pins base commit, runtime/sampler file hashes and original
clip trees. It cannot override old records. Changed model/Avatar/clip/sample/skin
identities fail; portrait aliases never create ownership or compatible rigs.

## Inventory and focused checks

* `assets/cantina-owned-social-roster/`: additive catalogue/player, two receipts,
  four target `.f32` cycles, two target Avatars/native golden sets, rejection proof,
  and scoped line-ending/binary attributes. No donor/source binary duplication.
* `tools/cantina_owned_social_roster_export.py`: exact source/model/skin validation,
  bounded native replay/export and metadata/rejection generation.
* `tools/cantina_owned_social_roster_browser.mjs`: one ephemeral static fixture.
* `tests/test_cantina_owned_social_roster_native.py`: 3 passing source/native/skin
  tests, including full-cycle original source and rigid weapon geometry comparison.
* `tests/cantina-owned-social-roster-player.test.js`: 5 passing dependency, identity,
  ownership/reservation, complete-cycle/reduced-motion/lifecycle and cross-package
  cache/restore tests.
* `work/cantina-owned-social-roster/fixture.html`, `fixture.mjs`, `visual-proof/`:
  fixed source-unit camera, feet/arms/rifle/hilt, idle plus seven gesture times and
  final idle. Browser/original bound error ≤6.225e-8; 21 local static GETs, zero
  external/non-GET requests and zero browser errors. Pause, walking conflict, abort
  and repeated restore pass. Browser/server close in `finally`.

Serial low-thread reproduction:

```text
python tools/cantina_owned_social_roster_export.py
python tests/test_cantina_owned_social_roster_native.py
node --test --test-concurrency=1 tests/cantina-owned-social-roster-player.test.js
node tools/cantina_owned_social_roster_browser.mjs
python tools/cantina_owned_social_roster_export.py --report
git diff --check
```

For intentional source changes, review/re-pin the additive catalogue constant;
do not bypass hash rejection. The export references immutable prior tools; it
never executes their writing entrypoints or modifies prior output folders.

Coverage is **two additional rigs/four cycles**, four rig capabilities combined
with 246. It is not all owned roster support and does not assert how many current
actors can be admitted. Consular/Han shared-Human, corrected Mando standing contact,
table/seated/drink/physical pairs, clip fingers, native transition blending and
whole Animator parity remain unsupported. Primary alone integrates accounts,
routes/scale/skin/runtime/scheduling and measures actual owned scene coverage.
