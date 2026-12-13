# Original809 Minimap: white-patch correction with explicit readiness

The actual white-producing draw is renderer3915, node1360 `arena_hologram_mesh`, material`sharedassets2.assets:29` `home_holotable_map_mat`, shader`resources.assets:809` **Custom/Holotable Minimap**. The one-render framebuffer trace in `docs/modern-white-artifact.md` establishes this causally. The generic fallback has no `_MainTex` or `_Color` for this material and renders opaque white. Original809 instead uses `_ScanTex`, `_Tint`, original vertex RGBA/UV0, a 256-vector zone array and native hologram/rim/alpha arithmetic.

This package renders the **original shader in the verified native constructor/not-ready phase**. It does not invent a territory map, active event, account state, texture or palette. The geometry remains visible, source bounds/transforms/depth/blend remain unchanged, and the original blue surface is visible through the native zero alpha. Full confirmed territory-state projection remains unavailable until a real producer supplies it.

## Original source and lifecycle

`source.json` pins original serialized809, four D3D11 programs/disassembly, exact material/scan sampler, position/normal/UV0/color/index/submesh fingerprints and the original `HomeArenaMapComponent`.

- Component5478 is exactly700bytes. Native metadata order decodes its materialize reference5362, twenty original RGBA palette fields starting at byte44, eight home/away zone records starting at byte364 and exact renderer reference3915 at byte688. The complete payload length and source hash must match. The palette colors are retained as source evidence, not applied as guessed current zone colors.
- Original `.ctor` at `0x17d9250` requests array length`0x100` at `0x17d9281` and stores `_zoneVectors` at object offset`0x180` at `0x17d942c`. The managed Vector4 array begins zero-initialized.
- `Apply` at `0x17d81e0` iterates128 paired zone slots, fills actual configured sections, explicitly clears missing pairs, uploads the vectors through the material property block and then activates the GameObject. Both that code and `ApplyZoneColorsToRenderer` are retained. There is no separate absent render-target/MainTex requirement for this shader.
- Original fragment indexing is `int(clamp(uv.x,0,1)*128)*2`, choosing the paired frame/center entry at `uv.y>=0.5`. The exact current mesh's U coordinates are0.0034675–0.05909093, so all accessed indices are in range; no source index threshold is waived. Vertex RGBA and original normal are present and hash-verified.

The constructor palette makes native base alpha zero. The translated original program still executes; native `SrcAlpha, OneMinusSrcAlpha` blending therefore leaves the existing blue table untouched. This is not a node visibility override or a fake opaque blue material. Diagnostics explicitly say `phase: 'native-constructor-not-applied'`, `ready: false`, `reason: 'confirmed-native-territory-zone-vectors-unavailable'`. Native live territory selection/controller parity is not claimed.

## Parent integration

```js
const minimap = await createModernMinimapFactory({
  THREE, sourceBytes, textureProvider, drawContext, signal,
  outputContract: 'source-raw-gamma',
});
const lease = await minimap.attach(room.root);
// In the EXISTING parent update, using its frozen-while-hidden clock:
minimap.update({nativeTime: [t/20,t,2*t,3*t], width, height, projectionSign: 1});
// No account needed for explicit constructor/not-ready presentation.
// On final unmount:
lease.release();
await minimap.dispose();
```

Call `update` before the first draw. `drawContext(object,camera)` is the same original-source matrix contract as the existing Holo adapter: `objectToWorld`, `worldToView`, `nativeProjection`, `rasterProjection`, and original-space `cameraPosition`. Remove only the room's single Unity→Three reflection for native inputs; do not change the room/camera or introduce another scale. `textureProvider(meta,{signal})` returns `{texture,pngSha256,release}` for the exact original raw scan texture with no color conversion/premultiplication, native orientation and nearest/repeat/no-mip sampler. Shared textures/geometry are neither mutated nor disposed by this factory.

The native Float32 constant-buffer array is represented by an owned **256×1 nearest RGBA32F texture** to avoid requiring256 fragment-uniform vectors on limited devices. This is a lossless storage bridge for source vectors, not generated minimap art or a sampled screenshot; there is no palette quantization/color conversion. Original branch/index/float arithmetic is tested against the original D3D instructions. The factory owns one material and that palette texture, plus an injected scan lease. It installs no renderer, loop, poll, API or account mutation. Attach/release is guarded and restores the exact prior material array/order.

### Future confirmed active map input

`setAccount(accountId|null)` clears to constructor phase when account context changes. All-alts without one authoritative native territory state should remain null/not-ready; do not aggregate incompatible territory boards or copy one account to all actors.

`setZoneState(receipt,{expectedAccountId})` accepts only:

```js
{
  schema: 'confirmed-native-zone-vectors/v1',
  source: 'confirmed-native-territory-state', confirmed: true,
  controllerSha256: SOURCE.controller.component.nativeSha256,
  accountId, revision, sequence, observedAt,
  values: [/* exactly1024 finite Float32-compatible components */],
}
```

The account must match both the active context and expected account. Sequences must increase; replay/stale account data cannot overwrite the current array. `setZoneState(null)` returns to the original constructor phase without allowing an old same-context sequence to replay. Changing account resets readiness before any later state. The parent must derive those vectors from authoritative native territory data/original controller logic. No such live producer is supplied here, and synthetic nonzero GPU test inputs are not a real active map.

## Verification

```sh
python -B tools/cantina_modern_minimap_source.py
node --test tests/cantina-modern-minimap.test.js
node tools/cantina_modern_minimap_browser.mjs
```

The source extractor is read-only against the exact installed revision; it writes only the new Minimap namespace/work. Four portable tests cover exact source/controller/program hashes, real visible geometry with constructor vectors, authoritative ready shape, account switching/replay, material/scan ownership, source-substitution rejection and late asynchronous abort.

The browser tool uses the current cached room, original source cold-Home camera, existing Holo69/Gamma/lightingFX/NPC paths and fixed time0. At the three causally traced white pixels, `[255,255,255,255]` becomes **exactly** the previously recorded blue/dark underlay `[5,44,95,252]`, `[6,17,31,239]`, `[9,16,18,252]` (`maxByteError=0`). Geometry remains visible/identical, camera/world matrices and hooks are unchanged. Release restores white exactly; reentry restores blue exactly. The scan lease releases once, all462 original hooks restore, no room GPU/image resources remain, and there are no browser/API/external request failures.

An independent typed-register D3D interpreter retains integer indexing/bit masks and f32 instruction rounding. Two GPU cases—constructor-zero and explicitly synthetic nonzero256-vector data—exercise twelve pixels including low/high indices and both frame/center branches. Fragment outputs match exactly in the measured cases; source blend proof is within Float32 tolerance. This does not certify every driver/FMA/input or live territory state. Source output has no added encoding, tone map, fog or bloom; parent final output policy remains separately owned.

Ignored evidence is under `work/cantina-modern-minimap/browser/`: `proof.json`, `00-before-white.png`, `01-native-constructor-blue.png`. No user accounts/sessions/private-host URL or game requests appear in the fixture. This change does not integrate into main or deploy the app; the parent owns that final bridge.
