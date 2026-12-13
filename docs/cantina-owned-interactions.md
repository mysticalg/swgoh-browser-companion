# Exact owned-capable standing-role package

Base `4ce3db146ef686a6695f0ac9c78a9cdb4db70d52`; branch `codex/cantina-owned-interactions`.
This delivers two source-bound Humanoid body capabilities and an isolated player.
It does **not** prove account ownership, all-character support, physical paired
contact, table play, native social AI, finger animation, or production integration.
Primary retains confirmed ownership admission, original weighted skin, motion
priority, room conversion, placement, facing, routes, proximity and scheduling.

## Enabled scope and exact identities

| Target UnitDef | Original model key | Source role | Enabled source clip IDs |
|---|---|---|---|
| AHSOKATANO | ahsoka | left/female-labelled source | 912 idle, 914 interaction 01 |
| VADER | vader | right/male-labelled source | 913 idle, 918 interaction 01 |

Roles are exact source capability assignments, not an account, gender-admission,
or species inference. These gestures include native torso, head and arm expression;
they are not labelled Han's requested hands-up clip. Han's earlier exact-own player
is untouched. Current generic Han/Jedi Consular Avatars cannot take this Human path.
Farmboy Luke was evaluated but excluded: his original attached rifle crosses the
Y=0 stage during these motions (corrected 13-sample diagnostic reaches -0.35875
source units). No rifle or saber was hidden or removed to obtain a usable target.
Mando, Beskar, Stormtrooper Han and every other variant remain unsupported here.

Exact required GLB SHA256 (original pinned 351-export identities, **not** a newly
substituted model or the corrected Mando model):

* Ahsoka: `ab235338257dbbb88e118a02e45099f76afc4e14b290076d52bd672640a2854b`
* Vader: `8a75cc76d67cd88d39c41977eb62ca976f58c4542740493e6acb643117f8ae8b`

Source prefabs are `unit.char_ahsoka_pre` / `unit.char_vader_pre`, original bundles
`char_ahsoka_pre` / `char_vader_pre`. UnitDef-to-model mapping matches the pinned
primary `roster-models.json` units map; vanity portrait selection is not used.

Avatar tree SHA256:

* Ahsoka: `d4ff035f48758cceb3b2bf8a6286d1109d318f1eb8564512cd10436e2cf4310a`
* Vader: `ec530b19a0e115dea90da7b104eff5e8830297de96152e98fb97bcb22d468ef5`

Receipts additionally pin original bundle, own controller, source skin receipt,
all source Transform IDs/full paths and exact export node associations. A changed
packaging hash requires a separately proven identity receipt; arbitrary same-name
models do not pass. No GLBs are duplicated in this package.

## Original source and retarget proof

Read-only installed `SWGoH_Data/resources.assets`, Unity 6000.3.27f2, 45,928,624
bytes, SHA256 `83f0811ad9222b45c80dcdbd022dbea468d106127a62a68efea34fe3ebb121b2`.
`source/discovery.json` pins all 17 candidates, exact path IDs, original tree
hashes, donor Animator/Avatar references and original controller data. Object IDs
are scoped to that exact file/revision, never used as global identities.

Original controller 984 `hmn_cantinapatron_universal_ctrl` tree SHA256
`368b09d6f516360c5c08eb6313ce6c99858f3ec0f60cd5ff41ec1cd65e4c0b6f` binds
states 8/19 to 912/914 and states 9/10 to 913/918. All four use speed 1,
cycle offset 0, mirror false and feet IK **false**. Idle states loop; interaction
states do not. Idles last 5.833333492279053 seconds; both interaction-01 roles
last 6.1666669845581055 seconds. Original full clip trees/curves are preserved.

