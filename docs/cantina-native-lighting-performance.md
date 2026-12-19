# Cantina lighting and frame pacing — 12 December 2026

Native evidence: read-only Unity cache inspection of `env_home_screen_cantina_01_pre`, shared shader/resource containers, and the twelve cached avatar prefabs. Local evidence is in `work/cantina-lightmap-audit-20261212.json` and the recovered ShaderLab declarations in `work/*-ShaderLab.txt`.

## Implemented

- Retain fractional display-frame time. The previous timestamp reset quantized 30/60 FPS targets down on displays such as 75 Hz. Cadence tests cover 60, 75 and 144 Hz. Targets remain 30 FPS for idle animation and 60 during camera interaction; rendering pauses behind the account dialog or a hidden tab.
- Update names, levels and GP in existing cantina labels. Rebuild skeletons/stands only when account order or the represented portrait/model changes. Removed the duplicated initial roster build.
- Freeze the static room world-transform traversal and avoid identical label position writes.
- Extract the floor/ceiling three-texture shader inputs. Native ShaderLab labels identify mask R as layer 2 and mask G as layer 3. Browser reconstruction blends those layers with separate native UV transforms and tints in one unlit draw pass.
- Extract native avatar matcap images. Single-layer variants use inexpensive matcap shading, mask R for matcap influence, optional G/B tints and B emission according to native keyword properties. Dual-layer variants retain the prior material pending full reconstruction.
- Hologram rims now use native rim power/enable properties. Scan and emission masks retain independent texture transforms. Existing single-pass holograms and disabled cantina shadow maps remain.

## Validation and limits

11 focused rendering/layout/privacy tests passed, plus a production browser check that retains stand UUIDs while changing GP and level. No shader or page exceptions were observed. The companion returned the exact current built JavaScript. No companion restart, account switch, cancellation, battle or purchase was required.

Eight-avatar bounded software-renderer comparisons retain 138 draw calls and 99,154 triangles. Baseline mean render submission CPU time was 7.89 ms; final sample was 6.39 ms, but software-frame means were 322 and 325 ms respectively. These noisy samples do not establish a hardware FPS improvement. Production smoke evidence: `work/cantina-production-check-20261212.json`; capture: `work/cantina-production-20261212.png`.

This is a partial native shader reconstruction, not full game lighting/FX parity. The initial audit found built-in lightmap index 65535 on all 202 inspected room renderers, but that was incomplete: it missed the custom LightmapParameters/EnvironmentLightmapIndices bindings recovered below. Native point-light records are retained, but no expensive set of per-pixel point lights, bloom passes, or particle effects was added. Three-texture blending and matcap expressions are browser reconstructions from native material/property metadata, not a verified decompilation of the compiled GPU program.

## Follow-up: large-window resolution budget

The 3D drawing buffer now has a 1920×1080 pixel ceiling, including on high-DPI and 4K displays. HTML labels and account controls remain at native display resolution. Resize recomputes the ceiling; adaptive scaling reacts above 120% of the frame interval (previously 150%) after a shorter sample window and never raises resolution above the ceiling. This bounds fragment work rather than promising a hardware frame rate.

Native hologram `_Tint` and `_TransparencyAmt` now replace the previous untinted, fixed-0.85 opacity reconstruction. The property names/defaults come from `work/Holo-Unlit(No-Lightmap)-ShaderLab.txt`; the compiled GPU program remains unreconstructed. No additional lights, shadow maps, post-processing passes or particle draws were introduced.

Validation: 14 focused Node tests passed, production build succeeded, and a bounded render-only browser check blocked every companion API request so the active user job was untouched. The browser check verifies pixel limits at 1440p and after resizing to 4K, no page/shader errors, and no frames rendered behind the account dialog. See `work/cantina-pixel-budget-check-20261212.json`. Software rendering verifies behavior only; no hardware FPS gain is asserted.


## Native patrons and animation transitions

The source prefab contains animated patrons that the static room export had intentionally omitted. `tools/export_cantina_patrons.py` now exports twelve active native actor instances, with the original instance matrices, meshes, bind rigs, textures, Avatars and referenced idle clips. The static exporter excludes those actors' rigid props as well, so cups/weapons are not duplicated in the room and on the animated rig. The room GLB now contains 123 static renderer nodes; patron props move with their original bones.

