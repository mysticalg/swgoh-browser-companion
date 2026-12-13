# Original Campaign planet glow pass

Base `62c7be0242de0be364b8dd7014bdfa59949ff4d2`, branch `codex/cantina-modern-lighting-fx`. This independent adapter implements **one original object effect**, `resources.assets:824 Custom/Env/Additive Cull`, on the Campaign planet's two authored rim/glow renderers. It changes no existing room/runtime/material/output/fog/app/provider code. Primary remains responsible for the actual room's Modern-default/Classic selector, camera, base lighting/material/output policy and deployment. No login/capability/cookie system is added. Manual battles remain paused.

The adapter is a source-backed pass implementation with **explicit keyword and missing-vertex-input boundaries**, not a claim of full native presented parity. No generic bloom, fitted exposure, invented light, painted glow or reference-image plane is included.

## Original postprocessing/attachment finding

The serial exporter inspects original installed **Main `level0`**, Modern Home **`level2`**, and the original constructor-default Home-selected cached **`prefab.rotation_camera_rig`** established by262. It records every local scene MonoBehaviour and Camera/RenderTexture, plus every relevant rig component and its source-byte hash. The source-selected rig claim retains262's conditional camera context; it is not a current live-camera capture.

- Main has34 serialized objects, a Placeholder Camera, an inactive Disabled Script Holder camera, Wwise initialization and system/bootstrap scripts. Both authored camera targetTexture PPtrs are null.
- Modern Home has no local Camera/RenderTexture object; its runtime rig is separately loaded.
- The selected rig has Camera, arc controller, Cinemachine Brain/VCams/pipelines and audio components. **No bloom, blur, tonemap, color-grade, postprocess or image-effect component is attached in this inspected authored graph.** Its original camera targetTexture is null and HDR=false, as already documented in262.
- No RenderTexture object occurs in these inspected scenes. The exporter does not search for arbitrary resource names and mistake them for active attachments.

This is a **scoped authored-attachment negative**. Runtime-added scripts, camera command buffers, later blits/compositor operations and the original active target/view/write state are not observed from these file-backed objects. No blanket claim that the game can never apply postprocessing is made. The source does establish an enabled object-level cyan additive effect that b904 currently renders with a diagnosed basic fallback, so that is the concrete implementation target.

## Exact original effect graph

| Role | Native source |
| --- | --- |
| Campaign planet rim | renderer **level2:3695**, GameObject **283 `totem_campaign_planet_fresnel`**, mesh **sharedassets2.assets:401**, material **sharedassets2.assets:53 `totem_campaign_planet_fresnel_mat`** |
| Campaign planet glow | renderer **level2:3723**, GameObject **823 `totem_campaign_planet_glow`**, mesh **sharedassets2.assets:409**, material **sharedassets2.assets:54 `totem_campaign_planet_glow_mat`** |
| Original hierarchy | Each under node498 `totem_campaign_planet` →1373 `env_campaign_table_pre` →25 `Holotables` →36 `Art Assets` →18 `env_home_pre`. Both renderers and authored ancestor visibility are enabled; neither is static-batched. |
| Original texture | **sharedassets2.assets:278 `totem_gradient_01_tex`**, 64×64, original single mip, texture format25, raw color flag1, bilinear, anisotropy1, clamp U/repeat V. Existing immutable PNG is reused; no texture derivative is fabricated. |
| Original shader | **resources.assets:824 `Custom/Env/Additive Cull`**, original serialized hash, decompressed blob hash, DXBC container offsets/hashes and disassembly included in the catalogue/evidence. |

Material53 source serialized SHA256 `e43acb1c2597bd5142d6685559030d32bb0115c5e38a4060882598962fdaaf07`; material54 `1f121352aa85fb72906046dd98ea42613a519a7331a196a755634e7dc42894ce`. Original gradient PNG SHA256 `4663a885defc675f3fe8afec7237765a8e5c0aa33dacaf4b44ace2068ab3ab2d`; decoded RGBA SHA256 `ed0599d2a83eff47818dea1385f65c2b03c8ebe9f51241816db31161d0571635`.

The source materials contain other saved properties, including `_Color` and `_EmisColor`, but **the selected compiled pass uses `_TintColor`**, not those unrelated values. The source values used here are:

| Material | `_TintColor` RGBA | `_MainTex_ST` scale/offset |
| --- | --- | --- |
|53 rim | `[.6383647322654724,.8711414933204651,1,.41960784792900085]` | `[1.0299999713897705,1,-.20000000298023224,0]` |
|54 glow | `[0,.6436781883239746,1,.34117648005485535]` | `[.7799999713897705,1,0,0]` |

## Recovered shader and render-state equations