All candidates contain sparse streamed Humanoid channels. The new sampler packs
the original raw stream and executes installed UnityPlayer math in a bounded,
audited Unicorn VM: BB75F0 dispatch, BB7DC0 coefficient/time cache, BB7B50
scalar/SIMD Horner evaluation, plus the previously proven dense/constant path.
The independent port rounds each multiply/add to float32; rewinds reset the native
cursor/cache. Engine SHA256 is
`3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324`.
Only audited math/own memory executes; no game process, network or client entrypoint.

Body RootT/RootQ, muscle and all four goal streams feed unchanged original target
Human data through BB33C0 preparation, BB35A0 solve path and BB38F0 full Avatar
remap. Target native mass/limits/reference/pre/post/defaults and scale are retained.
This is original Humanoid retarget math for a foreign shared clip; these clips are
**not** claimed to be in either target's own controller. Both target Human mappings
are valid and have no hand-retarget mappings, so native default hands are retained;
clip-driven fingers and palms-up expression are unverified.

Left clips also carry TRS curves for four weapon offset/weapon transforms. Exact
original Avatar TOS CRCs, full target paths and Transform IDs resolve every one;
none is silently dropped or approximately matched. Original attached hilt meshes
remain present. The source GLBs contain their original exported meshes/textures,
not every live lightsaber FX system. Right clips have no generic transform channels.

Native hierarchy quaternion assignment/normalization and SIMD local matrices reuse
the immutable 4ce math proof, including float32 operation order and source-local
column-major layout. 28 whole target native outputs are replayed independently in
tests. Export computes 2,886 full-cycle frames at 120 Hz, 432,900 scalar native/port
comparisons with zero ULP difference, and original skin geometry over every frame.
Neither sparse channel omission nor generic-bone lookalike retargeting is used.

## Geometry, source units and contact limits

Complete matrices cover 41 Ahsoka and 47 Vader own hierarchy nodes. The exact GLB
binding subsets are 29 and 31 nodes; unexported helpers remain in source evidence.
Source mesh positions and original weighted bind matrices independently validate
undoing the old GLB reference-pose rebake: maximum coordinate errors are
1.221e-7 / 1.321e-7 source units. Applying finite matrices to the old rebaked skin
without restoration is **not** supported.

Matrices stay in original Unity local coordinates. The existing normalization `N`
is applied only at the original Actor root (`N * inverse(M)` before root local),
where `M` is its native reference root world matrix. The original rig/skin adapter
then uses source skin/bind inputs; the outer authored stage uses the immutable
`modelToNativeMatrix = Fz * M * inverse(N)`. Do not apply Fz per bone or add a second
normalization. The fixture checks this complete chain against original geometry.
Its browser/source bound error is at most 6.051e-8 source units.

Reference anatomical source heights are 1.459537 Ahsoka and 1.944297 Vader;
these are reference skin measurements, not fitted animation heights. Animated
stance/weapon envelopes differ. No all-human 1.75 normalization or universal
Classic/Modern factor is introduced. A caller's uniform outer scale multiplies
all clearance/contact distances; time is unchanged. Caller supplies world placement
and must transform the **whole** source AABB, including held objects, into its room.

| Complete source cycle | Lowest foot-dominant skin Y range | All body/weapon swept bounds (min .. max, source RH) |
|---|---|---|
| Ahsoka left idle | -0.007325 .. -0.005453 | [-0.419126,-0.007325,-0.364249] .. [0.269728,1.726331,0.190806] |
| Ahsoka left interaction01 | -0.010620 .. -0.005121 | [-0.440904,-0.010620,-0.395974] .. [0.624464,1.738518,0.188487] |
| Vader right idle | -0.004989 .. -0.002668 | [-0.564329,-0.004989,-0.268908] .. [0.503518,2.058852,0.568934] |
| Vader right interaction01 | -0.031501 .. +0.003483 | [-0.687527,-0.031501,-0.526113] .. [0.639417,2.068549,0.647741] |