Nine patrons also have compatible native non-locomotion fidgets: drinking, conversation, looking over the shoulder, cleaning the bar or playing at the table. The runtime blends into and back out of these clips over 350 milliseconds, with staggered scheduling. Walking/root-motion behaviours are excluded from these ambient fidgets. Native animation updates stop outside the camera frustum and behind the account dialog/inactive browser tab. Authored patron bounds also keep account avatars out of those occupied spaces. Native unlit actor materials now remain unlit instead of gaining unrelated PBR lighting.

The first room frame snaps directly to its Cantina view, rather than easing in from the former battle camera. The home view is framed around the native bartender location, with room orbit/zoom controls still available. This framing is a browser composition, not yet a recovered game-camera definition.

The bounded browser check loaded all twelve actors, rendered their authored transforms and observed no page/shader errors. All companion API calls were blocked. Direct canvas capture worked after whole-page screenshots repeatedly stalled on the software compositor. The inspected frame used 127 draw calls and 84,266 triangles before the closer framing; these are bounded scene counts, not a hardware FPS claim. Full room material, runtime feature-layout, particle, lighting and Wwise sound reconstruction remain incomplete. The source contains 204 active particle-system objects, including many one-shot unlock/reward effects: they must not all run continuously merely because their prefab flag is active.


## Recovered baked lighting and native GPU programs

The room carries its baked-light assignments in 121 `LightmapParameters` components and a root `EnvironmentLightmapIndices` component, rather than the built-in renderer index. The source includes a 512×512 `Lightmap-0_comp_light` RGBM atlas. The static room now exports 98 corresponding per-renderer assignments, secondary UVs and their native atlas scale/offset. These transforms are baked into glTF `TEXCOORD_1` after the single image-origin conversion. The atlas sampler clamps at its borders. Other assignments belong to props within the separate actor exports and are not yet connected; this is not a claim that every original binding is restored.

The recovered pixel programs multiply atlas RGB by its alpha and `unity_Lightmap_HDR.x`. The browser uses Unity's gamma-space RGBM default multiplier of 5; the native runtime uniform has not been captured. Unity's reference defines [LIGHTMAP_RGBM_MAX_GAMMA as 5](https://github.com/Unity-Technologies/Graphics/blob/master/Packages/com.unity.render-pipelines.core/ShaderLibrary/EntityLighting.hlsl). Room texture/colour arithmetic stays in gamma space and writes display-gamma RGB directly, bypassing Three's redundant output encoding for these native materials. This avoids a per-fragment decode/re-encode pair. A future linear post-processing target would need an explicit conversion. Colour textures, masks and RGBM data are no longer mixed through incompatible texture colour-space settings.

`tools/disassemble_cantina_shaders.py` now decompresses the native player shader blobs and calls Windows `D3DDisassemble`. The current player stores variants in `m_PlayerSubPrograms`, which the earlier ShaderLab export omitted. Recovered assembly and named constant-buffer/texture bindings are under `work/native-shaders/` for four shader families: basic lightmapped texture, tiled/tinted/emissive lightmapped texture, three-texture mixer, and unlit hologram. Exact native culling, depth-write and blend values are retained in new exports, replacing blanket double-sided rendering.

The unlit hologram implementation now follows the recovered vertex/pixel programs: projected screen coordinates, two RGB scan samples scrolling at 5 and 0.15 cycles per second, a two-pixel-on/two-pixel-off alpha stripe, native effect blend and transparency, vertex-computed rim colour, and the original small view-space morph expression. It no longer substitutes mesh-UV scanlines or a smooth opacity pulse. Emissive room materials now use the native blue mask channel and IllumAmt expression; the compiled pixel program samples the mask with MainTex UVs, despite a serialized Mask_ST field.

Validation: 24 focused Node tests and two atlas/export checks passed. The staged browser rendered all 98 lightmapped static meshes and twelve animated patrons without page/shader errors, with all companion APIs blocked. Direct capture `work/cantina-native-lightmaps.png` shows the restored coloured table illumination, baked shadows and wall lighting. At the same inspected view it retained 100 draw calls and 70,727 submitted triangles; no bloom, shadow map or extra scene pass was introduced. Software-render timing is not hardware FPS evidence. Runtime feature-layout selection, remaining actor-prop atlas bindings, the other shader variants, particle systems and native Wwise audio still require work.


## Animated patron props (staged follow-up)

Shared custom lightmap-binding extraction now also runs for patron exports. The two active lightmapped props under native animated actors keep their secondary UV atlas coordinates, one-bone attachment rigs and original placement. Remaining custom bindings in the prefab are inactive/unexported objects; the active export has 98 room bindings plus two patron props. No extra lighting pass, dynamic shadow map or scene light was added. Structural tests verify both UV1 and skin attributes on those props.
