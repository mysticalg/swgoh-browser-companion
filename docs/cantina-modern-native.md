# Original Modern Cantina asset and layout package

This local package exports the **installed Modern home scene**, preserving Classic unchanged. It is usable for static Three.js scene review and as native layout/material/animation evidence. It is **not** a claim of completed runtime scene integration, current account state, native shader parity, or animated NPC playback. The main owner still implements Modern as the default and Classic as an explicit choice.

## Verified source identity

The supplied reference was inspected before extraction. Its SHA-256 is `79573713dbaf7245d6e8e31dfe173c5243b14ada9ad364b810af0d2385df7945`. It shows the Campaigns table, Events cylinder, foreground Era Journey table, bar and patrons. The reference is evidence only; the renderer never loads it.

The Modern room is not another revision of the old cached prefab. It is already embedded in the installed player:

| Source | Exact identity |
| --- | --- |
| `SWGoH_Data/level2` | Build index 2, `Assets/Scenes/scene.home_scene.unity`; root GameObject **18**, Transform **1742**, `env_home_pre`, identity TRS |
| `level2` SHA-256 | `593a38839dc94023ce60c446a4d54ad8696169f38ab1defcbb29373a9d5cb58d` |
| `sharedassets2.assets` SHA-256 | `3c7193e57ffe713dff71b80eec1ec2372861007d5f07fd8f9365706804809917` |
| `resources.assets` SHA-256 | `83f0811ad9222b45c80dcdbd022dbea468d106127a62a68efea34fe3ebb121b2` |
| Classic cache source | `env_home_screen_cantina_01_pre/906db6484d3833000000000000000000/__data`; root `env.env_home_screen_cantina_01_pre` |
| Classic SHA-256 | `6742c75957d633202d054174914d110ba9df789fdc54fe8c1dec8868765e961b` |

The installed `globalgamemanagers` BuildSettings lists Main, Reboot and this home scene, using Unity **6000.3.27f2**. That proves the compiled scene identity, not which scene a live game currently selected. No game was launched.

The installed Modern hierarchy contains `env_campaign_table_pre`, `home_holotable_campaign`, `env_events_table_pre`, `home_holotable_events`, `env_holotable_table_pre` / `home_holotable_era`, `Prop Campaign`, `Prop Event` and `Prop Era`. These separate tables and the Events cylinder are visible in the isolated textured review. Classic instead has the old per-mode table/icon hierarchy. This conclusion uses names, actual meshes, layout and component references, not file timestamps.

[`source-proof.json`](../assets/cantina-modern/source-proof.json) records all 13 source file paths, byte counts, full hashes, native external-file indices/GUIDs, catalogue selections and tool versions. In particular, `level2` file IDs 1–4 resolve to `globalgamemanagers.assets`, `sharedassets2.assets`, `resources.assets`, and `Library/unity default resources`. The last dependency is the installed `Resources/unity default resources`, **not a generated Quad**. Shared shader dependencies also resolve through `sharedassets0.assets` and `Resources/unity_builtin_extra`.

The local `manifest.data` has 12,042 package entries and SHA-256 `5b42010148d22d6c41cb19e1be5f1b7cfd198f72ba0f6479d66a2210dc58cef6`. Its UInt64 version is converted to the actual cache key using two little-endian UInt32 words, high word first, then 16 zero hex digits. Relevant exact selections are:

| Package | Catalogue version | Cache revision | Role |
| --- | --- | --- | --- |
| `env_home_screen_cantina_01_pre` | `5239495681738225741` | `906db6484d3833000000000000000000` | Classic comparison and matching-class schemas only |
| `rotation_camera_rig` | `18137480830392472528` | `b846b5fbd01300000000000000000000` | Matching camera script schemas |
| `homebaseui_v2_view` | `9741520189984519433` | `00d5308709b552000000000000000000` | Matching UI/script schemas; its HomeBaseView is contextual evidence, not a proven active Modern controller |

Catalogue download sizes differ from decompressed/recompressed cache sizes. They are not treated as file hashes. No CDN request was needed. The two LocalLow `Library` files contain only 16-byte format headers; Progressive contains Audio, while local GameData was empty. The alternate Heroes Unity cache had UI/icon packages without a replacement home room.

## Delivered original data

