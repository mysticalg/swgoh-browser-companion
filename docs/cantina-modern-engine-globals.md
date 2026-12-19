# Modern Cantina engine inputs

This independent evidence package resolves the **baked lightmap decoder to `[5, 1, 0, 1]`** for the pinned installed Modern room and authored Gamma project. The b904 shader translation consumes `.x`, so its supported multiplier is **5**. It also recovers original fog packing, two distinct authored fog profiles, and the game's save/apply/restore mechanism. **Which profile is active in the current home state remains unproved.**

The package does not modify the original scene, runtime, app, Classic room, actors, account state, navigation or hosting. Manual battles remain paused. No game process, helper, game/account API or credentials were used.

## Verified original evidence

All RVAs below are relative to the original DLL image base `0x180000000`. Exact original byte spans, file offsets, SHA-256 hashes, decoded instructions and file-backed RIP operand bytes are under `work/cantina-modern-engine-globals/native/`. Uninitialized BSS is deliberately rejected as source bytes; its addresses identify runtime storage, not captured values.

| Source | SHA-256 / identity | Evidence |
|---|---|---|
| `UnityPlayer.dll` | `3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324` | Original cache builder, decoder, shader upload, fog packer and registered Unity API pointers |
| `GameAssembly.dll` | `be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6` | Original `EnvironmentComponent` methods and named RenderSettings internal-call bindings |
| Installed Unity | `6000.3.27f2` | Pinned original BuildSettings version; no generic Unity-version constants substituted |
| `level2` | `593a38839dc94023ce60c446a4d54ad8696169f38ab1defcbb29373a9d5cb58d` | Original RenderSettings and LightmapSettings; root `env_home_pre` |
| `sharedassets2.assets` | `3c7193e57ffe713dff71b80eec1ec2372861007d5f07fd8f9365706804809917` | Lightmap object `222` |
| `globalgamemanagers` | `032b271e9b083fb5ff09867eee7652918904554434170b177cb43cae58d0f453` | PlayerSettings object `1`, `m_ActiveColorSpace=0` at file byte **1584**, object-relative **272** |

`catalogue.json` contains these sources, exact scene object offsets/serialized hashes, the native metadata hash and enum default-byte offsets proving `UnityEngine.ColorSpace.Gamma=0`, `Linear=1`, and the immutable scene-spec hash. The exporter reads only the PlayerSettings prefix through the selected field; it exports no unrelated settings or identifiers.

### Baked lightmap chain

1. Original registered `LightmapSettings.set_lightmaps` is UnityPlayer RVA `0x836f0`; its bridge reaches `0x1348780`. The installed internal-call name/function pointer tables prove the names and addresses, rather than relying on symbol guesses.
2. The update at `0x1348cc3` stores the color/direction/shadow triplets in the LightmapSettings object and calls cache rebuild `0x1347920`.
3. Cache rebuild uses `0x74d830`, which returns the object's `+0x20` cached data (or allocates it with an identity decode vector). It resolves the **first color lightmap**, reads its `+0x50` encoding and, only for a Linear project, `+0x54` texture color flag. Original texture serialization at `0x48f382` / `0x48f3bc` binds those offsets to `m_LightmapFormat` / `m_ColorSpace`. The identity initialization is not the post-lightmap-assignment vector.
4. `0x1347c94` calls original decoder **`0x41b5f0`**; `0x1347c9c` stores the resulting vector at cache `+0x10`. The original switch table maps encoding **2** to `0x41b64c`; its file-backed constant at RVA `0x1f9ae60` is float32 **5**, not an assumed 8 or a fitted exposure. Gamma project input suppresses the texture-color conversion branch. Offline execution returns **`[5,1,0,1]`**.
5. Upload at `0x3be32c..0x3be366` copies `[LightmapSettings singleton at 0x21f3bc8]->+0x20->+0x10` into the shader vector setter. Constructor `0x18160` binds its property storage `0x2156d50` to the original string **`unity_Lightmap_HDR`**.
6. Source pixel programs `resources.assets:796` and `:808` multiply lightmap **RGB × alpha × HDR.x**. They do not use HDR.y as an exponent. The exact programs remain in the unchanged b904 shader evidence.

The lightmap is `sharedassets2.assets:222`, `Lightmap-0_comp_light`, 1024×1024, native format **25** (BC7 in the extraction), **11** mip levels, `m_LightmapFormat=2`, `m_ColorSpace=1`, stream offset **2348224**, length **1398128**, original `sharedassets2.assets.resS`. The catalogue preserves sampler settings and original image/serialized hashes. The room has one color lightmap, no directional lightmap or shadow mask, `m_LightmapsMode=0`. The helper is guarded for this exact package and project, not arbitrary replacement textures.

The nearby dynamic-lightmap setup and reflection-probe decoder at `0x3687d0` are **different paths**. Their constants/intensity inputs are not evidence for the baked room multiplier. They are not substituted into this package.

### Fog and controller state

