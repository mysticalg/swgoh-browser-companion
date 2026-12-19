# Modern Home source state and output boundary

This package adds evidence and pure helpers to immutable `ea0b689364f9008b530dc419dd5b2be094bdd311`, on `codex/cantina-modern-home-state`. It changes no existing runtime, app, camera controls, actors, scene assets, renderer or deployment. Modern/Classic/default selection remains the primary application's responsibility. No client was started and no game/account/helper API was contacted.

Three claims must remain separate: **an authored prefab camera**, **a conditionally source-selected Home entry endpoint**, and **the parent's authored wide review camera**. This package proves the first two under stated inputs. It does not establish the current live camera or fit a reference image. Likewise it proves source shader-domain arithmetic and conditional target behavior, but not the original active final presentation descriptor.

## Verified camera entry evidence

The complete selected serialized records, hashes, exact native byte spans and IL2CPP method identities accompany this report. Native RVAs below refer to GameAssembly unless explicitly marked UnityPlayer.

| Original evidence | Result |
| --- | --- |
| GameConstants constructor stores `0x125d396`, `0x125d414`; original literal slots `0x58576e8`, `0x5857ea0` | `HomeBaseEnvironment` at `+0x11b0` defaults to **`scene.home_scene`**; the layout getter reads `+0x11f8`, default **`prefab.rotation_camera_rig`**. Current `GameConstants.ApplyOverrides` values are unobserved. |
| HomeBaseView.ResourcesLoaded `0x17de500`; rig activation `0x17def45`, parenting `0x17deff9` | The requested rig is activated and parented to the view's `_sceneRoot`. It is not selected merely because its cache is newest. |
| HomeBaseView static initializer `0x17eda30`, float store `0x17edb0a`; read/call `0x17df058/0x17df060` | Original cold `_scrollBarValue` is **0.5**, passed to `RotateCamera`. Returning-home/user-retained scroll is runtime input. |
| EnvironmentArcCameraController.Awake `0x17b0420`, ApplyRotation `0x17b0990`, RotateCamera `0x17b0fa0` | Capture and normalize horizontal rotation-root forward; apply world-up yaw; `clamp((1-scroll)*-35 + scroll*35,-35,35)`. Cold .5 gives **relative yaw 0°**. Exact float32 arithmetic was executed offline for seven values. |
| Cinemachine original comparator `0x24c2ae0`, queue `0x24c0050`, Brain selection `0x247eca0` | Descending priority, then descending activation ID; the Brain filters by output-camera culling mask. With only this active rig and no override, **ArcMain 50** precedes **CloseUp 10**. Four original comparator cases were executed offline. |
| VCam state pull `0x24c72b0`, original rig records | VCam's own transform supplies pose. The child `cm` pipeline-owner transform is not an additional camera offset. Both VCam LookAt and Follow PPtrs are null. No native OrbitControls target is implied. |

Requested rig package `rotation_camera_rig`, manifest version `18137480830392472528`, revision `b846b5fbd01300000000000000000000`, cache SHA256 `6c905d478b4d09afb89480d623af60856e04b1c72d61d3fa5dde63b48705ed5e`. Its original root is inactive in the cached prefab; ResourcesLoaded explicitly activates it. Named transforms/lens/priorities match the embedded rig already consumed by b904; original cache object IDs remain distinct in the catalogue.

Original hierarchy: identity prefab root; RotationRoot position `(8.8800001144,0,0)`, quaternion `(0,-.70710682869,0,.70710682869)`; CameraRoot position `(0,2.20000004768,6.03999996185)`, quaternion `(.13917312026,0,0,.990268111229)`; Main Camera and ArcMain identity under CameraRoot; CloseUp has local Z `2.5`. The source-selected normalized cold endpoint is approximately native position `(2.84000015259,2.20000004768,0)`. Matrices in the catalogue/helper preserve full precision rather than these rounded explanatory values.

Both VCam lenses are perspective vertical FOV **40°**, near **0.10000000149011612**, far **5000**, Dutch 0, lens shift 0, mode override 0; source camera `m_HDR=false`, targetTexture null. The Brain stores default blend style 1/time **1 second**, update method 2/blend update 1. These are authored records, **not an implementation of all Brain blends**. The helper resolves a cold/settled endpoint only, not an in-progress camera transition. It accepts caller viewport aspect and retains vertical lens/pose; additional active output-camera physical-lens, gate-fit, viewport or aspect overrides are not recovered. No aspect-dependent position adjustment is invented.