- 1,723 GameObjects with native parent/child IDs, local position/quaternion/scale, world matrices, layer, `activeSelf`, and authored ancestor visibility.
- All **462** original MeshRenderer/SkinnedMeshRenderer records: 399 authored-visible, 63 authored-hidden. No unresolved mesh/material/shader/texture PPtrs remain in the traversed renderer graph. One material slot is a genuine native null (`guild_icon`, renderer 3882), kept null.
- 103 original mesh buffers, with indices, native submesh groups, position, normals, UV0/UV1/UV2, colors, skin indices/weights and bind poses where authored. Native mesh serialized hashes are separate from exported buffer hashes.
- 195 original decoded RGBA textures, including native format, dimensions, mip/stream metadata, image and original serialized hashes. PNGs are decoded originals; no painting, upscaling or screenshot substitution.
- 171 complete native material parameter records and 25 original Unity shader payloads with parsed shader metadata. Every texture slot retains native UV scale/offset and source pointer.
- Original baked `Lightmap-0_comp_light`, `sharedassets2.assets:222`, 1024×1024, native texture format 25 (BC7). Its `resS` stream starts at offset 2,348,224, size 1,398,128. Per-renderer lightmap index and UV ST remain in the spec. Original RenderSettings, LightmapSettings, lights and collider records are retained.
- 13 referenced original animation clips, five controllers and five Avatars, as serialized native bytes **and** decoded JSON; skin/bone references remain attached to renderer and hierarchy records.
- All 289 ParticleSystem and 289 ParticleSystemRenderer original serialized payloads, with per-object hashes and top-level timing/render metadata. Module bytes are preserved; the review loader does not simulate them.
- 805 native scene script headers with source class/MonoScript reference, payload size and hash. **669** also decode using a matching cached class schema with full byte consumption checked; 136 have explicit decode gaps. A class-name/size-compatible schema is evidence of serialized structure, not a substitute for running its controller logic.

[`inventory.json`](../assets/cantina-modern/inventory.json) is the exact per-file package inventory, with full SHA-256 and size for every payload except the inventory itself. It also includes the tiny loader and preview. No legacy files or app integration files were changed.

## Layout, physical scale and routing evidence

All values below are **unmodified Unity source units**, left-handed, before the Three.js conversion. Metres have not been independently calibrated. Bounds come from the referenced original renderer vertices, including selected native static-batch submeshes; bounds of groups include authored-hidden alternatives. No fabricated arrival points are included.

| Object / native GameObject | Native position or bounds (rounded; exact values in spec) |
| --- | --- |
| Root `env_home_pre`, 18 | position `(0,0,0)`, quaternion identity, scale `(1,1,1)` |
| Campaign physical table, 244 | AABB `(-3.994518,-.010981,.926037)` to `(-2.055898,1.151739,3.255103)` |
| Campaign complete table/prop group, 1373 | root `(-3.052001,0,2.096000)`; AABB `(-3.994518,-.010981,.696088)` to `(-2.031518,1.858974,3.255103)` |
| Campaign surface, 221 | position `(-3.023090,.984558,2.090144)` |
| Campaign UI prop, 579 | selectable component 5817; its own visible label bounds are **not** the table bounds |
| Campaign Reward Marker 488 / Tile Marker 1666 | `(-2.807086,-.007487,2.046394)`; native UI markers, not navigable gathering positions |
| Events group, 1606 | root `(-3.410000,0,4.630000)`, authored scale `1.2`; full bounds in `markers` |
| Foreground Era table group, 167 | root `(.22,.17,0)`; AABB `(-.692837,.167482,-1.479920)` to `(1.132837,1.744235,1.479920)` |
| Era UI prop, 1447 | its descendants bound a thin native icon quad; use the physical parent/table for room collision |
| Native physical door, 1423 | AABB `(-4.699992,-.000004,11.264993)` to `(-3.400000,2.290190,11.364996)` |
| Door frame, 1226 | AABB `(-4.859977,-.000012,11.169946)` to `(-3.240000,2.451202,11.421447)` |
| Doorway wall, 196 | AABB `(-6.050000,-.000012,11.169946)` to `(-2.050000,4,11.421447)` |
| Other bar arch, 1237 | AABB `(-12.900043,-.000056,-3.669586)` to `(-11.163996,2.979625,3.669586)`; distinct from the animated door |
| Main floor, 912 | AABB `(-13.000370,-.399878,-14.100000)` to `(11.500172,-.000194,18.478737)` |
| Bar floor, 757 | top near `.199866`, ordinary room floor top near zero |