The populated Unity `m_PlayerSubPrograms` selects original **VS blob2 / PS blob6** for the no-soft-particles variant. VS blob3 / PS blob7 requires `SOFTPARTICLES_ON`; both source programs are preserved, but the latter is unsupported here. Original parameter names/offsets link `_MainTex_ST` to VS constant-buffer byte48 and `_TintColor` to PS byte32. The exact supported equations are:

```text
uv = originalUV0 * MainTex_ST.xy + MainTex_ST.zw
sourceRGBA = 2 * interpolatedVertexCOLOR0 * TintColor * texture(MainTex, uv)
resultRGB = sourceRGB * sourceA + destinationRGB
resultA = destinationA
```

The **factor2 comes from the original PS `add color,color`**, not an arbitrary brightness/exposure boost. Native state is SrcAlpha/One additive blend, front-face rendering/back culling, LessEqual depth test, depthWrite=false, transparent queue, and **ColorMask14 (RGB only)**. Original metadata enum bytes prove Red8/Green4/Blue2/Alpha1;14 excludes alpha. Three does not expose a per-material individual-channel write mask, so the adapter uses an algebraically equivalent separate-alpha blend **Zero/One** to retain destination alpha while preserving source alpha for RGB blending. Source alpha-to-coverage is disabled. Float tests verify this conversion with destination alpha .4.

The supported compiled branch has no lightmap, fog, time, scanline, morph or bloom operation. No fog/global/output term is injected into it. Source transforms, UVs, geometry, layers, object render order, visibility and parent updates remain unchanged. No source animation/controller is attached along the two authored node chains; the adapter's update is deliberately a liveness/time-validation no-op. Parent-owned node/content motion remains possible and is not overridden.

### Required conditional inputs

Original full QualitySettings parsing passes the read-size check: authored currentQuality0, sole profile **Fastest**, **softParticles=false**. This supports the pinned default branch, not an observation of a running engine's global keyword state. The adapter requires explicit `{softParticles:false,authority:'authored-quality-default'|'parent-confirmed'}`. Unknown/true rejects. Supporting the soft branch would require the original active scene-depth texture, projection/Z parameters and fade state; no synthetic depth buffer is supplied.

The two compressed meshes have **no exported COLOR0 stream**. The source shader still reads COLOR0. This milestone does not recover Unity's native missing-stream filler bytes. Therefore **`missingColorRGBA` is mandatory**, four finite channels in[0,1]; there is no silent native-white default. The isolated scene fixture explicitly supplies `[1,1,1,1]` as a parent review input. It is not reported as an observed native engine value, and `nativeMissingColorVerified`/`nativePresentedParity` remain false. Numeric synthetic tests exercise nonwhite RGBA too. This is the smallest remaining original vertex-input boundary for these otherwise recovered pass inputs.

Textures are decoded without browser color conversion or premultiplication and sampled with NoColorSpace, preserving the established source-domain arithmetic. Shader output is source-domain **before the parent's output transfer**. The adapter retains `colorspace_fragment` and disables tone mapping, matching the existing parent's explicit policy boundary. It neither changes `renderer.outputColorSpace` nor decides whether native final presentation should use identity transfer. The262 output uncertainty remains unchanged; SRGB encoding can still change the source-domain result. No full native-output parity is claimed.

## Parent consumption and ownership

```js
import {attachModernLightingFx} from './assets/cantina-modern-lighting-fx/effects.mjs';
const fx = await attachModernLightingFx({
  room, THREE, resolveAsset, fetcher: fetch, signal,
  keywordState: {softParticles: false, authority: 'authored-quality-default'},
  missingColorRGBA: [1,1,1,1] // Explicit parent review input until native filler is proved.
});
// Parent remains the sole room/actor/state animation driver:
room.update(elapsedSeconds, parentRoomUpdateOptions);
fx.update(elapsedSeconds);
renderer.render(scene, camera);
fx.dispose(); // before parent room.dispose()
```

Factory arguments: pinned b904-compatible `room` with `root`, `getDiagnostics`, original scene base1e21851 and `env_home_pre` identity; the parent's injected THREE namespace; synchronous `resolveAsset(relativePinnedPackagePath): string|URL`; Fetch-compatible `fetcher`; optional AbortSignal; explicit keyword and color inputs above. The resolver works under loopback or the app's `/starwars/` subpath. No origin/device/API/account endpoint is hardcoded and no protection/login flow is introduced.

The asynchronous factory validates the catalogue SHA256 and original texture PNG SHA256, then checks both exact native renderer/node/material identities, geometry vertex counts, non-static-batch space and missing color-stream condition. It reuses existing geometry and mounts no new scene object. It creates one shared original-gradient Texture/bitmap and two independent source-material instances. The two original material references/arrays are retained for restoration. Existing parent textures/materials/geometries are never disposed.

Return contract:

- `update(nonnegativeFiniteElapsedSeconds): true`: validates liveness/time, does not step the room, move nodes, create a mixer or change shader parameters.
- `setEnabled(boolean): void`: explicitly swaps between the adapter's two materials and retained parent references. It does not change source node visibility. Parent replacements of those references are respected.
- `getDiagnostics(): object`: source IDs, explicit inputs/unknown flags, requested relative paths, coverage, owned resource counters and disposal status. Available after disposal.
- `dispose(): void`: idempotent; aborts pending work, restores still-owned references, disposes only owned materials/texture/bitmap and releases the per-root reservation. Dispose before the parent room.

Duplicate attachment/loading is rejected. Abort is checked around fetch/hash/decode and after resource construction, avoiding late attachment/leaks, including cancellation triggered during injected material creation. No renderer, context, camera, scene root, geometry, skeleton or mixer is created. The parent owns every room, state, time, render and output decision.

Lower-level `loadModernLightingFxCatalogue({resolveAsset,fetcher,signal})`, `validateModernLightingFxInputs({keywordState,missingColorRGBA})` and `createNativeCampaignGlowMaterial({THREE,catalogue,materialId,texture,missingColorRGBA})` are exported for a parent-owned material adapter. The material factory is explicitly VS2/PS6 only; callers must validate/select the branch themselves. Keep the hash-loaded catalogue immutable; synchronous helpers do not authenticate arbitrary mutated JSON. Material IDs outside53/54 and unsupported pass state reject.

## Verification and actual visual scope

**3JS unit +3Python source +1isolated browser test pass.** Source checks cover installed/cache hashes, full scoped attachment inventory, original quality state, program variant/keyword mapping, native material/mesh/texture provenance, original DXBC hashes/disassembly, decoded gradient pixels and sampler settings, enum-mask bytes, authored visibility and hierarchy. JS checks cover exact source tints/ST/render state, explicit/unknown input rejection, catalogue hash, private subpath and abort behavior.

The isolated source-room fixture uses unchanged b904 **review-arc10**, chosen source scene fog/decoder5 and the existing **SRGB review output**. It is not the primary app, a recovered live camera/output state or a reference fit. Before/after apply exactly two material swaps, changing **12,891 pixels**. Every changed RGB pixel lies inside the projected original-mesh regions (renderer3695: x561..917,y253..369;3723: x565..894,y245..338). **Zero changed pixels occur outside their union.** All other material references, parent resource counters, camera matrices and output policy are identical; both images render416calls/172440triangles. Overall room grayness/base material issues are not claimed fixed by this local capability.

Independent reference evaluation executes original PS6 instructions with synthetic source inputs, compared against actual WebGL float shader and additive-pass output. Maximum error is **4.97e-8**, including retained destination alpha. The test records the actual clear destination: Three premultiplies its .1/.2/.3 clear RGB by .4 alpha, so the blend reference uses the verified .04/.08/.12/.4 destination rather than mistakenly comparing against an unpremultiplied clear. No room shader/source math was adjusted for that diagnostic.

Actual default-framebuffer **RGBA8 and Canvas2D sRGB readback** also agree with the independently evaluated shader/transfer/blend sequence, zero-byte error in this run. For the same synthetic pass input: identity output produces `[17,55,109,255]`, and explicit Three sRGB encoding produces `[72,120,159,255]`. These are alternative parent-presentation diagnostics, not proof of the active game's target/write/blit choice.

Lifecycle tests reject duplicate/soft-depth selection, restore every parent material, cancel asset loading, cancel during material creation after a decoded bitmap/texture exists, then reattach/dispose successfully. The cancellation case releases its one created material and texture and closes the bitmap (width0); normal disposal releases two materials/one texture/one bitmap. Parent geometry remains live until explicit parent disposal, then all room counters are zero. All requests stay under the loopback `/starwars/` fixture; no API/helper/external traffic or errors. Temporary browser/server/profile are closed in finally.

```powershell
uv run --with UnityPy==1.25.4 python -B tools/cantina_modern_lighting_fx_export.py
node --test tests/cantina-modern-lighting-fx.test.js
uv run --with UnityPy==1.25.4 python -B tests/test_cantina_modern_lighting_fx.py
node --test tests/cantina-modern-lighting-fx-browser.test.js
```

Browser tests use the existing Three/Playwright installation (`CANTINA_MODERN_NODE_MODULES` can override its local path) and one serial headless Chrome fixture. Original shaders are disassembled with the existing read-only helper and Windows D3D disassembler; no game DLL/client is loaded/executed. Work screenshots, exact numeric/lifecycle readbacks and file inventory/hashes are in `work/cantina-modern-lighting-fx/`.

Remaining precise boundaries: native missing-COLOR0 filler; actual keyword state if it differs from the sole authored profile; depth/projection inputs for the unsupported soft branch; any runtime-added postprocessing/final presentation chain. Other shaders, particle simulation, Events/Era/operator assignment, actors, navigation and all primary integration remain unchanged. Four historical reports are preserved. No deployment, public push, game process, RPC, credential/account work or manual battle work occurred.