Original donor full-cycle skin comparison independently retains female foot extrema
-0.004836 .. +0.000418 and male -0.041294 .. +0.000776. Thus the visible original
right-role foot/roll overlap is not evidence of a missing RootT sampler or a demand
for a floor offset. Target deformation/contact differences are recorded, not erased.
There is no zero-penetration/contact certification and no widened tolerance gate.
An app that forbids any sole overlap should decline these capabilities rather than
shift the floor. No foot locking, hand fitting, arbitrary root shift or curve edit.

Internal native body RootT excursions remain in `rootTBounds`; they are not actor
navigation travel. The outer Actor root is held at its original rest transform.
The full swept AABB is the required minimum clearance, not a seat/table contact
anchor. There is no certified hand-to-partner, cup, board or table relationship.

During fixture development, numerical/browser comparison caught an extra `N` in
the **rigid-prop measurement** chain. It was removed from the exporter and all final
cycles/receipts regenerated; source curves and adapter joint matrices were unchanged.
The corrected Luke diagnostic still fails prop/floor clearance. Earlier probes in
ignored work folders are not enabled receipts or final measurements.

## Parent consumption contract

Import `assets/cantina-owned-interactions/player.js`. Static bytes come from the
parent asset cache; the library/player themselves fetch nothing. Load receipts and
their two `.f32` files only when the parent has admitted the exact target.

```js
const lib = await createInteractionLibrary({catalogueBytes}); // compiled SHA pin
await lib.addTarget('ahsoka', ahsokaReceiptBytes, {'912': idleBytes, '914': talkBytes});
await lib.addTarget('vader', vaderReceiptBytes, {'913': idleBytes, '918': talkBytes});
await lib.verifyModelBytes('ahsoka', exactAhsokaGLBBytes); // both models required
await lib.verifySkinReceiptBytes('ahsoka', immutableAhsokaSkinReceiptBytes);
// Repeat model/skin verification for Vader. Rig adapter must also verify the
// receipt Avatar/source/path/native-skin identities before declaring readiness.
const pair = createStandingPairPlayer(lib, {
  eligible: actor => parentConfirmedOwnedAndStationary(actor),
  reserve: footprints => parentReserveFullBodyAndWeapons(footprints),
});
pair.begin([ahsokaActor, vaderActor], {signal: lifecycleSignal, outerScales: [sA, sV]});
pair.update(dt); // existing parent animation tick only
pair.pause(); pair.resume();
pair.cancel('walking-or-account-change'); // synchronously restore/release
pair.dispose(); lib.dispose(); // owner teardown; no shared skin/texture disposal
```

Actor fields: distinct `id`, exact receipt `definition`, `modelKey`, `modelSha256`,
`avatarTreeSha256`, `sourceBundleSha256`, `sourceSkinReceiptSha256`,
`originalSkinVerified: true`, and `adapter`. These are assertions by a verified
parent adapter, not permission for this package to infer ownership from portraits.
All production ownership/account/mode checks belong in `eligible`; the player calls
it on begin and every external update. Abort signals provide immediate lifecycle
cancellation between ticks. Changing to walking must revoke eligibility/lease or
call cancel **before** another owner starts animation.

`reserve(footprints)` must synchronously reject unsafe/unreachable spots or return
`{fullFootprintReserved:true, valid(), release()}` covering both idle and gesture
sweeps after placement/facing/outer-scale conversion, including actors/props/floor
policy. This is a caller assertion, not a collision system hidden in the player.

`adapter.acquire({owner, identity, restoreRequired:true})` must atomically exclude
existing mixers/motion owners, snapshot the prior pose/mode and return:

* `valid()` checks that this exclusive lease still owns the exact admitted rig.
* `apply(frame, {phase, owner, sourceOnly:true})` consumes original local matrices
  by exact Transform path IDs and the receipt export-node map. Frame includes
  `sourceTime`, clip identity and a copied Float32 buffer; no TRS interpolation.
* `restore(reason)` restores the captured pose/mode even after an apply exception.
* `release()` releases only this ownership lease, not shared meshes/materials/cache.