The physical door has its own original `home_door_open` clip. This supports a **door candidate** for the owner's arrival routing. There is no verified player/account entrance marker, arrival sequence, traversable nav polygon or safe gathering ring in this evidence. `NavMeshSettings` decodes as an empty object. Floor AABBs include non-walkable/off-room areas; do not use them as a walkability map. Native prop BoxColliders are exported, including Campaign local size `(1.79,.8,1.85)`, center `(0,1.2,0)` under its original TRS.

Modern NPCs provide independent body references: Feyzara root 753 is scale 1, position `(-7.1,.21,-.33)`, authored body bounds Y `.208002`–`2.073987`; B7N5 root 1680 is scale 1, position `(-3.37,0,5.673)`, bounds Y `-.005235`–`1.877663`; Jawa root 1456 is scale `.7`. `bodyReferences` contains exact world scale and bounds. The Modern root does **not** carry Classic's `.72` multiplier, and these roots do not carry `2.7529764`. Imported account-character model normalization remains the owner's calibration task; do not simply apply either legacy factor or a guessed replacement multiplier.

## Authored state versus current runtime state

`level2:5093` (`HomeBaseCantinaLayout`) explicitly lists 12 `_cantinaProps` and the same 12 `_propsToEnableDisable`. `_cantinaCharacters`, `_cantinaActors` and `_conditionallyShownProps` are empty. `_dynamicPatronRoot` points to Crowd GameObject 1411, and the auto-rotate sequence delay is `.5` seconds. Empty lists do not prove that runtime systems never populate them.

Events unlocked mesh 349 is authored active, locked mesh 914 inactive; `events_enabled` 168 is active, `events_disabled` 1157 inactive. Serialized locks/placeholders elsewhere remain authored active and appear in the review. No account unlock state is inferred from them. Relevant control points are:

| Role | Source component | Verified association / unresolved part |
| --- | --- | --- |
| Campaigns | `level2:5817`, `SelectableCantinaV2Prop`, GameObject 579; script `globalgamemanagers.assets:4310` | Native table identity and sound key `Play_UI_table_campaigns_select_01`; custom 272-byte controller body not decoded |
| Events | `level2:5461`, `EventsCantinaProp`, GameObject 672; script 4221 | Separate locked/unlocked meshes, card objects and unlock Animation component 4463; custom 488-byte body not decoded |
| Era | `level2:5134`, `HolographicUnitCantinaProp` (script 5421), and 5332 `MarqueeCantinaProp` (script 6125), GameObject 1447 | Native Era table and sound key `Play_UI_table_era_select_01`; 60/288-byte bodies not decoded |

Campaigns and Era selection audio names are evidence only: no audio was packaged in this milestone.

**Reference differences remain explicit:** static MonCal GameObject 1217 is at `(-10.494,.201,4.213)` behind the bar, not at the reference's Campaigns operator position. It was not moved to fake a match. The exact dynamic operator assignment is missing. The current Jyn Erso (Undercover) hologram and rotating Events card art require the runtime content-to-prop association, which the inspected static scene does not prove. No unrelated unit/card was substituted. Dynamic Events card quads are present, including original built-in mesh 10210, but current card texture assignment is not established.

## Camera, lighting and animation evidence

The installed `resources.assets` contains root **9157**, `prefab.rotation_camera_rig_embedded`, controller **25190** `EnvironmentArcCameraController`, rotation Transform **12106**, CameraRoot **17664**, camera Transform **14350**, Camera **18586**. This is a distinct arc rig, not the old `homebase_camera_rig` horizontal camera.

RotationRoot is authored at `(8.88,0,0)`, yaw approximately `-90°`; CameraRoot local position is `(0,2.2,6.04)` with approximately `16°` pitch; Camera FOV is **40°**. The controller has `_autoRotateTime=1.7999999523`, yaw clamp **[-35,+35]**, and a four-key weighted ease curve. CinemachineBrain's default blend records style ordinal 1 and duration 1 second; the spec retains both virtual cameras, priorities, lens and transitions. **Runtime rig selection and exact live pose are not verified.** The review uses a stated +10° yaw offset within this native range to expose Campaigns, Events and Era together; the second screenshot uses the exact authored zero-offset camera.

