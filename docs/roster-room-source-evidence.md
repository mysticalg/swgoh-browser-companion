# Original character source-unit and pose evidence

Base: `556a93a3ec52195d22b20121ed152592d7224608`. Branch: `codex/roster-room-source-evidence`.

This package removes the missing **unit-basis evidence** condition for every one of the primary's **351 exact current model hashes**. It does not implement the full Roster Room, select accounts, infer ownership, arrange actors or certify every legacy idle's animated deformation. Primary retains those integration decisions. No existing model, exporter, provider, room, account or runtime source was edited.

## Coverage and original provenance

| Evidence | Models |
|---|---:|
| Primary GLB hash matched to locally available exact bytes | 351 / 351 |
| Source geometry, reference hierarchy, original positive skin influences, inverse-reference binds and reversible normalization verified | 351 / 351 |
| Original prefab reference geometry and unit basis | 351 / 351 |
| Pinned primary idle sidecars present | 351 / 351 |
| Legacy Humanoid sidecars / direct-bone sidecars | 218 / 133 |
| Exact own Animator/controller idle origin recovered | 347 / 351 |
| Source-zero inputs and single-state body/direct evaluation recovered | 344 / 351 |
| Above evaluations with no unresolved generic binding CRCs | 274 / 344 |
| Blanket legacy dynamic-skin certificates | **0** |

The primary supplied archive is pinned at SHA256 `6edcebc3f7e18d34ac52ee526a4b65d7956b1a8c0ed53c02945871dbe3ae1576`. Its 16 account-free metadata members include the current complete GLTF documents, skin joint tables and inverse-bind values, 351 model/idle hashes, UnitDef bindings, exporter code and provider contracts. Every member is pinned in `source/primary-inventory.json`; **all 351 GLB hashes and all 351 idle hashes match this clone**, not an assumption from an old manifest. The archive contains no GLB binaries, account/session data or credentials.

The primary geometry module exactly matches local `tools/extract_cantina_assets.py`, SHA256 `ff07c9dcde6f76454368e9a40b83f43fc0fcf31c8640d22ce404572e81120ffc`. The roster exporter matches SHA256 `e9c6b07573972fbc628420023b15814a1d074cf1353cd1160c3c74e05cddc76f`. The primary idle exporter's whole-file hash differs from local (priority setup); own-controller clip identity is independently resolved from source, not inferred from that file equality. Each receipt pins original installed bundle bytes, serialized assets file, root Transform ID, own Animator/Avatar/controller IDs and source tree hashes where available. The pinned exporter functions are included in `source/exporter-recipe.txt`.

The user reported 214 unique confirmed units / 770 ownerships over 8 cached accounts. **No accounts were ingested here.** All 351 model-available UnitDef bindings have scale receipts, so that reported collection need not be reduced to Vader for missing basis evidence. The primary must still resolve its actual confirmed-owned rows against these exact identities. A portrait never proves ownership or a model binding. Missing models or poses remain distinct conditions.

## Recovered common basis

The exporter first reference-skins original vertices into the character actor's local space, using original bone world transforms and original bind matrices. It then centers X/Z, grounds the full visible envelope and scales that envelope to 1.75. Weapons/FX can affect that **export envelope**; it is not a character body height. Treating every resulting GLB as a 1.75-high person loses native species differences.

For column-major matrices and column vectors:

```text
M = original actor root world matrix from the prefab hierarchy
s = 1.75 / max(0.1, fullVisibleEnvelopeHeight)
N = diag(s,s,-s,1), translation = (-centerX*s,-minY*s,centerZ*s)
F = diag(1,1,-1,1)
pExport = N * inverse(M) * sourceReferenceSkinnedPoint
pNativeRH = F * M * inverse(N) * pExport
```

`modelToNativeMatrix` is the last expression's matrix. Original roots are uniform positive scale **1 for 350 models**. **Malak is 1.14999998**, explicitly retained. These are common **Unity prefab authoring units**, not proven SI metres or an original Modern room world matrix. No universal Classic NPC factor (1.982143, 2.7529764 or .72) is imported.

The current primary scale API needs lengths: `outerScale = actorScale * declaredParentScale / abs(exportRootScale.y)`. This restores species lengths while preserving the reflected inner rig. Full `modelToNativeMatrix` also recovers source centering, translation and handedness for point/reference comparisons. The primary should ground/center its *chosen posed anatomical probes* in its stage; it should not blindly apply that full matrix and a second scalar undo simultaneously.

One explicit parent contract is required for the authored display stage or a source-proven room conversion. Identity can deliberately mean “one original character-prefab unit per authored roster-stage unit”; it is not evidence that an original Modern room used identity. This is one common coordinate choice, not 351 human approvals.

## Anatomical measurements and skin

