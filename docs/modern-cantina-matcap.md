# Modern room original MatCap bridge

`modern-cantina-matcap.js` installs the immutable `assets/cantina-modern-matcap/` factory on the **existing** Modern room objects. `modern-cantina-cached-room.js` enables it by default; `matcap:false` is an explicit fallback/transport-regression option. Parent main, account feeds, shaders, room geometry, source animation, Holo69 and Minimap assets are unchanged.

The imported original packages are pinned by their delivery archive SHA256s:

- MatCap: `4ff5529341730ac04318444907a8c4dd60aafcf5f8d4d80ccc4402c681be3c8e`, 59 new files.
- Tint selector: `0d2a3065e1f9bd1ca48fb9541a4a2ba4c9c8e8aab6541561f1ed9be6dcdda7a9`, 30 new files.

Every archive member was checked for path traversal, type, allowed namespace and existing-file collisions before import. Runtime manifest pin: `583a10672b6f846faeb839789589fe524a30bf0d76c155cef1d6132e0cfe207c`. Source and program pins are `1dbdadd43f88fea55a830ffd4d56f127e83f6adfbb38b6df8e8763f23362efd6` and `5f9a7ccf31b92f5fb6ae092fe8e5a6260c700509be4be7e91538961dbd60ddbb`.

## Actual coverage and boundaries

Fourteen original bindings are installed: six rigid and eight skinned, including ten authored-visible draws and four that remain authored-hidden. Renderer4481/material135 keeps its prior material with a typed keyword-selection diagnostic. Importing the additional tint selector does **not** guess a live green-channel state or enable that fifteenth binding. Its source reconstruction and explicit caller-context API remain available for a later evidence-backed producer.

Native geometry, UVs, topology, group selection, render order, visibility, skeletons and actor transforms are retained. Existing source Gonk/B7N5 playback and base room animations keep their single original owners. There is no new renderer, RAF, mixer, skinning system, game call, account poll, global exposure or output transfer. Missing dynamic Home lighting evidence does not block the working fourteen materials.

The original factory's `nativeMatcapPoseLease.assertOriginalSource` is granted only after checking the actual original mesh payload against its SHA, skin indices/weights (including pinned single-index expansion proof), **ordered source-transform bone object identities**, exact source inverse-bind matrices and original identity bind matrix. The source matrices come from the existing room's exact nodes; a compatible-looking bone name or `nativeSkinVerified` flag is insufficient. The lease rejects later geometry/skeleton/bind-array replacement. Factory geometry guards independently verify source positions/normals/UVs/index groups.

## Parent API and frame policy

```js
const matcap = await attachModernMatcap({
  room, THREE, resolveAsset, fetcher,
  assetFetcher: existingRoomByteCache.fetch,
  signal,
  // Optional. Without this, an explicitly labelled APP review frame is used.
  getFrame: ({object, renderer, camera, time, derived}) => ({
    ...derived, provenance: 'specific native or explicit APP review source',
    named: {...derived.named, ...confirmedOrReviewSHAndLights}
  })
});
// Existing sole room clock; no second scheduler:
matcap.update(elapsedSeconds);
matcap.diagnostics();
matcap.dispose(); // BEFORE the original room is disposed
await matcap.settled();
```

The cached wrapper passes `options.getMatcapFrame` if supplied. The default `modernMatcapReviewFrame` uses explicitly **APP-authored review** SH constant0.18/key0.45, no point lights, as in the independent source factory proof. These values are not claimed as active native Home buffers and were not fitted to a screenshot. Diagnostics retain `nativeActiveLightingVerified:false`. Caller overrides must provide a complete finite frame satisfying the immutable factory contract.

The bridge derives object/world/view matrices by removing the room's single Unity-to-Three mounting reflection once, maps camera projection to native D3D clip-Z, and uses the actual WebGL drawing-buffer dimensions captured through a composed/restored render callback. Time is the parent's physical room clock. Textures retain original raw Gamma/NoColorSpace pixels and original wrap/filter semantics, with one image flip. Declared original white builtin defaults are explicit constants. Borrowed original textures are never disposed by the bridge. Only newly allocated defaults/images are owned.

All original shader equations/render states stay in the immutable factory. No additional sRGB encoding, tone map, fog, exposure or bloom is added. Active Home SH/light selection and final native HDR/RTV/output parity remain unproved. Original equations/assets and this declared review-input render are distinct claims.

## Validation

```powershell
node --test tests/cantina-modern-matcap.test.js tests/cantina-modern-matcap-tint.test.js tests/modern-cantina-matcap.test.js
node tools/cantina_modern_matcap_browser.mjs
node --test tests/modern-cantina-matcap.browser.test.js
node --test tests/modern-cantina-asset-cache.test.js
```

Imported tests/browser tooling now read the local pinned original assets instead of requiring a second checkout. Original asset bytes and factory manifest are unchanged. Source/texture/mesh substitution, actual weights/index/bone/bind corruption, duplicate ownership, pause by frozen clock, abort/late decode, repeated attachment, callback/pose-lease restoration and zero shared disposal are covered.

Independent local native f32 replay versus actual GPU output: maximum fragment error `4.76837158203125e-7`, transformed vertex and weighted-skin error `5.960464477539063e-8`, presented native blend difference at most one byte. These repeat the bounded native-source proof, not whole-frame native parity.

`work/modern-cantina-matcap/` contains a current cached-room fixture with existing lighting effects, Holo and Minimap, source-hash manifest and before/after captures. At one frozen source camera/time, fourteen bindings changed17,836 pixels. An explicitly isolated **review** camera borrowing existing NPC geometry/skeletons shows native Gonk movement (21,574 changed pixels and a changed native vertex), not a new model or animation. Protocol/other source profiles are numerically checked; this specific focus capture is not proof every NPC is visible. Non-target materials/callbacks, all geometry/skeleton identities and authored visibility are unchanged. Reentry restores owners; final GPU geometry/textures and original room resource counts are zero. Only local static GETs occur; no API/external/account requests.

For the next parent release, emit **both entire NEW asset namespaces**, `assets/cantina-modern-matcap/**` and `assets/cantina-modern-matcap-tint/**`, plus the normal compiled source bridge. Preserve old source assets. This change itself performs no deployment or game mutation.
