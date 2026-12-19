# Modern Cantina room runtime

This milestone adds a standalone room factory, genuine native skinning, direct source-curve playback for three original NPCs, LegacyAnimation playback and translated equations for the two main environment shader paths. It consumes the immutable extraction at **`1e21851b8f3f6ac8711b7c41db4c126d496114c5`** without modifying it.

It is a functional room runtime, **not full native game rendering or live home-state parity**. The main app, Modern-default/Classic selector, account actors, navigation, arrivals, HUD, Roster Room and hosting remain primary-owned. No manual-battle work was performed.

## Factory and asset contract

Import `assets/cantina-modern-runtime/room.mjs`. It imports only sibling runtime modules; **Three.js is injected**, not bundled or imported a second time.

```ts
type FogInput = {
  enabled: boolean;
  mode: 1 | 2 | 3; // native Linear / Exp / Exp2 ordinal
  start: number; end: number; density: number;
  color: [number, number, number];
};

type Options = {
  THREE: typeof import('three'); // tested with the project's compatible Three API
  resolveAsset: (pinnedPackageRelativePath: string) => string | URL;
  fetcher?: typeof fetch;       // defaults to globalThis.fetch
  signal?: AbortSignal;
  nativeGlobals?: {
    lightmapDecodeMultiplier?: number | null;
    fog?: FogInput | null;
  };
};

type UpdateInput = {
  clipSelections?: Record<string, string>; // native actor GO ID -> supported source clip ID
  legacyTimes?: Record<string, number>;   // Animation component 4463 or 4464 -> source clip seconds
};

createModernCantinaRoom(options: Options): Promise<{
  root: THREE.Group;
  update: (elapsedSeconds: number, input?: UpdateInput) => boolean;
  getMarkers: () => MarkerResult;
  getCameras: () => CameraResult[];
  getDiagnostics: () => Diagnostics;
  dispose: () => void;
}>;
```

The browser requires WebGL2-compatible Three.js, Web Crypto and `createImageBitmap`; use HTTPS or loopback. `fetcher` must return a fetch-compatible response with `ok`, `status` and `arrayBuffer()`. Every call receives `{signal: internalSignal, credentials: 'same-origin'}`. The runtime neither discovers credentials nor refreshes authentication.

Example under an existing protected `/starwars/` mount:

```js
import {createModernCantinaRoom} from './assets/cantina-modern-runtime/room.mjs';

const abort = new AbortController();
const room = await createModernCantinaRoom({
  THREE,
  resolveAsset: path => new URL(path, protectedApplicationBaseURL),
  signal: abort.signal,
});
scene.add(room.root);
// Parent chooses its own camera, or an explicitly labeled source/review camera.
const choice = room.getCameras().find(c => c.id === 'authored');
// Parent render loop:
room.update(roomElapsedSeconds);
renderer.render(scene, chosenCamera);
// Scene replacement:
room.dispose(); // or abort.abort(); both release only this instance's resources
```

`resolveAsset` receives **package-relative paths**, starting with `assets/cantina-modern/` or exactly `assets/cantina-modern-runtime/support.json`. It must preserve any private mount prefix. There is no device address, origin, API, account endpoint or assumed root hosting in the factory. Module URLs remain relative to the imported room module. Loading works under both `/starwars/` and `/` in the fixture.

Runtime inputs are `support.json`, the original `scene-spec.json` / `native-animation.json`, and referenced original mesh buffers/PNGs. Scene/animation JSON and every requested mesh/PNG are checked against the source hashes recorded by the support/base package. The containing runtime module/support files are trusted deployment artifacts pinned by the local commit and final file inventory; there is no claim of remote attestation. The runtime does not fetch the reference screenshot, shader evidence reports, game installation, game RPC or helper APIs.

## Ownership, cancellation and teardown

The parent owns mounting, renderer, active camera choice, frame clock, accounts and scene lifecycle. The factory creates an unmounted root and does not create a renderer, loop, server, timer or event feed.

