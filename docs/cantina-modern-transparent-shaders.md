# Original Modern transparent shaders: bounded, conditional delivery

This package recovers original `resources.assets:757` **Custom/VFX/AdditiveSeparateAlpha** and `:777` **Custom/VFX/AlphaBlendedSeparateAlpha**. It is **not a completed fix for the visible white arena/table patch**. No base material/runtime/main file, output policy, exposure, source texture or live app was changed.

## Exact source and input boundary

`assets/cantina-modern-transparent-shaders/source.json` pins the immutable Modern scene-spec hash, original installed resources hash, both serialized shader hashes, 24 original D3D11 programs and their disassembly, 11 native materials, seven original texture references, and 42 exact renderer/material/submesh bindings (26 additive, 16 alpha-blended). The source extractor verifies the installed shader bytes against the existing immutable `.unity-shader.bin` objects and the installed original mesh bytes against their existing native hashes. It writes only this new package and keeps the installation read-only.

The current metadata has no active material keywords. The translated branch is each shader's **first subshader, non-soft-particle** program. Shader757's other particle/fog subshaders are retained as original evidence but are not silently selected. Their fog/depth/particle inputs are not fabricated. Original active Unity subshader selection is not a captured live-render claim.

Both first-subshader vertex programs explicitly read TEXCOORD1. Shader777 also reads vertex RGBA. The **actual installed** `level2:16` combined mesh and `unity default resources:10210` Quad have channel5/UV1 and channel3/COLOR dimensions zero. The exported package is not simply missing data that these two meshes contain: the independent original channel metadata is retained in `nativeInputChannels`. Unity's native absent-channel/default-stream initialization or a properly associated actual vertex-input capture is the missing dependency. UV0 is not substituted for UV1, and white is not invented as the native vertex color.

The native fragment equations are:

- 757: `outRGBA = (MainRGBA × AlphaTex.red) × (TintRGBA + TintRGBA)`, then `SrcAlpha, One` blending.
- 777: `C = MainRGBA × (VertexRGBA × TintRGBA)`; `outRGB=C.rgb`, `outA=AlphaTex.red × C.a`, then `SrcAlpha, OneMinusSrcAlpha` blending.

Both use distinct Main/Alpha ST transforms, no depth write, LEqual depth test, CullOff and one native two-sided pass. The source subshader tag is **Transparent+1 (3001)**; an explicit material queue3000 remains3000. Both use `ColorMask RGB`, retaining destination alpha. Source output is raw Gamma-domain RGB without an added tone-map/color-transfer/fog/bloom chunk. The parent owns its final output contract.

## Adapter contract

```js
const adapter = await createTransparentFactory({
  THREE, sourceBytes, textureProvider,
  outputContract: 'source-raw-gamma',
  drawContext,            // same original object/view/raster-matrix contract as Holo
  vertexInputProvider,    // OPTIONAL; absent => explicit pending, not guessed values
  signal,
});
const lease = await adapter.attach(room.root);
```

`textureProvider(meta,{signal})` returns `{texture,pngSha256,release}` for the exact raw/no-color-space native texture with verified PNG hash, orientation, no-mip filtering and native U/V wrap. Shared texture/geometry resources are never mutated or disposed by the adapter. `drawContext(object,camera)` supplies finite original `objectToWorld`, `worldToView`, and parent `rasterProjection` Matrix4 values.

For the presently supported **constant missing-channel input** form, `vertexInputProvider(binding,{mesh,shader,signal})` returns `{verified:true,rendererId,materialSlot,meshSha256,shaderSha256,sourceRef,proofSha256,uv1:[u,v],color:[r,g,b,a]}`. Color is required for777;757 does not use it. This receipt must come from actual original stream initialization/capture. The synthetic fixture receipts in unit tests are explicitly labelled synthetic and are **not** native default evidence. Variable/per-vertex replacement streams are not certified by this constant-input adapter. Missing receipts leave the original draws intact with `native-missing-vertex-stream-context-unproved`; all42 real program bindings currently remain pending.

The separately callable `attachRasterState(room.root)` applies only independently known CullOff single-pass and RGB-only writes to the exact guarded original draws. It does **not** admit the shader programs or resolve missing inputs, and diagnostics count it separately as `rasterStateBindings`. In the tested actual room this raster-only correction changed **zero RGB pixels** and did **not** fix the white patch. Do not describe it as a brightness fix. Release this state lease before attaching a program lease to the same draws. No controller, renderer, status poll, animation loop or API is installed.

Native RGB-only writes use a per-draw lock/restoration around Three's boolean color-write abstraction. The parent begins with full RGBA writes; the original destination alpha survives the native draw. `object.onAfterRender` restores the mask and existing hooks. The adapter refuses competing owners and restores material slots, queue, hooks and flags on release. `restoreDrawState()` is available to the parent's render `finally` if an unrelated renderer exception interrupts a draw. `dispose()` restores leases, aborts pending loads and releases only owned materials/texture leases.

## Actual white-patch diagnosis

The original-room fixture reproduces the left table's white area. Its largest near-white component has9854pixels at approximately x17–349/y278–326 in the1280×800 authored review view. The closest ray hits are transparent quads3528/3699, material`sharedassets2.assets:139`/shader777, then3519/shader757. **Ray hits ignore texture opacity and are not causal proof.** Diagnostic visibility isolation leaves9909white pixels in the ROI with **all42 target renderers hidden**, so this family alone does not explain the patch. The next deeper hit is3482 `home_holotable_arena_surface`, material`sharedassets2.assets:4`, `Custom/Env/Lightmap, Emission and Fog`; hiding that individual renderer alone also leaves9908white pixels. Duplicate/underlying environment surfaces and actual draw ownership need further owner investigation before attributing a sole cause. Every diagnostic visibility toggle is restored; hiding geometry is not shipped as a fix.

## Checks and reproduction

```sh
python tools/cantina_modern_transparent_shaders_source.py
node --test tests/cantina-modern-transparent-shaders.test.js
node tools/cantina_modern_transparent_shaders_browser.mjs
```

Extraction requires the existing original installed revision, UnityPy, NumPy and Windows D3DDisassemble. It never edits the installed files. The five portable Node cases check all program hashes, geometry/submesh admission, exact absent-channel evidence, no-guess pending behavior, abort, competing owners, restoration/reentry and the separately qualified raster path.

The browser tool generates only ignored work files and serves allowlisted static source files on an ephemeral loopback listener. Four synthetic GPU cases (two shaders/two explicit UV1 inputs;16sample points) match the original D3D assembly interpreter with **zero fragment error**, and native blending/RGB-mask/destination-alpha checks have maximum error **4.48e-9**. Synthetic texture channels deliberately differ so RED alpha cannot pass as GREEN alpha. This is Float32 render-target arithmetic/blend proof, not audible, native missing-stream, live subshader or presented-backbuffer parity. The actual original room remains0shader admissions/42pending; all owned room resource counts return to zero, masks restore, and there are no browser errors/API/external requests.

Ignored `work/cantina-modern-transparent-shaders/browser-proof.json`, `source-room-conditional.png` and `source-room-raster-only.png` record the conditional result and negative white-patch isolation. No account data, sessions or private hosting address is included. No deployment or integration is performed by this package.