Original environment settings include fog, ambient, native material render queues/keywords and lightmap ST. Both `RenderSettings` and `EnvironmentComponent` fog values are retained because they differ; active runtime override precedence is unknown.

Native material examples, preserved rather than approximated into source art:

- Campaign material `sharedassets2.assets:55`, `totem_campaign_planet_mat`: `_Hologram=1`, `_HoloRotationAmt=90`, `_HoloSpeedFactor=1`, `_MorphFPS=15`, `_MorphAmt≈.1`, `_EffectBlend≈.378`, plus original `_ScanTex`, tint, transparency and scroll parameters.
- Conquest hologram material 56: original scan texture, `_EffectBlend≈.474`, `_HoloColor`, rim and transparency parameters.
- `home_banner_era_wiggle_mat`, material 64: native `Custom/VFX/Flags with Lightmaps`, amplitudes left/right and front/back `.01`, up/down `0`, `_NoiseScale=.01`, `_Speed=.01`, original texture/noise inputs.
- Separate-alpha atmosphere materials preserve `_AlphaTex` and tint alpha. Original particle timing/seeds/loop/prewarm flags are exported independently.

These are **serialized values, not measured frame timings**. Full shader programs, RGBM/HDR decoding, emission, matcap, fog precedence, scanline/vertex animation, postprocessing and Unity particle simulation still need a production adapter. The review uses original textures, geometry and lightmap through MeshBasicMaterial, with preview lightmap intensity 2, double-sided faces and a limited separate-alpha/additive mapping; it does not establish native lighting parity. Null materials render transparent. Skinned meshes appear in authored bind pose; skeleton/Animator playback is not implemented by this tiny loader.

`native-animation.json` preserves complete controller transitions/TOS, Avatar data, clip bindings, streamed/dense/constant animation data, curves/events and original binary hashes. Important timing distinctions:

| Native clip / ID (`sharedassets2.assets`) | Serialized evidence |
| --- | --- |
| `holotable_events_unlock_animation`, 422 | Legacy, 60 Hz; position Y from 1 to 1.75; last position key **2.01666665 s**; Card Container active toggles at 0, .56666666, .68333334, .76666665, .83333331 s; Animation 4463 does not autoplay |
| `home_door_open`, 423 | Legacy, 60 Hz, wrap ordinal 2; last key **85.40000153 s**, opens between 10 and 10.33333302 s to +2.5 Y, closes 15.83333302–16.23333359 s; Animation 4464 autoplays |
| Door audio events | `PostAudioEvent`: `Play_AMB_SW_cantina_door_open_01` at 10.23333359 s and `Play_AMB_SW_cantina_door_close_01` at 15.76666641 s; media not extracted here |
| B7N5 idle, 424 | 30 Hz, muscle stop time ≈3 s, loop true; controller 442 |
| Feyzara clean/idle1/idle2, 425–427 | 30 Hz, muscle stop times ≈8.233337/8/6.900001 s; controller 443 |
| Jawa fidget1/2/3/idle, 428–431 | 30 Hz, muscle stop times ≈9.166667/11.166667/12.266667/10.766666 s; controller 444; fidget3 loop false |
| Pyke fidget/idle, 432–433 | 30 Hz, muscle stop times ≈12.200001/17.500002 s; controller 445 |
| `gen_gonkdroid_walk`, 434 | 30 Hz, muscle stop time ≈1.333333 s, loop true; controller 446; no account-character walking inference |

**Do not read the legacy clips' `m_MuscleClip.m_StopTime=1` as a one-second animation duration.** Their actual serialized legacy curve extents above disagree. No runtime playback duration was measured. IEEE nonfinite curve slopes are represented as strings (`"Infinity"`, etc.) in JSON; original binary bytes remain exact.

## Integration contract

```js
import {loadModernCantina} from './assets/cantina-modern/loader.js';
const room = await loadModernCantina({baseUrl, materialFactory});
scene.add(room.root);
// room.camera / room.spec / room.markers / room.draws / room.dispose()
```