- Load operations are serial and abort-aware, including checks after fetch, body read, hashing and image decoding. A decoder finishing after cancellation closes its bitmap and never attaches it. Pre-aborted loads fetch nothing.
- Failure or cancellation releases partially created resources. A signal aborted after resolution disposes the resolved instance. `dispose()` is idempotent and detaches this root; it does not dispose a parent renderer, scene, caller materials, caller geometries or another room.
- Shared source mesh attributes, selected-submesh geometry, texture images/samplers and compatible material/ST combinations are cached **within the instance**. No global cache couples one room's disposal to another. Textures are not cloned per material. Material-local uniforms preserve texture ST without mutating shared samplers.
- Owned geometries, materials, textures, skeleton bone textures and bitmaps are released exactly once; geometry/texture/material caches and node/draw references are cleared. `getDiagnostics()` remains callable after disposal. `update()` returns false after disposal; `getMarkers()` then throws, and `getCameras()` returns an empty array.
- Invalid clip selections are rejected before the update changes the pose. Unknown actors/clips and unsupported source clips cannot be used as retarget inputs. Input dictionaries are stateless: repeat desired overrides on each update.

The isolated fixture verified early cancellation, mid-texture cancellation, corrupt-texture integrity failure, late bitmap decoding, caller-owned resource survival, repeated disposal, reentry and GPU geometry/texture return to zero. It uses one browser instance and closes its server/browser/profile in `finally`.

## Coordinates, hierarchy, geometry and markers

The runtime builds all **1,723** original GameObject transforms and all **462** renderer records. Native local TRS, layers, `activeSelf`, ancestor visibility, submesh ranges, index winding and renderer enable flags are preserved. Camera culling uses the original native layer mask. Authored state is not current account state.

`room.root` is a normal scale-1 mounting group. Its `unity-native-space` child performs the **single** Unity-to-Three reflection `C = scale(1,1,-1)`. Native scene nodes retain their original numeric local transforms beneath it. Cameras use `C × nativeCameraWorld × C` under the positive mounting root. No Classic `.72` room multiplier or approximately `1.982143` NPC multiplier is applied.

Original static-batch vertices already occupy world/batch-root space. Their draws use `geometryWorldMatrix` under the converter child, with the native `firstSubMesh/subMeshCount` selection; their GameObject node TRS is **not applied again**. Their visibility follows the original hierarchy even though the draw is separated from that hierarchy. Non-batched and skinned draws remain under their original node.

Every source node has `userData.nativeNodeId` / `nativeTransformId`; every draw has `nativeRendererId`, `nativeNodeId` and `staticBatched`. These are source references, not account identities. No account character is added or repositioned.

`MarkerResult` contains:

| Field | Contract |
| --- | --- |
| `coordinateSpace`, `nativeToRoomMatrix` | Source coordinates/units and the column-major C conversion; parent mounting transforms are additional |
| `markers` | Original named marker records, native world matrices and original renderer-derived bounds copied from the base package |
| `centralBoardNodeId` | **244**, `home_holotable_campaign`; physical table AABB `(-3.994518,-.010981,.926037)`–`(-2.055898,1.151739,3.255103)` |
| `doorNodeId`, `floorNodeId` | **1423**, animated physical door; **912**, main floor |
| `entry` | `{status:'physical-door-candidate-only', nodeId:'1423', verifiedArrivalMarker:null}`; no invented player-entry marker |
| `colliders` | Original collider metadata and source GO references, not a generated walk mesh |
| `bodyMeasurements` | Body-only authored-skinned measurements below, with source renderer/mesh/method and original head-bone references |
| `headAnchors` | `{actorNodeId,nodeId,name,positionNative,object}`; `object` is the actual original head-bone Object3D, whose `getWorldPosition()` includes animation/conversion/mounting |

For an authored source point, apply `nativeToRoomMatrix` and then `room.root.matrixWorld` to obtain the parent's current world point. Convert all eight corners when transforming AABBs. Bounds in the metadata are native authored bounds; they are not animated swept bounds or authoritative walkability. The floor includes off-room/non-walkable areas. No navmesh, gathering ring, arrival queue or route was invented.

Measurements use only each original **main body mesh**, original bone world matrices, original inverse binds and original vertex weights. Separate tools, weapons, coat proxies, finger proxies, holograms and effects are excluded. Intrinsic clothing/hair within the main mesh remain; these are body mesh heights in native units, not medically calibrated stature or metres.

