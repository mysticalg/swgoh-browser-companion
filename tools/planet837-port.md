# Unintegrated original planet837 port

The two parent modules translate only original _HOLOGRAM_ON VS2/PS6 for
renderers3498/3679/3799. They do not enable these objects, alter an account,
install a clock or modify immutable assets. No production caller is added.

attachModernPlanets({room,THREE,resolveAsset,fetcher,signal,getFrame}) requires
the existing cached-room's fast isDisposed() probe. Call update(seconds)
from the existing room clock, and dispose() before native room teardown.
The three source geometry/material bindings and every consumed PNG are
hash-admitted. All eight PNGs are decoded into this adapter's own textures.
Ambient nativeTextureId tags, even duplicates, are not pixel provenance and
are ignored. Preexisting textures and original materials are never disposed.
The adapter restores only its own still-current hook/material substitutions.
If a later owner edits the replacement material array in place, disposal
preserves foreign changed/added slots. It restores slot0 only if that slot is
still its own material, and restores the original whole array identity only
when the replacement still contains exactly the one owned slot.
The original material-array slots, length and property descriptors are
snapshotted before asynchronous acquisition, and rechecked before installation.
An in-place source-array change while awaiting an image rejects attachment
atomically and preserves that later owner's array/hook changes.

The source-exact sampler contract is deliberate: original aniso1, raw color
space, one-level point/bilinear repeat. Later changes to sampler/image/default
bytes reject before uniform commit. The parent's High texture-filtering pass
currently raises anisotropy on all uniform textures. Before any integration,
the parent needs an explicit837 native-sampler opt-out/provider policy.
Preexisting High-mutated textures are ignored. This module never repairs or
mutates a shared texture to accommodate that policy.

The geometry proof deliberately retains in-place writes:4120 Float32 values
plus2304 indices per visible draw, at most19272 scalar comparisons per frame
for all three planets, plus fixed reference/group checks. This is a source
work bound, not measured browser time. No version-only shortcut silently
weakens the direct-array-mutation check. Measure this bounded cost separately
before future integration/performance decisions.

getFrame({object,renderer,camera,time,derived}) is synchronous and must return:

```js
{
 policy: 'APP-explicit-review', // or 'parent-supplied-native-frame'
 provenance: 'Specific caller source; say when active Home lighting is unknown',
 coordinates: 'Unity-local-LH/column-major/D3D-clip01',
 named: {
  ...derived.named, // source matrices/camera/time/projection/physical viewport
  _LightColor0: [/* four finite numbers */],
  _WorldSpaceLightPos0: [/* four finite numbers */],
  glstate_lightmodel_ambient: [/* four finite numbers */],
  unity_SHAr: [/* four */], unity_SHAg: [/* four */],
  unity_SHAb: [/* four */], unity_SHBr: [/* four */],
  unity_SHBg: [/* four */], unity_SHBb: [/* four */],
  unity_SHC: [/* four */]
 }
}
```

There is deliberately no default lighting. nativeActiveLightingVerified and
nativeFinalTargetVerified remain false. Complete current frame values are
validated/copied before a material's uniform arrays are committed; later
material failure does not undo a previously completed draw.

Source selection, native literal words and the independent register oracle
live in planet837-dxbc-oracle.mjs. It decodes pinned original SHDR tokens,
not GLSL equations or rounded disassembly text. Its arithmetic model documents
FMA/dot/transcendental tolerance; a passing CPU test is not a GPU/parity claim.
The two binary fixtures are exact original selected DXBC containers.

Run only the focused offline checks:

```text
node --test tests/modern-cantina-planets.test.js tests/modern-cantina-planet-oracle.test.js
```

The prepared tests/fixtures/planet837.html GPU oracle is for a separately
authorized controlled browser run. It must pass before native-raster claims.
It owns its diagnostic renderer and releases resources; production code does
not add a renderer. Its explicit synthetic review lighting does not establish
the running native Home buffers.

Visibility remains a separate account-bound decision. Native state400
(Galactic War) selects the three planets, while401/402 select Conquest
containers. Current level85+ Conquest window/expiry proof is absent from
Smart's cached results. Missing data must stay unknown; this port does not
weaken that fence or add a GetEvents request.