| Authored source | Enabled / mode | Start / end | Density | RGB, Gamma project domain |
|---|---|---|---|---|
| Scene RenderSettings | true / 1 (Linear) | 6 / 60 | 0.009999999776482582 | 0.16057655215263367, 0.1426960676908493, 0.24528300762176514 |
| `level2:5092` EnvironmentComponent | true / 1 (Linear) | 0 / 80 | 1 | 0.16470588743686676, 0.21176472306251526, 0.16862745583057404 |

The component was decoded in the immutable extraction using the matching cached class schema with full byte consumption; its original serialized hash and data are repeated in the catalogue. Its saved ambient-light color is separate from its authored ambient-light color. These fields are not invented shader lights; the two supported main programs do not consume ambient SH lighting.

Original `Assembly-CSharp.dll` code-generation module at GameAssembly RVA `0x4c45840` identifies method-pointer array `0x56c6dd0`. Original metadata method tokens map `ApplyFogSettings` (`0x06001892`) to `0xf9e8e0`, and `RestoreFogSettings` (`0x06001893`) to `0xf9ed40`. The first method gets/caches prior fog and ambient values at `this+0xbc..0xe0`, then calls named Unity setters with authored fields at `this+0x78..0xa0`. Restore sends the cached values back. Native `Initialize` was inspected; the actual current home lifecycle's call order/precedence is not established by these method bodies.

The registered Unity RenderSettings getters/setters prove native offsets: enabled `+0x150`, mode `+0x154`, RGBA `+0x158`, start `+0x168`, end `+0x16c`, density `+0x170`. Setters call native recomputation **`0x317e60`**. Its original float32 packing is:

```text
x = density * 1.2011224031448364     // sqrt(log2(e)) coefficient
y = density * 1.4426950216293335     // log2(e) coefficient
r = 1/(end-start), or 0 when abs(float32(end-start)) <= 0.00009999999747378752
z = -r, w = end*r                   // Linear only; z=w=0 for Exp/Exp2
```

Packed vector is written to graphics-context constant storage `+0xdc8+0x594`. Native fog RGB is copied unchanged for this authored Gamma project; the Linear branch calls original conversion helper `0x53d40`. Native code clears fog keyword bits 17/18/19 and selects the bit corresponding to modes 1/2/3. Offline tests stop before the keyword-storage pointer dereference; the full saved disassembly supplies the latter evidence.

Original vertex programs use `max((1-reversedD3DClipZ/near)*far,0)` as fog coordinate. The unchanged b904 perspective equivalent is `max((viewDepth-near)*far/(far-near),0)`. Linear uses `saturate(d*z+w)`, Exp uses `exp2(-d*y)`, Exp2 uses `exp2(-(d*x)^2)`; the pixel program mixes fog RGB with the shaded RGB and preserves alpha. Fog is interpolated per vertex, not a reconstructed per-pixel distance.

### Color, transforms and remaining output boundary

The **authored project is Gamma**, as proved by the serialized field, original metadata enum and native `QualitySettings.get_activeColorSpace` getter (`0x88db0`) reading the same `+0x1fc` field used by the decoder/fog code. This supports the baked vector and raw fog RGB for the pinned startup configuration. It is not a dump of a running engine.

The immutable source's 195 texture color flags remain metadata; the helper changes none. b904 samples its extracted PNGs with `NoColorSpace`, no browser color conversion or premultiplication. Native `_MainTex_ST` and renderer lightmap scale/offset, source material scalars/tints, UVs and static-batch transforms remain exactly b904 inputs. The main source programs contain no final sRGB transfer or tone mapping. **The actual active render-target/HDR/swapchain transfer and later postprocessing have not been proved.** A Gamma arithmetic pipeline does not by itself establish the final display surface. Do not add arbitrary exposure or silently label a screenshot native parity.

The numerical GPU check uses an explicit linear float render target to compare shader values without an added output transfer. The before/after room screenshots retain the prior fixture's SRGB review output and `review-arc10` camera (a local +10° review choice, not an exact native active-camera claim). They corroborate changed inputs only. Parent compositing/output-transfer policy still needs original target/setup evidence before final displayed-color parity can be claimed.

## Parent consumption contract

The pinned runtime remains **`b9040af366bb75357cfdc731f08c863859b8fe28`** and original scene package remains **`1e21851b8f3f6ac8711b7c41db4c126d496114c5`**. Inject the existing Three instance into the room factory as before. This helper imports no Three dependency and owns no renderer, scene, camera, account state or lifecycle.

```js
import {loadEngineInputCatalogue, createModernEngineInputs, RUNTIME_COMMIT}
  from './assets/cantina-modern-engine-globals/inputs.mjs';

const catalogue = await loadEngineInputCatalogue({resolveAsset, fetcher, signal});
const evidence = createModernEngineInputs(catalogue, {
  runtimeCommit: RUNTIME_COMMIT,
  // Optional explicit authored-state selection; never inferred as current:
  fogProfile: 'environment-authored',
});
const room = await createModernCantinaRoom({
  THREE, resolveAsset, fetcher, signal, nativeGlobals: evidence.nativeGlobals,
});
```