The UI package `homebaseui_v2_view` supplies `_sceneRoot` GameObject `4002755495061393309`, transform `1660889723169720999`; EnvironmentMarker transform `2841512569301618374`. Their recorded chains through the authored UI root are identity TRS. An actual app mount/origin beyond this frame remains parent-owned runtime state. This package does not fix or compensate for the primary's mount/OrbitControls initialization.

Source PlayableDirector `level2:5066` references `sharedassets2.assets:739`, **`holotable_scavenger_timeline`**. Its 236-byte object has a verified 200-byte prefix including 11 root PPtrs; the remaining 36 bytes are not claimed decoded. Root tracks include activation/animation/Animator-trigger/control/group tracks for scavenger/Jawa/VFX/audio content, with no root Cinemachine track or camera director binding. This is not evidence for a camera seek. Complete nested script/override behavior remains unsupported; `cameraSeek` is explicitly null. `_autoRotateEase` is preserved and has a diagnostic unweighted Hermite sampler; the original AutoRotate coroutine is not reproduced or inferred from that curve.

## Verified environment precedence

ResourcesLoaded calls `UIEnvironmentLightingHandler.SetupLighting` at `0x17de7a0`. Original setup `0x1c700b0` tests the resource runtime type against **`RC.SceneResourceHandle`**, metadata type 14007 / byval index 41881, original slot `0x5862770`.

For the scene-resource branch at `0x1c70782`, it looks up the configured Home scene and calls **SceneUtil.TransferToMainGlobalSettings** (`0xcb72f0`) at `0x1c707bc`. The original destination string is **`main`**. It remembers the caller's active scene, lazily snapshots original main settings, reads requested-scene settings, applies them to main, then restores the caller's active-scene selection. It does **not** leave the requested Home scene active as a side effect.

Original snapshot/apply functions `0xcb76e0/0xcb7900` get/set fog enabled, fog RGBA, mode, density, start/end and ambientLight. For this confirmed scene-resource context the source default is therefore the scene's purple **Linear fog start 6/end 60**, density `0.009999999776482582`, RGB `[0.16057655215263367,0.1426960676908493,0.24528300762176514]`. It is not the separate green EnvironmentComponent profile start 0/end 80.

The **prefab/non-scene** setup branch applies EnvironmentComponent fog at `0x1c70725 -> 0xf9e8e0` and caches components for cleanup. The helper rejects that branch rather than returning the scene profile for it. Existing f712 packing, Gamma color-domain evidence and baked `[5,1,0,1]` / multiplier **5** remain unchanged and are reused.

`CleanUpLighting` (`0x1c70880`) and HomeBaseView.OnRelease's inline cleanup (`0x17ea2d9...`) restore cached prefab EnvironmentComponent/ShadowComponent state when present. **No direct call to SceneUtil.RestoreOriginalMainGlobalSettings was found in HomeBaseView.OnRelease**. That standalone original API exists at `0xcb7230`, but the broader view/scene-exit caller and ordering remain unproved. The helper neither invents an automatic Home-exit restore nor manufactures the original-main runtime snapshot. Later environment overrides also require original parent state.

## Output-transfer priority: proof and precise remaining boundary

The source is the pinned original UnityPlayer SHA256 **`3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324`**, plus metadata SHA256 **`9218503a79be217b31f544fc04a100470f6656f67348a9b85f775280c331a2fb`**. f712 proves authored PlayerSettings `m_ActiveColorSpace=0`, original enum Gamma=0/Linear=1 and the native getter/decoder's common `+0x1fc` state. The `nativeGamma` description is a source-domain description, not an active-render-target observation.

New source evidence in `output-boundary.json`:

- Original metadata identifies `GraphicsFormat.R8G8B8A8_SRGB=4` and `R8G8B8A8_UNorm=8`, with exact field/default-byte offsets. UnityPlayer's original target-record initializer prefix `0x93cc50..0x93ccdd` writes internal format field `+0x78` to **8 for Gamma, 4 for Linear**. Both branches were executed offline from original bytes. This is an internal initialization result, not proof that the final active Home target retains that format.
- Original D3D11 format table at `0x1e34060 + format*16`: format4 has `[29,28,27,0]`, format8 `[28,28,27,0]`. These are the stored DXGI-format values for primary/secondary/resource interpretations. The named backbuffer code `0x93d790...` creates normal and secondary RTVs via calls `0x93db13/0x93db92`, using table fields +0/+4. Its backbuffer format comes from runtime-global `+0x3c8`. **Creating both views does not prove the view selected by a Home draw.**
- Pinned parallel original icall arrays resolve GL.get_sRGBWrite to `0x82bb0` (active-device virtual `+0xe0`) and set_sRGBWrite to `0x82bd0` (virtual `+0xd8`). Actual state is device/runtime storage, not recoverable as an initialized constant from these accessors. This registration mapping is cross-checked with the previously proved activeColorSpace getter and camera-HDR accessor `0x74f80`, which reads camera `+0x516`.
- Registered Windows `Display.RequiresSrgbBlitToBackbufferImpl` at `0x60de0` is original bytes `32c0c3`, returning false. This specific helper does not exclude later custom/image-effect/render-texture blits or platform/compositor handling.
- The complete GraphicsSettings object passes the UnityPy size check. It stores no custom/current SRP pointer; all three authored tiers store renderingPath1, hdrMode1, useHDR=true. **Authored tier permission is distinct from the pinned camera's HDR=false and from the active tier/target.** No active GraphicsTier was observed. The generic PlayerSettings schema beyond the proven prefix overreads the 920-byte object, so its apparent HDR-display values are rejected and not exported.
- Original shaders796/808 expose stereo/lightmap/fog keywords, with no separate Gamma keyword in their recorded keyword lists; saved DXBC math contains no final sRGB encoding. This supports the pinned arithmetic translation, **not an assertion that a running client selected that pass or target**.