| Actor source GO | Body renderer | Authored-skinned height in native units |
| --- | --- | --- |
| Feyzara 753 | 4484, `feyzara_mesh` | **1.8748843606** |
| B7N5 1680 | 4479, `protocoldroid_mesh` | **1.8805195778** |
| Jawa 1456 | 4482, `jawa_salvager_mesh` | **1.3350448368**, including its original `.7` actor scale |
| Pyke 624 | 4483, `cantina_pyke_storekeeper_mesh` | **1.8448420160** |
| Gonk 880 | 4478, `gnk_droid_mesh` | **1.3708454700** |

These measurements help the primary compare an imported account actor's body height and head position. They do **not** prescribe a universal actor multiplier. The exact native floor, bar step, doorway, Events cylinder and foreground Era table evidence remains in `getMarkers().markers` and the immutable base report.

## Native skinning and playback

All nine SkinnedMeshRenderers bind to their exact original scene bones. Inverse bind matrices come from the original mesh, not a computed replacement pose. Unity meshes with one index channel and no weight channel use a verified rigid weight of 1; the generator validates the original channels 12/13 before admitting this case.

With source vertex `v`, native bone world `B` and native inverse bind `I`, the result is `parentWorld × C × Σ(weight × B × I × v)`. Three's attached skinning uses identity bindMatrix and the current mesh-world inverse to avoid multiplying the renderer transform twice. No skeleton is retargeted to a different patron or owned character. The fixture independently compared authored skin bounds against the source computation, not merely finite matrices.

The generator decodes original streamed cubic coefficients, dense sample arrays and constants, keeping their source offsets/times. Transform path hashes are checked against each original Avatar TOS and resolved uniquely within that actor, accounting for the native `Scaler` wrapper. Quaternions are normalized after evaluating their original component curves. Original LegacyAnimation Hermite/step keys are used directly; the two supplied legacy clips have unweighted keys.

`update(elapsedSeconds)` uses a finite absolute elapsed time, not a delta. It is deterministic and does not advance time internally. It applies the source default state's directly referenced clip at its original speed (1 here), using the clip's original loop flag. Animator state-machine transitions, random choices, blending, IK and Humanoid muscle reconstruction are not implemented.

| Native actor | Source controller / default state | Default clip | Runtime status |
| --- | --- | --- | --- |
| Feyzara 753 | 443, `Idle_HandsOnCounter` | `sharedassets2.assets:427`, `hmn_feyzara_idle_02` | 95 direct transform tracks; native clean 425 and idle 426 also supported |
| Jawa 1456 | 444, `Idle` | `sharedassets2.assets:431`, `hmn_jawa_salvager_cantina_Idle01` | 71 direct tracks; original fidgets 428/429/430 also supported |
| Pyke 624 | 445, `Idle_Sitting` | `sharedassets2.assets:433`, `hmn_cantina_pyke_storekeeper_idle` | 56 direct tracks; original fidget 432 also supported |
| B7N5 1680 | 442, `Idle` | 424 | Native authored skinned pose; playback disabled. Humanoid muscles and unresolved path hash 1589009365 require actual reconstruction |
| Gonk 880 | 446, `Walk` | 434 | Native authored skinned pose; clip disabled because hashes **3978723492** and **4091673000** have no match in its installed Avatar/hierarchy |

All original Animators have `m_ApplyRootMotion=false`. Root motion and omitted Humanoid channels are not applied. A supported `clipSelections` override must belong to that same native actor; there is no gesture invention or cross-character retargeting. Nine original NPC clips have complete direct Transform-path support. No claim is made that this reproduces their whole Unity Animator controller.

Legacy Animation **4464** on door 1423 autoplays the original `home_door_open` clip, wrapping at its last key **85.40000153 s**: opening 10–10.33333302 s to +2.5 Y, closing 15.83333302–16.23333359 s. Its muscle metadata stop time of 1 second is not used as the legacy duration. Original door audio event names/times remain in the source package; this runtime plays no audio.

