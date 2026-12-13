# Original Modern hologram programs 687 / 821

Base `c516481b267bdc3db0229d23c7f1b603477ed70d`, branch
`codex/cantina-modern-hologram-shaders`. **Both original programs are implemented**
for all **69 pinned material/draw bindings**: 687=35, 821=34, 35 materials,
31 original texture dependencies. The authored camera currently draws five of
them (both programs); inactive scripted content is not fabricated or activated.
This package neither changes Modern/Classic selection nor integrates/deploys the app.
Manual battles remain paused. No authentication, account or game calls were made.

## Parent import/lifecycle

```js
import {createHologramFactory}
  from './assets/cantina-modern-hologram-shaders/factory.mjs';

const holograms = await createHologramFactory({
  THREE, sourceBytes, signal: roomAbortSignal,
  outputContract: 'source-raw-gamma',
  textureProvider: acquireVerifiedNativeTexture,
  drawContext: (object, camera) => ({
    objectToWorld, worldToView, nativeProjection, rasterProjection,
    cameraPosition,
  }),
});
const lease = await holograms.attach(room.root);
// Existing parent frame only. No new clock, renderer or scene loop:
holograms.update({nativeTime: nativeTimeVector, width, height, projectionSign});
// Parent renders its existing scene/camera.
// Temporary removal/reentry:
lease.release(); // restores original materials/arrays and render order
const nextLease = await holograms.attach(room.root);
// Final teardown or room variant switch:
await holograms.dispose(); // detaches immediately; await all texture releases
```

`factory.d.ts` is the small injection contract. No Three import, renderer, context,
scene, camera, mixer, account provider, fetch, timer or RAF is created by the factory.
Parent supplies the existing verified source geometry/hierarchy, native matrices,
texture cache/resolver/fetch, current source `_Time`, viewport and camera. Freeze
parent native time while hidden; nothing advances internally. Abort detaches
installed materials and rejects stale pending admission. Await `dispose()` for
texture-provider leases, including pending work, to settle. Dispose is idempotent.
Module-wide object ownership rejects competing factory attachments; admission is
transactional and rechecks original slots after asynchronous loading.

The parent should mark original draw objects with `userData.nativeRendererId`
(same pinned source string as b904), and original slot materials with
`userData.nativeMaterialId`. Only exact receipt-listed slots are replaced. Position,
normal, UV, semantic uint32 indices and selected submesh groups are hashed against
the original export recipe before admission. Arbitrary same-ID/lookalike/skinned
geometry is rejected. Material-array references are restored when otherwise
unchanged; concurrent non-target slot replacements are preserved. Releasing does
not dispose original materials, shared textures, geometry, skeletons or images.
Parent should still end this material lease before replacing target slots itself.

Texture provider signature: `async (meta,{signal}) =>
{texture,pngSha256,release()}`. It must verify actual bytes from its immutable
cache against `meta.pngSha256`, and retain a shared texture lease. All31 source
textures have one mip, zero bias, native point/linear filtering, Repeat/Clamp U/V.
Factory checks those flags, `NoColorSpace`, and `flipY=false`; it never mutates them.
The immutable loader's PNG→ImageBitmap recipe is `imageOrientation:'flipY',
premultiplyAlpha:'none',colorSpaceConversion:'none'`, then Texture.flipY=false.
No texture is duplicated in this package. Paths/hashes/sampler settings are in
`source.json`; a private asset resolver may serve them from the existing Modern
asset namespace. Three null material textures are valid: shader defaults explicitly
say **white**. Only that proved default is implemented as literal white samples,
without inventing a texture or incorrectly treating null as transparent black.
The injected signal is relayed by a private AbortController: dispose cancels pending
loads even without an external signal. Providers must honor it; stale successful
returns are released without attachment.

## Coordinates and engine inputs — explicit boundaries

* `objectToWorld`: original Unity object→Unity world matrix, before parent room
  reflection/stage conversion. Static batch objects use their original exported
  geometry frame; do not reapply the named node transform to baked world vertices.
* `worldToView`: the actual source Unity world→native view matrix, in original
  units. View-space distortion makes a silently rescaled matrix visibly wrong.
* `nativeProjection`: original/native projection for ComputeScreenPos. Its XY/W
  must represent the actual source view and projection convention.
* `rasterProjection`: maps **that same native view** into the parent's current
  OpenGL clip coordinates; accommodates its stage/camera/backend conversion.
  Parent owns Z convention and camera/stage mapping. No global camera/fog/output
  setting is modified, and no room/unit scale is introduced here.
* `cameraPosition`: explicit Unity-world source camera point. Normals use the
  original object linear matrix, **not inverse transpose**; this is the actual
  compiled program even under nonuniform scale.
* `nativeTime`: exact four-vector `_Time` from parent. VS reads `.y`; PS reads `.x`.
  No wall clock/epoch is invented. Fixture explicitly supplies `[t/20,t,2t,3t]`
  as its review input, not a capture of the running game's clock.
* `height`: actual source `_ScreenParams.y`, physical target pixels, not CSS size.
  Width is retained in the frame contract but these programs don't read it.
  `projectionSign` is explicit `_ProjectionParams.x` (+1/-1). No unproved current
  render-target sign is silently selected by the library.

Fixture uses one source Z reflection and the immutable authored camera; its explicit
source view/matrix mapping is shown in `fixture.mjs`. It supplies sign+1 and a
forward 0..1 native-depth review projection; pixel equations use only XY/W. This
does not prove native reversed-Z/backbuffer setup. Parent must supply its verified
native/raster mapping rather than copy review assumptions for an unrelated camera.

## Exact native equations and render states

Let `t = _Time`, `E = _EffectBlend`, `H = _HoloColor`, `T = _Tint`.
Both programs transform original vertices to native view, then apply:

```text
view.x += sin((_MorphFPS*t.y)*view.y) * (1/32) * _MorphAmt * E
clip = nativeProjection * view
screen.xy = .5 * [clip.x, clip.y*projectionSign] + .5*clip.w
screenUV = screen.xy / clip.w
mainUV = uv * _MainTex_ST.xy + _MainTex_ST.zw
```

Rim is computed **per vertex**, then perspective interpolated. Input vertex COLOR
is not used despite its declaration in the native signature. `_RIM_OFF` omits the
normal/camera calculation entirely. On:

```text
edge = 1 - abs(dot(normalize(camera-worldPosition),
                   normalize(objectLinear*normal)))