The bounded browser check runs the unchanged b904 material, original program796-20 reference arithmetic, decoder5 and the same synthetic texture inputs. No screenshot fitting, exposure adjustment or source-math edit occurs. Original source result is approximately `[.2,.5,.9,1]`. On the real default RGBA8 framebuffer, **identity output reads `[51,127,229,255]`; Three sRGB encoding reads `[124,188,243,255]`**. A Canvas2D sRGB draw/read of the presented WebGL canvas returns the same bytes. Maximum error versus the independent transfer/quantization calculation is one byte. Thus b904's `colorspace_fragment` plus `renderer.outputColorSpace=SRGBColorSpace` demonstrably encodes the raw source-domain result again. Prior float-target checks intentionally excluded this presentation boundary.

**Recommendation:** preserve the parent's explicitly labelled review pipeline by default. The missing original boundary is the Home draw's active target descriptor/format and view, sRGB-write bit, active camera HDR/target overrides and later blit/output chain. If original pass evidence confirms Gamma-domain arithmetic + non-HDR UNorm8 + sRGBWrite=false + no later transfer, the matching transfer is **identity for that pass**. Do not change global renderer color handling for every material/UI based solely on authored Gamma or visual preference. The helper returns conditional advice only and does not modify `materials.mjs` or a renderer. The identity room screenshot is a diagnostic alternative, not a claim of native presented parity.

## Parent consumption contract

All modules are standalone ES modules under `assets/cantina-modern-home-state/`. They use injected parent THREE; no second dependency or renderer is bundled. No helper owns scene/GPU resources or mutates input room/camera/controls/materials. The parent owns mounting, lifecycle, routing, actors and rendering.

```js
import {loadModernHomeCatalogue, resolveModernHomeState}
  from './assets/cantina-modern-home-state/home-state.mjs';
const catalogue = await loadModernHomeCatalogue({resolveAsset, fetcher: fetch, signal});
const selected = resolveModernHomeState(catalogue, {
  THREE, viewport: {width, height}, state: 'constructor-default-entry',
  cameraStack: {scope: 'pinned-rig-only', soloCamera: null,
    brainOverride: false, timelineOverride: false,
    priorities: {VCam_ArcMain: 50, VCam_CloseUp: 10}},
  sceneContext: {resourceHandleClass: 'RC.SceneResourceHandle',
    requestedSceneName: 'scene.home_scene', renderSettingsSceneKey: 'main'}
});
// Feed selected.nativeGlobals directly into b904's factory, OR request f712
// with fogProfile: selected.engineInputSelection.fogProfile and runtimeCommit b904.
// Parent camera adapter consumes selected.camera.roomLocalMatrix and lens.
```

`resolveAsset(relativePinnedPackagePath): string|URL` resolves against the app package base, including private `/starwars/`; no origin or device is hardcoded in reusable code. `fetcher` has Fetch API semantics; loader sends `{signal,credentials:'same-origin'}`, validates catalogue SHA256 and checks abort before/after fetch/hash. It creates no resource needing disposal. Use the loader and retain the pinned catalogue unchanged. Directly supplied, mutated catalogue objects are not cryptographically authenticated by synchronous descriptor functions.

`resolveModernHomeState(catalogue,{THREE,viewport,state,cameraStack,sceneContext,gameConstants?,scrollBarValue?})` is synchronous. THREE requires Matrix4/Quaternion/Vector3. Viewport width/height are positive finite numbers. State must be `constructor-default-entry` (only original .5 scroll) or `confirmed-settled-home`. The latter additionally requires explicit parent-confirmed `{HomeBaseEnvironment:'scene.home_scene',HomeBaseTableLayout:'prefab.rotation_camera_rig'}` and finite retained `scrollBarValue`; it evaluates the settled original yaw endpoint, not interpolation. Unknown stack/scene/resource, substituted config, changed priorities and current-live/review/overview state labels are rejected.