Legacy Animation **4463** on Events mesh 349 does not autoplay. The parent may explicitly supply `legacyTimes: {'4463': seconds}` to evaluate its original 2.01666665-second position curve and `Card Container.m_IsActive` step keys. This is a proven source-clip seek interface, **not** an invented account-unlock transition or live Events-content loader.

## Material behavior and evidence boundary

The generator reads the pinned installed `resources.assets` and disassembles **32 valid original D3D bytecode containers** for shaders 796 and 808 using Windows' D3D disassembler. Native payload/container/normalized-disassembly hashes and exact entry offsets are recorded in `work/cantina-modern-runtime/shader-evidence.json` and its assembly files. No installation data is modified.

Unity 6 stores these variants in `m_PlayerSubPrograms`; `m_SubPrograms` is empty. The earlier inspection error was corrected by reading the populated player arrays. Entry 20 is the `LIGHTMAP_ON` fragment variant; original parameter metadata links `_EmisTint` to byte offset 48, `_Tint` to 64, and MatCap `_Brightness` / `_MaskAmountGreen` to 80/84.

The two translated paths are:

- `resources.assets:808`, **Custom/Env/Lightmap, Emission and Fog**.
- `resources.assets:796`, **Custom/Env/Lightmap, Emission and Fog w MatCap**.

Their core equations are:

```text
baseTint = main * (1 + mask.r * (Tint - 1))
matcapFactor = mix(1, 2 * Brightness * matcap, mask.g * MaskAmountGreen)  // 796
litRGB = baseTint.rgb * matcapFactor.rgb * lightmap.rgb * lightmap.a * LightmapHDR.x
out = lit + mask.b * EmisTint
out.rgb = mix(fogColor, out.rgb, saturate(vertexFogFactor))
```

Alpha operations follow the source four-component arithmetic; lightmap multiplication applies to RGB. UV0/MainTex ST, UV1/lightmap ST, view-normal MatCap UVs, vertex fog interpolation and main shader property defaults are implemented. The recorded D3D vertex fog uses `max((1-reversedClipZ/near)*far,0)`; the WebGL perspective equivalent is evaluated from view depth and the current camera's near/far to avoid clip-subtraction precision loss. Orthographic/nonstandard projection parity is unverified. In particular, the native `_MaskTex` and `_MatCap` defaults are **black**, while `_MainTex` defaults white. An initial white-mask error was caught during visual inspection, corrected from source properties and covered by the GPU check.

The browser evaluates the actual translated GLSL into a float render target for both shaders, with and without a mask texture. Results are compared against a separate interpreter executing the **recorded original D3D pixel instructions**, not against a restatement of the GLSL formula. These are synthetic numeric test inputs only, not room art or evidence of native global values.

Remaining rendering limits are material, not hidden:

- **`unity_Lightmap_HDR.x` is engine-populated and not established by the static package.** Default behavior samples the original encoded lightmap with multiplier 1 and reports `rawEncodedLightmapFallback:true`. A parent may supply a confirmed positive `nativeGlobals.lightmapDecodeMultiplier`; the tests' value 2 is a test input, not a discovered game setting.
- Authored `RenderSettings` fog is the default source record. `EnvironmentComponent` has different fog values; native live override precedence is unknown. The parent may provide a confirmed fog record or null to disable it explicitly. No live state is fetched.
- Original texture wrap, point/bilinear/trilinear filtering, anisotropy, ST and raw color flags are retained. Images decode with no premultiplication or color-space conversion; the source flag 1 is sampled as raw data. Native live output color processing/postprocessing is unverified. Two source textures declare mips, but the immutable base has only their base PNG level: generated mips are a declared limitation.
- Source culling, depth comparison/write, blend factors and queue/sorting order are applied where represented. The translated main paths are opaque source passes. Unsupported shader programs use an explicitly diagnosed original-texture/basic fallback; their source render state does not turn that fallback into native program parity.
- Hologram scanline/vertex programs, flags, script-driven UV/rotation motion, particles, advanced stencil/multipass behavior, bloom and native NPC Master Lit shading remain unsupported. Source payloads/parameters are preserved in the base package. No procedural lookalike art or screenshot plane substitutes for them.