rimRGB = 2 * (edge*H.rgb) * H.a * exp2(log2(edge)*_RimPower)
```

No fitted Fresnel coefficient, inverse-transpose substitution, clamped edge or
new normal map is added. Actual named parameter blobs pin `_RimPower` byte64 in
Globals and `_WorldSpaceCameraPos` byte64 in UnityPerCamera. They are not guessed
from a shader name/property resemblance.

```text
base = Main(mainUV) * T
base.rgb *= 2
slow = Scan(screenUV.x, 2*screenUV.y + 3*t.x).rgb
fast = Scan(screenUV.x, .2*screenUV.y + 100*t.x).rgb
effectRGB = 1.5 * (fast*.25 + base.rgb*H.rgb + slow*H.rgb + rimRGB)
out.rgb = base.rgb + E*(effectRGB-base.rgb)
q = screenUV.y * height * .25
stripe = floor(2 * sign(q)*fract(abs(q)))
```

687 alpha is `(1-E+stripe)*_TransparencyAmt`; it deliberately ignores Main/Tint
alpha and is **not clamped by the shader**. 821 alpha is
`clamp((1-E+stripe)*_TransparencyAmt,0,1)*base.a`. Tests retain >1 float alpha
before normalized-target blending for687. There is no `_AlphaTex`, alpha cutoff,
discard, input vertex-color modulation, scan ST, fog, lighting, skinning, bloom or
final output transfer in these compiled programs. Legacy saved material fields
and invalid keywords are not mistaken for active features.

| Native state | 687 | 821 |
|---|---|---|
| RGB and alpha blend | SrcAlpha / OneMinusSrcAlpha, Add | same |
| Depth test | semantic LEqual | semantic LEqual |
| Depth write | on | off |
| Cull | back faces | none, **one** two-sided pass |
| Polygon offset | 0 / 0 | −1 / −1 |
| Alpha-to-mask / color mask | off / RGBA | same |
| Queue | Transparent3000 or exact material override | same; source overrides3100/3101 retained |

Three's default two-pass transparent DoubleSide ordering is explicitly disabled
(`forceSinglePass=true`) to preserve the native cull-off pass. Stencil is source
Always/Keep. No unrelated root material/output state is edited.

## RGB/output contract

Texture samples and saved color vectors remain **raw RGB floats in the authored
Gamma arithmetic domain**. Source ShaderMaterial writes them without
`colorspace_fragment`, tone mapping, extra exposure, fog or postprocessing. It does
not construct Three.Color from authored tints, which would invite conversion.
Both RGBA output equations are the recorded native D3D11 instructions.

Immutable f712 proves authored PlayerSettings Gamma=0, source lightmap decoder5
and raw native fog packing. That is **not** proof of the active game's HDR/render
target/backbuffer transfer or post stack. Primary owns its global SRGB review,
actual-reference comparison and final output. Explicit `source-raw-gamma` admission
means these fragments perform **no further encoding**, not that every possible
canvas/target interprets raw bytes identically. Never silently wrap them in another
linear→sRGB operation to match a screenshot.

The numeric test exposed the distinction: Three's clear-color path encodes its
working-space Color for the SRGB default canvas, while this source ShaderMaterial
writes raw values. The test verifies that clear bytes against Three's explicit
conversion, then uses those actual destination bytes in the native alpha-blend
oracle. PNG checks compare presented pixels, not just a float target. No global
renderer output setting is changed to conceal that boundary.

## Source provenance and independent proof

Read-only foreign assets are pinned to
`62c7be0242de0be364b8dd7014bdfa59949ff4d2` via `git show`, never active working files.
Original room/runtime dependencies include immutable1e21851/b904; this package
does not run any foreign exporter entrypoint. Scene-spec SHA256:
`aa715118ac31d1cc748de516a9422d5859a219970299edff22589d33e4e6acd1`.

Installed `resources.assets` SHA256:
`83f0811ad9222b45c80dcdbd022dbea468d106127a62a68efea34fe3ebb121b2`.
Installed raw shader objects must byte-match the immutable extraction:

* 687 `Custom/Holo/Holo Unlit(No Lightmap)` serialized SHA
  `617ea48d7c0687daf50f144740fc3be7da10367f827e21bcde69975ab1adc914`.
* 821 `Custom/Holo/Holo Unlit Alpha(No Lightmap)` serialized SHA
  `932f812a1a20a7615ec49bbdaf440797f0fdbbb824a5187b3d807be06994f646`.

Eight original DXBC containers and their Windows native D3DDisassemble listings
(text trailing whitespace removed, LF line endings; original DXBC bytes unchanged),
eight parameter blobs, original ShaderLab parsed form/materials, sampler/texture
hashes and geometry/index/submesh proofs are included. VS programs are identical
between687/821; rim-on/off PS programs differ in the alpha calculation. Only these
valid keyword variants are admitted; stereo, replacement geometry, runtime property
overrides without a new receipt and unsupported future sampler states fail/are out
of scope. All current69 records pass, none is silently marked supported fallback.

Independent register-machine execution of the actual disassembled instructions
implements f32 arithmetic, swizzles/masks, sample, sincos, dot/rsqrt, log/exp,
signed fraction/conditionals and floor. It is not a second hand-written copy of the
high-level formula. Four variant fragment checks at16 pixel inputs match the GPU
to **1.19210e-7**; eight vertex probes match to **5.96047e-8**, including nonuniform
object scale, rotated view, nonzero view-space morph and both projection signs.
Transcendental/FMA driver bit parity is not asserted; gate3e-5 is explicit.

Presented default-canvas alpha blends agree with native instruction outputs within
one byte, and the actual64×64 PNG checks those pixels. Full source-scene PNGs use
unchanged b904 base material pipeline, source camera and explicit LM5/fog-null review
inputs. At fixed t0: **31,823 changed pixels**, all inside source hologram regions;
**808,978 non-target controls have byte difference0**. Releasing restores the whole
fallback frame with byte difference0. At1.5s, 40,125 pixels change from native t0
(includes existing room animation). ROI crops for687 planet and821 lock retain
exact displayed bytes. No Jyn/MonCal/operator identity assignment is made.

Native factory diagnostics:69 admitted, five currently visible source draws;
31 texture leases released, no shared texture disposed. Parent scene cleanup:
354 geometries,401 base materials,175 textures/images,9 skeletons, all released.
External/non-GET requests and browser errors:0. No duplicated GLBs or room textures.

## Inventory, checks and limits

New `assets/cantina-modern-hologram-shaders/`: factory+types, source receipt and
compiled/parameter/assembly evidence. New tools: `_source.py`, `_browser.mjs`,
`_visual.py` prefixed `cantina_modern_hologram_shaders`. Focused Node tests live in
`tests/cantina-modern-hologram-shaders.test.js`. Work contains one fixture, independent
instruction interpreter, GPU/canvas tests, full frames/ROI crops and JSON reports.

```powershell
python -B tools/cantina_modern_hologram_shaders_source.py
node tools/cantina_modern_hologram_shaders_browser.mjs
python -B tools/cantina_modern_hologram_shaders_visual.py
node --test --test-concurrency=1 tests/cantina-modern-hologram-shaders*.test.js
git diff --check
```

Serial, low-thread, one isolated Chrome and GET-only loopback server, closed in
`finally`. Compiled receipt pin rejects source drift on regeneration. No root build,
live deployment/account/game process/auth work. Old actor packages are unchanged.
Other worker's Custom/Env/Additive Cull and renderer3695/3723 are absent from this
binding set and untouched. Primary retains Modern default/Classic selection,
lighting/fog/material integration, actual live reference/output proof and hosting.