The caller supplies a Three.js import mapping. `materialFactory({THREE,native,renderer,textures,spec})` is the production shader adapter hook; a native material can be null. Every draw exposes native node/renderer IDs in `userData`. The review flattens draws for static batching; the full original hierarchy remains in `scene-spec.json` for skeleton or controller integration.

1. Keep app/account/HUD/task/reward/arrival/manual-battle state outside both visual rooms. Select this package as **Modern default** and leave the existing Classic package available. This change does not edit that selector.
2. Native static-batch geometry is already in world/batch-root coordinates. Use `geometryWorldMatrix`, native `groups.first/count`, source indices and correct material slots. Applying the renderer node TRS again double-transforms it.
3. Apply Unity→Three conversion once: root scale `(1,1,-1)`; camera pose uses `C × nativeWorld × C`. Source matrices are column-major. Preserve units and calibrate replacement character bodies separately. Production culling/normal handling must respect the handedness change and original shader settings.
4. Apply runtime visibility and content state using original IDs, independently of HUD or navigation. The authored visible mask is only an initial evidence state. Do not treat locks, empty dynamic slots or the static MonCal position as current account state.
5. Derive collision/routing from the exported physical door, table and collider evidence, then validate independently. No walking routes were implemented. Do not reuse the Classic nav/scale unchanged.
6. Translate native materials/particles and bind skeletons/controllers as separate owner work. The original bytes and references are provided; this package does not claim animated shader parity.

## Missing proof and exact next input

The static Modern room is positively recovered; a source transfer is **not needed for its geometry/textures/lightmap**. Remaining gaps are:

- **Runtime controller/configuration:** a compatible serialized schema or read-only code evidence for `SelectableCantinaV2Prop` (script 4310), `EventsCantinaProp` (4221), `HolographicUnitCantinaProp` (5421) and `MarqueeCantinaProp` (6125), tied to the recorded installed build. Exact source objects and payload hashes are in the spec. The generator attempted to load installed IL2CPP type information but could not initialize against this metadata version; no bypass was attempted.
- **Exact reference dynamic assets:** an existing local content/config snapshot or source controller reference establishing the Campaigns operator prefab and Jyn/Events bindings. Needed transfer: that definition plus its manifest-selected original bundle name/version/key and dependencies. Those exact content keys cannot honestly be derived from the screenshot alone; they are unknown, not declared absent from every cache. No speculative unit extraction was performed.
- **Camera/state observation:** a user-provided existing capture or read-only saved runtime scene dump showing active prop states, embedded rig selection, yaw/position/lens and dynamic patron/content choices. A short native clip with timestamps would establish observed hologram/pan/unlock timing; static source values alone do not.
- **Shader/animation adapter:** production translation and native-vs-rendered comparison of lightmap decoding, emission/matcap/holograms, particles, material animation, body binding and runtime clip selection. Latest primary render adapter is not present on this older branch and was not overwritten.
- **Navigation/arrival:** native nav/entrance behavior or an owner-authored route backed by these physical bounds; no authoritative navmesh or account-arrival controller was recovered.

## Reproduction and checks

Only local files are read. The exporter forces one numerical/runtime thread and writes only this package and its evidence folder:

```powershell
uv run --with UnityPy==1.25.4 --with numpy==2.4.2 python -B tools/extract_modern_cantina_assets.py
uv run --with pillow python -B -m unittest discover -s tests -p test_cantina_modern_native.py -v
node --test tests/cantina-modern-preview.test.js
```

The browser fixture uses one Chrome instance, a loopback server and the already installed Three.js/Playwright libraries. `CANTINA_MODERN_NODE_MODULES` and `CANTINA_MODERN_BROWSER` override local dependency locations. It blocks external requests, verifies the source room identity and meaningful native draw coverage, captures the +10° review and exact authored camera, and closes browser/server in `finally`. There are no game/helper calls or root builds.

Review evidence: [`native-arc-preview.png`](../work/cantina-modern/native-arc-preview.png), [`native-camera-preview.png`](../work/cantina-modern/native-camera-preview.png), [`preview-check.json`](../work/cantina-modern/preview-check.json), extraction receipt and final milestone report. The preview proves original Modern static layout/assets, not the missing live content or full native rendering.