The tested runtime creates 401 material/ST combinations: 322 use the translated main equations, 79 use diagnosed fallback programs. It decodes 175 needed original textures and constructs 354 unique selected-submesh geometries, nine skeletons and the full source graph. These counts describe cached runtime resources, not visible draw calls or full native parity.

## Cameras, diagnostics and parent integration

`CameraResult` has `{id,camera,source,controller,nativeCamera,arcYawOffset,presentation,livePoseVerified}`. `controller` preserves the original arc clamp, 1.8-second auto-rotate setting and weighted ease curve; `nativeCamera` preserves the native camera component metadata. `authored` uses the exact installed embedded arc rig, FOV 40 and original near/far/layer mask; `review-arc10` uses a local +10-degree offset inside its source [-35,+35] clamp. Both have `livePoseVerified:false`. No camera automatically becomes the parent's active camera. Parent code owns aspect, viewport, choice and framing; a 390×844 fixture capture is a narrow desktop-browser viewport, not proof of a native phone camera policy.

`Diagnostics` provides source/base identity, resource creation/release/live counts, source node/renderer/skin counts, material/fallback coverage, supported and blocked actor clips, omitted/unresolved bindings, authored layout/state references, source-relative requested paths, selected/unresolved globals and disposal errors. It does not expose resolved private URLs or account data. Unsupported paths stay visible as limitations.

Primary integration should mount this room as Modern while keeping Classic separate/selectable and making Modern the app default. Keep account/HUD/task/reward/arrival state independent. Use the actual Campaigns table bounds, floor/door evidence and body/head references to calibrate account actors and routes. This branch does not add those actors, modify their walk assets, implement a gathering route or change either app's selector.

Dynamic Campaigns MonCal assignment, Jyn/Events-content bindings and live lock/visibility state remain missing. The static MonCal is still at its original behind-bar position. The native source state and legacy clip bindings are retained; nothing was moved or substituted to imitate the reference.

## Checks, captures and reproduction

```powershell
uv run --with UnityPy==1.25.4 --with numpy==2.4.2 python -B tools/cantina_modern_runtime_support.py
uv run --with UnityPy==1.25.4 python -B -m unittest discover -s tests -p test_cantina_modern_runtime_source.py -v
node --test --test-concurrency=1 tests/cantina-modern-runtime-animation.test.js tests/cantina-modern-runtime-browser.test.js
git diff --check
```

Four Python source checks and five Node checks pass. They verify the immutable base and historical reports, original rigid skin representation, body measurements, Avatar/clip/default-state links, scalar timing, legacy curves, shader program/default links, actual GPU shader arithmetic, real source skinning and browser lifecycle behavior.

`work/cantina-modern-runtime/browser-check.json` records the measured run. At the fixed +10-degree review camera, t=0 versus t=1.5 s gives approximately **0.128416 native units** maximum sampled Feyzara vertex displacement and thousands of changed framebuffer pixels within its projected body region. The three desktop frames preserve camera/viewport; mobile is a separately labeled viewport capture. Each supported NPC also has two `npc-<source-id>-t*.png` captures: a fixed local review camera and temporary masking of other draw objects isolates its original body mesh without moving or retargeting the actor. Those probes measure approximately .126718 (Feyzara), .065497 (Jawa) and .026298 (Pyke) native units of sampled vertex movement, with changed body pixels for all three. They are diagnostic views, not native live camera or whole-scene visibility evidence. Matrix agreement alone was not treated as animation proof.

The desktop check renders **416 calls / 172,440 triangles**; GPU allocation is **310 geometries / 120 textures** at that view. The mobile view renders **344 calls / 161,873 triangles**. After disposal and reentry teardown, GPU geometry/texture counts return to **0/0**. No page/shader errors or external/helper/API/game requests occur. These are fixture observations, not hardware FPS claims.

Captures: `desktop-t0.png`, `desktop-t1.5.png`, `desktop-t3.png`, `mobile.png` and motion evidence under `work/cantina-modern-runtime/`. The fixture closes its browser/server and deletes only its own temporary profile. It does not build the main app, launch the game, deploy, push or touch the actor worker.

Full base/final commit, exact new-file inventory, source evidence hashes and final status are provided by the milestone handoff and `work/cantina-modern-runtime/`. The immutable extraction and four historical untracked reports remain preserved.