Returns `{camera,nativeGlobals,engineInputSelection,environment,selection,limitations}` as data. Camera contains full native/local matrices, native position/quaternion/forward, original PPtrs, source IDs and `{verticalFieldOfView,near,far,aspect,orthographic,dutch,modeOverride}`; `cameraSeek` and `orbitControlsTarget` are null, `liveVerified=false`. `nativeWorldMatrix` is Unity's authored frame; `roomLocalMatrix=C*M*C`, C=diag(1,1,-1,1), fits b904's root frame. Mounting beneath the parent's room root applies that root's mount once; **do not place this matrix beneath b904's already-reflected unity-native-space child or reflect it again**. Parent transforms beyond the source identity UI chains are additional; the helper performs no origin correction. Distances retain Modern native units, with no Classic scale factor.

`describeAuthoredHomeCamera(catalogue,{THREE,viewport,name?})` returns authored Main Camera/ArcMain/CloseUp inspection without selecting a Home state/fog. `nativeYawFromScroll(scroll)` exposes exact supported float32 endpoint arithmetic. `sampleAuthoredHomeEase(catalogue,t)` samples only the recorded unweighted curve and does not run a coroutine.

`resolveModernOutputPolicy()` from `output-policy.mjs` defaults to `{rendererChange:null,materialChange:null,nativePresentedParity:false}`. The optional `mode:'confirmed-gamma-unorm-pass'` requires `originalPass` with exact `unityPlayerSha256`, `activeColorSpace:0`, `sourceProgramDomain:'Gamma'`, `targetGraphicsFormat:8`, `targetHDR:false`, `sRGBWrite:false`, `laterTransfer:'none'`, and a nonempty `evidenceReference`. It rejects unknown/substituted conditions and returns identity / bypass-colorspace-fragment advice **only for the parent-isolated confirmed source-domain pass**, without mutation. These caller assertions are not attested captures; `nativePresentedParity` remains false. Numerical transfer helpers are explicitly diagnostic and do not choose the active policy.

## Validation and remaining proof

Five JS unit tests, four Python source/native tests and one isolated browser test pass. Reproduction commands:

```powershell
uv run --with UnityPy==1.25.4 --with pefile --with capstone --with unicorn python -B tools/cantina_modern_home_state_export.py
uv run --with UnityPy==1.25.4 --with pefile --with capstone --with unicorn python -B tools/cantina_modern_home_state_output.py
node --test tests/cantina-modern-home-state.test.js tests/cantina-modern-home-state-output.test.js
uv run --with UnityPy==1.25.4 --with pefile --with capstone --with unicorn python -B tests/test_cantina_modern_home_state.py
node --test tests/cantina-modern-home-state-browser.test.js
```

The browser uses one temporary loopback-only server/browser profile, allows only `/starwars/` package/vendor paths and blocks external requests. The source-selected conditional desktop view has **400 draw calls / 173,431 triangles**, GPU memory **313 geometries / 122 textures**. Its normalized endpoint matrix differs from b904's unnormalized authored matrix by at most **8.12e-7**. Mobile 390×844 changes aspect only; desktop is 1461×822. It does not create a wide overview. Source default/full room presentation retains b904's explicit unsupported shader/dynamic-content limitations. End-of-test ownership counters show all created resources released (354 geometries, 401 materials, 175 textures/images, 9 skeletons), with zero live owned resources. No API/helper/external traffic; browser/profile/server are closed in finally blocks.

Evidence, screenshots, numeric readbacks and exact file inventory are under `work/cantina-modern-home-state/`. Screenshots corroborate the conditional camera/output demonstration only. A test initially used exact equality after matrix decompose/recompose; it was corrected to a 1e-12 numerical tolerance, without changing source data or camera math. Source hashes and historical report hashes are checked separately.

Unsupported transitions require exact original inputs: live GameConstants overrides; retained scroll and focus/drag/unlock/popup state; additional/solo/brain/timeline cameras and activation IDs; actual output lens/aspect overrides; full auto-rotate/zoom/Brain blending; runtime UI mount; current event/account prop visibility; broader Home-exit SceneUtil restore ordering and the original-main snapshot; and the active target/HDR/view/write/blit/output descriptor listed above. None is filled with synthetic account state, an unrelated camera, exposure fitting or an invented timeline seek.