Acquisition failure, invalid reservation/eligibility/lease, abort, error, reentry,
end and dispose restore all acquired actors and release reservations. No timer,
RAF, perpetual mixer, renderer, account listener, polling or mutation API exists.
Library data is shared/pinned; returned frame buffers cannot mutate its cache.
Load/verify after await, then create/start players; dispose players before library.

The optional player's coordination is explicitly **local app policy**: one second
role idle, the complete 6.166667-second gesture, then one second role idle, bounded
total 8.166667 seconds. Opposite roles are mandatory. Zero-order hold at 120 Hz
avoids manufactured bone curves. Reduced motion holds each original role idle at
source time zero throughout. Parent controls cooldown, partner admission, placement,
frequency, gaze and any separate presentation transition policy.

The original controller transitions are retained as evidence, not reproduced:
left entry fixed 0.7954564 s; left exit normalized duration 0.1750401 at exit time
0.9129844; right entry normalized duration 0.1189184; right exit normalized
duration 0.0904851 at exit time 0.9594595. Source state offsets are zero. Playing
full clips with hard phase boundaries is not original transition blending; the
parent can blend at its verified adapter boundary as an explicitly authored policy.
Full original Animator transition/controller parity remains unimplemented here.

## Inventory, validation and visual evidence

* `assets/cantina-owned-interactions/catalogue.json`, `ahsoka.json`, `vader.json`:
  pinned capabilities, full target bindings, bounds/contact/timing and source hashes.
* Four `*-912/913/914/918.f32` files: source-local complete native matrix cycles.
* `player.js`: independent loader/identity guards/lease player.
* `source/`: 17 unchanged candidate trees, original controller/discovery, two target
  Avatars, two native golden sets, sampler disassembly and original donor contact.
* Six `tools/cantina_owned_interactions*` tools: read-only discovery, native
  sampler, export/skin measurement, donor comparison, isolated browser capture
  and validation inventory sealing.
* Two focused tests; `work/cantina-owned-interactions/fixture.html`, `fixture.mjs`,
  and `visual-proof/` for the bounded static fixture and meaningful fixed-camera
  source frames. No account data or duplicated models.

Reproduction, serial low-thread tools (imports use immutable previous milestone
tools, not their entrypoints):

```text
python tools/cantina_owned_interactions_source.py
python tools/cantina_owned_interactions_export.py
python tools/cantina_owned_interactions_donor.py
python tests/test_cantina_owned_interactions_native.py
node --test --test-concurrency=1 tests/cantina-owned-interactions-player.test.js
node tools/cantina_owned_interactions_browser.mjs
python tools/cantina_owned_interactions_verify.py
git diff --check
```

The export is deterministic; changing inputs legitimately requires updating the
explicit compiled catalogue hash after review. No root build is needed. Python:
3 tests pass, including all 17 sparse samplers/rewinds and native target matrix
replays. Node: 5 tests pass for pinned bytes/model/skin drift, wrong variants/roles,
caller eligibility/reservations, true frame playback, pause/walk/account/reentry,
reduced motion, errors/cleanup and cache isolation.

`visual-proof/browser-proof.json`: 8 captured native states (idle plus seven
whole-cycle gesture times), 20 local static GETs, zero page errors, zero external
or non-GET requests. Final restored-idle frame is also captured. It checks original
skin bounds, pause/resume, walking-conflict stop and repeated lease restoration.
Images `02-gesture.png`, `04-gesture.png`, `06-gesture.png` show meaningful arm/head/
torso changes with both feet and held objects in the same camera. No live app or
account fixture is involved; source membership is not current ownership evidence.

Seven table candidates and pair variants 02..04 are inventory only, disabled for
these targets. Table feet-IK/prop/height/contact preparation is not proved. This
two-rig milestone does not complete the user's broader walking/holoboard/table/
all-owned-character interaction request; production scheduling remains primary-owned.