`anatomy` and `semanticRenderers` are canonical source-derived reference probes. They exclude source-named weapons, lightsabers, FX, cloaks/capes/backpacks and attached Child/pram companions. Sole/head probes prefer original dominant ankle/ball/foot/feet/toe and head/skull/helmet skin regions, excluding weapon/cape-dominant weights. Twelve rigs lack one named region and explicitly use their body-only support/top envelope. Those are labelled envelope probes, not invented anatomical bones. Renderer classifications derive from original names and weights, not a native gameplay semantic enum. Preserve these qualifications for unusual creatures, accessories or poses. `body`/`renderers` retain the earlier broad audit facts; use `anatomy`/`semanticRenderers` for provider probes.

Source reference measurements (not assigned canonical standing heights): Yoda 0.964391, R2 1.122178, Han 1.870804, B1 1.909045, Vader 1.944297, Zeb 2.069910, Malak 2.230460 authoring units. Reference poses can bend knees or lean. For sorting a school photo, measure the selected source pose after conversion rather than claiming the prefab envelope is a universal anatomical standing height.

Every original positive-weight bone path and reference bind was checked, including harmless unused palette/zero-weight-slot differences. Largest reference-bone error is recorded in `source/verification.json` (about 6.7e-15); inverse-bind error is about 7.1e-15. Largest recovered source-reference position difference is 9.91e-6 authoring units, reflecting the existing float32 exported positions. No source curves or body proportions were edited.

The legacy exporter rebakes reference vertices and replaces inverse binds. That matches the reference pose but does **not** generally preserve deformation at another pose; the prior Mando 31.8mm defect is not waived. Per-pose `originalSkinInputs` supplies original bind matrices, source reference bone matrices and raw original position/normal hashes. Given a reference-skinned exported vertex, original raw mesh position is recoverable by:

```text
K(vertex) = sum(weight * sourceReferenceActorBone * originalBind)
raw = inverse(K(vertex)) * inverse(N) * exportedPosition
```

That weighted inverse is per vertex; replacing it with a single bone inverse is wrong. Measured raw position recovery max is 1.164e-5 mesh units over these records; retain the per-renderer error. This package supplies the inputs and a tiny visual restoration example, not 351 rewritten GLBs or dynamic-skin approvals. The existing corrected Mando package remains a separate exact hash.

## Own poses and precise limits

`poses/<modelKey>.json` pins the exact legacy sidecar, exact own Animator/Avatar/controller, clip ID/tree hash, source states/feetIK and original time-zero channel inputs. Humanoid records retain all 95 muscles, RootT/RootQ, body-relative goals, direct TRS and unresolved direct binding CRCs. Direct clips stay direct, even on a rig that also has a Humanoid Avatar. The primary's 218 Humanoid distinction is preserved (217 have own-origin proof here; the other is in the unresolved group). No patron-to-unrelated-rig retarget is approved.

Original streamed channels are accepted only at an exact authored zero key or held constant. Dense float32 interpolation uses the previously proved native branch; this is not a claim that the sparse Hermite sampler is proved for arbitrary times. Original constant values remain unchanged. The bounded offline original Unity arithmetic calls use the exact Avatar, default single-state feet preparation/IK and full Avatar remap, resetting private VM memory between rigs. Native DLL bytes are never loaded by Windows and no game process runs. Engine/module hashes, entry RVAs and qualifications are pinned in `source/verification.json`.

The reused native evaluator drives the first **55 body muscles**, leaving fingers at Avatar defaults; all original finger input muscles remain in `sourceZero` for an owner adapter. Generic source channels are separate. Thus “nativeSingleStateEvaluation” means recovered body/default-finger or direct output at zero under that explicit state policy; **not full Animator, finger, graph, blend or loop parity**. A complete direct-binding flag means all generic CRCs resolved, not a general whole-character pose certificate. `legacyFirstKeySnapshot` is copied legacy input for comparison, never independent correctness evidence.

Remaining precise source gaps:

- `calkestisscrapper`, `ig11_nurse`, `jabba_gl`: pinned idle name absent from exact own controller.
- `palpatine_gl_pre`: original own pointer cannot dereference path ID zero.
- `captaindrogan`, `enfys`, `nightsister_zombie`: zero streamed sample is not an exact authored key/held constant; sparse sampling proof still required.
- 70 evaluated records retain unresolved generic path CRCs in the own Avatar naming table. Their input values/CRCs are preserved; do not silently discard them for a natural-pose claim.
- Dynamic legacy skin, clip-driven fingers and full graph/time behavior require their separate validation. Static original prefab geometry and source-unit basis remain available for **all 351** despite these pose conditions.

## Small provider contract

`assets/roster-room-source-evidence/provider-evidence.js` is dependency-free and owns no mixer, listeners, scene objects, network requests or accounts. It validates pinned catalogue bytes, source formulas and transforms. Its callbacks match the transferred primary provider:

```js
const evidence = await createRosterSourceEvidence({
  catalogueBytes, // intact catalogue.json bytes; SHA pinned by the module
  parent: {
    verified: true,
    basisId: 'unity-prefab-authoring-units-v1',
    roomMatrix: explicitPositiveUniformStageMatrix, // column-major 16 values
    sourceRef: 'owner-defined native-unit roster stage, version ...'
  }
});
// Existing primary provider options:
// referenceFor: evidence.referenceFor, semanticFor: evidence.semanticFor
// Keep its exact GLB/sidecar SHA checks and pose admission checks enabled.
// evidence.poseEvidenceFor(scope) gives separate conditions and pinned inputs.
// evidence.dispose() invalidates callbacks; never disposes shared models.
```

Scope is `{definition, modelKey, modelSha256}`; optional `sourceBundleSha256` / `avatarTreeSha256` also reject substitutions. `verifyModelBytes(scope, bytes)` checks actual model bytes. `referenceFor` returns the exact primary `verified/unitBasisVerified/forDefinition/forModelSha256/nativeActorId/nativeActorMatrix/roomMatrix/sourceRef` shape. It returns no ownership. A wrong hash, UnitDef, source, Avatar, altered catalogue, nonfinite/sheared/reflected/degenerate parent or use after disposal fails closed.

`semanticFor` assumes the primary has checked full GLB SHA, then matches pinned source position signatures without relying on loader-renamed mesh labels. Three models contain repeated identical prop meshes; identical full position hashes and probe semantics permit their equivalent classification. Conflicting signatures reject. Pattern overrides disable the provider's broad fallback bone regex in favor of explicit source probes. The callback creates only small temporary Sets.

Do not set blanket `provenance`/`poseSnapshotFor` truth values from these scale receipts. Own-origin proof and original source-zero input support must be consulted per record. A source pose/skin adapter can consume the supplied native inputs independently of scale. Primary's current provider must retain or improve those genuine pose conditions; a missing idle must not be mislabeled `native-unit-basis-evidence-unavailable`.

## Reproduction and validation

No root build or application server was run. Set `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `UV_THREADPOOL_SIZE=1`. The installed cache, `work/python` and existing audited math dependencies are read-only prerequisites for source replay.

```text
python tools/roster_room_source_evidence_bootstrap.py
node tools/roster_room_source_evidence_bindings.mjs
python tools/export_roster_room_source_evidence.py
python tools/roster_room_source_evidence_pose.py
python tools/roster_room_source_evidence_catalogue.py
python tools/roster_room_source_evidence_report.py
node --test --test-concurrency=1 tests/roster-room-source-evidence.test.js
python -m unittest discover -s tests -p test_roster_room_source_evidence.py -v
```

The complete serial source recovery already verified 351/351. Focused Python tests freshly reread human/short/droid/tall/Malak sources and original skins, then independently repeat Humanoid Han and direct BB8 source-zero recovery. Node tests check every supplied exact model/idle identity and all 351 primary scale contracts; malformed/substitution/lifecycle tests and renderer/pose coverage checks pass. Catalogue regeneration must yield the module's pinned SHA; updating evidence requires a deliberate new pin.

Isolated GET-only loopback fixture: `work/roster-room-source-evidence/serve.py`, port 5197; only fixture/evidence/original avatars/Three assets are served. Skill client uses `actions.json`, two iterations toggling Space. Final reviewed evidence is `visual-proof/shot-0.png` (recovered source-zero/original-skin example) and `shot-1.png` (original prefab reference), with exact state JSON. Both use the same fixed camera, unit conversion, light and actor positions. Han/Vader/Yoda/Malak apply recovered zero inputs; R2/B1/Zeb retain explicit reference fallback because direct bindings are incomplete. Human default fingers, unexported unweighted Avatar nodes and lack of full graph parity are stated in fixture output. Mesh normals are recomputed solely for the visual unbake demonstration; original normal hashes are preserved. No joint edits or ground offsets are fitted. Final run had no page/console errors and only local static GETs. The first MIME setup and missing unused Avatar-node fixture errors were corrected; their diagnostic outputs are not the final evidence.

## Inventory and handoff

- `assets/roster-room-source-evidence/catalogue.json`: 351 exact model receipts, common recipe, definitions, anatomy, source hashes and independent pose conditions.
- `assets/roster-room-source-evidence/poses/*.json`: 351 own-source input/limitation records; no duplicated GLBs/textures.
- `assets/roster-room-source-evidence/source/*`: pinned primary identities, bindings, member hashes, recipe and verification facts.
- `assets/roster-room-source-evidence/provider-evidence.js`: small validated provider adapter.
- New source exporter plus `tools/roster_room_source_evidence*`: serial recovery, pose input evaluation, catalogue, provenance report and metadata bootstrap.
- Two focused test files, this report, bounded fixture/actions, reviewed frames/state, source recovery logs and pinned account-free metadata archive under the owned work path.

This milestone supplies catalogue-wide source-unit evidence, not a one-character room or a declaration that the user's full assembly UI is complete. Primary integrates account/union ownership, Light/Dark groups, height ordering, pose admission, stage transform and hosting. All owned browser/server processes are stopped at handoff. Pre-existing `output/owned-poses-v2/` remains untouched.
