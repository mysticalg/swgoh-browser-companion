# Native actor unit conversion

`cantina-native-scale.js` provides an evidence-scoped positive **outer** scale
contract. It does not resize the room or original native NPCs, fit a target
height, modify a rig or animation curve, load assets, update rendering matrices,
or claim a retargeted walk is correct. Integration remains with the primary
owner.

## Formula and held evidence

The owning read-only evidence is `docs/cantina-world-scale-audit.md` and
`tools/audit_cantina_world_scale.mjs`. The original NPC exporter preserves its
native matrix with `normalize=False`. The inspected standing native actor's
authoring Y scale is2.752976417541504 and the actual room scale is0.72, giving:

```text
R = nativeActorScaleY × actualRoomScaleY = 1.9821430206298827
K = R / abs(originalExportRootScaleY)
```

`K` belongs at a separate positive uniform placement wrapper. The exact inner
export normalization remains in the original rig. Dividing by its original
factor restores source units, then `R` places those units in the verified room
reference. No anatomical height is used to calculate `K`.

| Audited exact model | Export factor S | Approximate outer K |
| --- | ---: | ---: |
| Vader | 0.900068259 | 2.202214110 |
| Jedi Consular | 0.948272761 | 2.090266749 |
| Han | 0.935426540 | 2.118972401 |
| Visas Marr | 1.026291368 | 1.931364797 |

Those rounded factors are explanatory references, not a fallback catalogue.
Use the actual measured loaded root factor, not a rounded table value. Smaller
native bodies retain their source proportion even when an earlier exporter
normalized their render bounds to the same nominal height. These units are not
claimed to be human metres or a fixed posed height across an animation.

## Construction: exact source and model-scoped reference

```js
const contract = createNativeScaleContract({
  source: {
    verified:true, normalized:true, definition, modelKey, modelSha256,
    nodeName:actualLoadedNormalizationRootName,
    scale:actualExportRootSignedScale,
    sourceRef:measuredExportRootEvidence,
    // Required only when exactly one original signed axis is negative:
    reflection:{verified:true, axis:observedNegativeAxis,
      policy:'preserve-inner-export', sourceRef:handednessEvidence},
  },
  reference: {
    verified:true, unitBasisVerified:true,
    forDefinition:definition, forModelSha256:modelSha256,
    nativeActorId:actualNativeReferenceActor,
    nativeActorScale:actualNativeAuthoringScale,
    roomScale:actualRoomScale,
    sourceRef:modelScopedNativeUnitBasisEvidence,
  },
});
```

Reference actor/room inputs may instead use `nativeActorMatrix` / `roomMatrix`
as column-major arrays or Three Matrix4 objects. When both scale and matrix are
provided they must agree. The measured Y basis length is retained, allowing the
small uniform-magnitude float32 differences present in the actual native matrix.
No missing reference, `human` family label, universal1.75 target, portrait or
model availability list can establish this contract.

The caller must supply verified unit-basis evidence for the exact definition
and model SHA. A Vader-scoped humanoid reference cannot be reused for Yoda or a
droid. This helper cannot independently authenticate a caller's evidence flag;
the loader/audit owner must bind it to real native source observations. Missing
or unsupported model-specific references remain explicit errors.

`contract.metadata` is an immutable serializable receipt containing exact
identity, evidence references, signed source scale, handedness, actor/room
factors and `outerScale` / `[K,K,K]`. The complete contract also provides unit
conversion functions. Reconstruct a contract from reviewed evidence after
serialization; a bare metadata object is not a validated executable contract.

## Reflection, placement and validation

Original exported roots such as `[-S,S,S]` retain that transform unchanged.
Negative source axes require a matching explicit preserved-handedness receipt;
multiple negatives or an unidentified/reflected-ambiguous basis are rejected.
The observed signed axis describes the export/decomposition representation,
not permission to invent another mirror operation. The outer factor is always
positive. No helper flips an axis to make a matrix pass.

```js
assertNativeSourceNormalization(actualNormalizationRoot, contract, {
  modelSha256:sha256OfActuallyLoadedBytes,
});

// Primary owner applies K at its separate wrapper, updates matrixWorld, then:
assertNativeScalePlacement(actualPlacementWrapper, contract);
```

The source assertion checks the exact loaded normalization-node name, byte
receipt and original signed scale (or the authoritative local matrix when
matrixAutoUpdate is false). It never changes the inner normalization. The
placement assertion requires world magnitudeK, an affine orthogonal positive
uniform basis, and level yaw. It rejects miniature/unit placement, tilt, shear,
reflection and nonuniform/negative local ancestry even when another ancestor
numerically compensates it. Matrix4/array inputs can be checked directly;
Object3D inputs additionally validate their ancestor chain. Callers must update
world matrices themselves; validation is read-only and cannot repair a stale
matrix or animation pose.