`loadEngineInputCatalogue({resolveAsset,fetcher?,signal?}): Promise<Catalogue>` fetches only the pinned relative path `assets/cantina-modern-engine-globals/catalogue.json`, with the injected resolver and `credentials:'same-origin'`. It validates SHA-256 and aborts before/after fetch and hashing. It works under loopback or a protected `/starwars/` mount without hardcoded origin, API or second Three copy.

`createModernEngineInputs(catalogue,{runtimeCommit,fogProfile?,confirmedFog?})` is synchronous and requires catalogue bytes verified by the loader or an equivalent hash check. It rejects mismatched runtime, source hash, project space, texture identity or encoding. It returns `{nativeGlobals,evidence,renderingContract,limitations}`; only `nativeGlobals` is passed into b904. It returns `lightmapDecodeMultiplier:5` and **`fog:null` by default**. No current state is guessed. `fogProfile` is `null | 'scene-authored' | 'environment-authored'`. Alternatively provide `confirmedFog` with the unchanged b904 shape `{enabled:boolean,mode:1|2|3,start:number,end:number,density:number,color:[number,number,number]}`. The two fog options are mutually exclusive. Parent confirmation is recorded as parent-provided, not independently verified by this helper.

Fog inputs must be finite in float32, density and RGB nonnegative, and end greater than start, consistent with b904's range contract. Distances/density use the original room's source world units; do not import the Classic scale multiplier. RGB is in the authored Gamma arithmetic domain for this package. Source HDR RGB above 1 is permitted; no arbitrary clamp/exposure is applied. `packFog(fog)` returns native float32 packing for the supported domain. `fogFactor(fog,nonnegativeFogCoordinate)` evaluates the corresponding scalar and clamps it; it is a diagnostic, not a replacement vertex pipeline. Near-degenerate Linear ranges follow native reciprocal-zero policy in this diagnostic; b904 itself still divides directly, so the adapter rejects enabled Linear ranges at or below the native epsilon instead of silently passing them into b904.

The returned profile is a detached copy. The helper performs no mutation of catalogue, b904 resources or parent state and needs no `dispose`. Catalogue hash changes or runtime upgrades require a new evidence review; changing a declared commit string does not verify a newer factory.

## Missing proof and smallest next inputs

- **Active fog:** original current-home caller/order for `ApplyFogSettings`/`RestoreFogSettings`, including any later RenderSettings/global overrides. Static authored defaults and the native override mechanism are verified; live profile selection is not. A permitted original state trace or further exact controller caller evidence is needed. No new account/game call was made to obtain it.
- **Final color/HDR:** original active camera/graphics-tier target descriptor, format and sRGB write/read flags, HDR path and subsequent postprocess/output-transfer setup. These are separate from the now-proved baked lightmap decoder. Until resolved, preserve a clearly labelled parent review pipeline.
- **Runtime replacement/mutation:** if the parent changes the lightmap, encoding/project color space, shader program or engine globals after setup, the pinned static answer no longer applies. Supply the exact replacement source and state; the helper rejects unsupported source profiles rather than applying 5 universally.
- Unsupported shaders, native particles, dynamic MonCal/Jyn/Events content and other b904 animation/state limitations remain unchanged. This package claims no full native rendering parity.

## Validation and reproduction

The exporter is a serial read-only parser. It verifies original source hashes, exports selected metadata and exact code spans, and runs the original x64 arithmetic in bounded Unicorn memory with synthetic input objects. Only the graphics-context accessor is replaced with a pointer; no native DLL/OS function, game process or account connection is executed. Five decoder cases and five fog cases are recorded. Both authored fog profiles and three fog modes agree exactly at packed float32 boundaries.

```powershell
uv run --with UnityPy==1.25.4 --with pefile --with capstone --with unicorn python -B tools/cantina_modern_engine_globals_export.py
node --test tests/cantina-modern-engine-globals.test.js
uv run --with pefile --with capstone --with unicorn python -B -m unittest discover -s tests -p test_cantina_modern_engine_globals.py
node --test tests/cantina-modern-engine-globals-browser.test.js
git diff --check
```

The GPU test uses the immutable original DXBC pixel-program interpreter, native fog packing and b904 material factory for both main shader paths, both profiles and representative fog modes/depths. Its synthetic sampled texels test arithmetic, not BC7 filtering or whole-pipeline parity. A single isolated headless browser serves only allowlisted local asset paths, blocks external traffic, captures fixed-camera before/after evidence, and closes its browser/server/profile in `finally`. Exact results, errors, resource counts and request inventory are in `work/cantina-modern-engine-globals/browser-check.json`; final inventory/results are alongside it.

Final checks: **4 JavaScript tests, 3 Python tests and 1 isolated browser test passed**. All **30** GPU cases agreed within maximum absolute error **1.334619134096826e-7**. Both fixed-camera frames used **416 draws / 172,440 triangles**, 310 GPU geometries and 120 GPU textures. Runtime-owned resources released to zero after teardown. No external/helper/API traffic or browser page errors occurred. The staged diff passed `git diff --check`; the original scene/runtime packages have no changes from b904.