For a nested positive uniform parent, the wrapper's local scalar may need to
account for that parent: the required **world** scalar at the wrapper isK.
Do not double-apply the0.72 room conversion. If the wrapper sits under the
existing unit-scale avatar root, its local scalar is simplyK.

`assertNativeScaleReference({roomWorldMatrix,nativeActorWorldMatrix},contract)`
optionally validates that the original positive authoring/reference basis is
unchanged: room magnitude is the declared room factor, and the native actor's
world magnitude isR. The actor matrix here already includes the room factor.
If sampling an original GLB inner root with exporter reflection, do not strip a
sign to force it through this positive-reference check. Supply the held native
positive authoring matrix combined with the actual room transform, or report
that unsupported handedness explicitly. This check never resizes a native NPC.

## Consistent local/world units

Here `local` means the **export-normalized actor/template coordinate space**,
after its inner hierarchy has been evaluated and before the outer placement.
It is not an arbitrary individual bone's local space.

| Helpers | Conversion |
| --- | --- |
| `toWorldLength` / `toLocalLength` | Multiply/divide byK |
| `toWorldSpeed` / `toLocalSpeed` | Multiply/divide distance per second byK; clip times do not change |
| `toNativeLength` | Divide export-local length byS |
| `nativeToWorldLength` | Multiply original native length byR |
| `toWorldContact` / `toLocalContact` | Convert declared soleTolerance, maxCorrection and/or penetrationTolerance |
| `toWorldFootprint` / `toLocalFootprint` | Convert measured radius and optional complete minX/maxX/minZ/maxZ |
| `toWorldPoint` / `toLocalPoint` | Apply/invert validated placement yaw, translation and uniform scale |

Contact tolerances and footprint radii must convert with the sameK as the body.
For example, the existing0.15 local correction limit becomes0.15×K world units.
The actual scene floorY is already world-space: contact conversion deliberately
rejects floorY rather than scaling/lifting the floor. Speeds scale in distance,
not animation time; this helper never changes animation curves/time scale.

Collision footprints must use the maximum verified **body/weapon/prop-inclusive
swept envelope** across admitted clips, then convert that radius byK. Anatomical
measurement below excludes props for height; that is not permission to exclude
them from collision clearance. Optional footprint bounds remain in placement
axes before yaw; the navigation owner still applies its real route/orientation
and swept-collision policy. No navigation coordinates are invented here.

Point helpers accept arrays, typed arrays or Three-compatible Vector3 objects
and return detached immutable arrays. Apply them to already-evaluated semantic
head/sole points in the pre-wrapper coordinate space. A point already obtained
from a bone's final getWorldPosition is world-space and must not be scaled again.
All input/output numbers must remain finite; negative distances/tolerances,
invalid footprints and overflow are rejected.

## Anatomical measurements without weapon bounds

```js
const measurement = measureAnatomicalSamples(evaluatedSamples, {
  verified:true, modelSha256, sourceRef:verifiedProbeEvidence,
  space:'export-local', // or 'world' for an already-world-space diagnostic
});
```

Samples have `{point:[x,y,z],role:'anatomy'|'prop'|'effect',part}`. Verified anatomy
parts are `sole`, `head` or `body`; labels must come from real skin/joint/probe
semantics, not an assumed humanoid mesh name. The helper takes the lowest sole
and highest head/helmet point, with a semantic head anchor. Props/effects are
excluded from all anatomical bounds; raised hands marked body cannot inflate
sole-to-head height. At least one sole and head with positive separation are
required. Missing droid/small-species probes remain unavailable, without a
full-renderer bounding-box or universal-height fallback. Samples are capped at
200,000 points. This function measures a sampled pose; it does not derive scale
or certify an animation, native IK, contacts or retargeting fidelity.

## Focused verification and primary integration

```sh
node --test tests/cantina-native-scale.test.js
```

16 tests pass: known formula/matrix factors, smaller source proportions,
semantic weapon/effect exclusion, local/world contact/footprint/speed/point
round trips, source/hash/reflection validation, original-reference preservation,
invalid/sheared/compensated transforms and immutable skeleton/geometry/keyframes.
The Three fixtures are offscreen math only; no source assets are regenerated,
no RPC/DOM/job/deployment action occurs, and no rendered-scene parity is claimed.

The primary owner must wire the wrapper and scale-aware existing motion/contact
admission coherently. Current guards that demand world scale1 must be adapted
to this declaredK without weakening exact rig/curve/contact checks. Enlarged
collision radii, reservation clearances, route speed, sole correction limits,
head anchors and placement choices must all use the same conversion. Original
room/NPC transforms remain untouched. Revalidate actual placements and native
poses in the served scene; the separate audited crossed-arm/retarget-basis
defect is not repaired or excused by a correct scale conversion.
