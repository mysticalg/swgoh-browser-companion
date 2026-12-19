# White arena hologram: actual framebuffer cause

The white patch is caused by **renderer3915 / node1360 `arena_hologram_mesh` / material `sharedassets2.assets:29` `home_holotable_map_mat` / shader `resources.assets:809` `Custom/Holotable Minimap`** in the measured current-source frame. It is not established by the earlier transparent ray hits.

`tools/trace_modern_white_artifact.mjs` builds a diagnostic fixture from the **current** cached-room wrapper, native source cold-entry Home camera/engine inputs, Holo69, Gamma output policy, existing lightingFX and native NPC update at fixed time0. It uses one renderer at1280×720, no account actors or game requests. The tool warms the scene once to compile programs and identify actual near-white pixels, then wraps every original mesh's `onAfterRender` for **one synchronous measured render**. It calls the existing hook and reads the real framebuffer at three sampled white pixels after every material/group draw. It does not hide geometry, override materials, fit exposure, change source transforms or advance animation.

Observed draw transitions, using sample(232,275) as an example:

| Draw callback | Original renderer/material | Actual pixel afterward |
|---|---|---|
| Clear | source scene background |49,62,85,255|
|20|3482 / material4 / arena environment surface|3,37,83,255|
|333|3519 / material142 / additive atmospheric quad|5,44,95,255|
|334,339|3528,3699 / material139 / alpha-blended atmospheric quads|RGB remains blue; minor alpha changes|
|355|**3915 / material29 / Holotable Minimap fallback**|**255,255,255,255**|

The other samples(310,275) and(148,267) likewise change from dark/blue into full white at the same Minimap draw. All subsequent draws preserve that result. There are363 measured draw callbacks and six pixel-changing callbacks in this frozen scene. All462 original hooks are restored. The measured final sample bytes exactly match the warmup frame (`sampleMaxByteError=0`); there are no browser/API/external request errors, and all owned room GPU/image resource counters return to zero.

## Concrete fallback mismatch

Original material29 has **no `_MainTex`**. Its only native texture slot is `_ScanTex` (`resources.assets:456`, scan_line). It stores `_Tint`, `_HoloColor`, `_EffectBlend`, rim/morph/transparency values and `_RIM_ON`. The original shader properties likewise do not define a main diffuse texture.

The immutable generic fallback in `assets/cantina-modern-runtime/materials.mjs` samples `_MainTex` if present and uses `_TintColor`/`_Color`; it does not execute this shader's `_Tint`/zone-color program. For this material, that fallback therefore becomes an untextured opaque white MeshBasic surface. The native Alpha blend state receives alpha1, so the final white rectangle overwrites the already-blue table pixels. The current Gamma adapter cannot supply the missing Minimap equations or zone inputs.

The original809 serialized shader is already pinned as `assets/cantina-modern/shaders/resources.assets_809.unity-shader.bin`, SHA256 `648217a5820cb950c1fe7ea171df582fcf0fbefe6689b74da29689179bb175db`. An independent installed-object comparison and original D3D disassembly are retained under ignored `work/modern-white-artifact/809-source.json` and `809-4-0-*.asm`. The shader uses original UV0 and vertex RGBA (both present in mesh `sharedassets2.assets:349`), source normal/rim/morph data, scan texture and a **256-vector `_ZoneColors` array**. Its fragment indexes paired zone colors from UV, multiplies vertex color and `_Tint`, then applies original hologram/scan/rim/alpha arithmetic. A native palette/controller audit is still needed; no UV1/default-white vertex input is needed for this shader. Do not invent a zone palette, convert the old white fallback into purported native output, or hide the node and call that native parity.

## Reproduction and evidence

```sh
node tools/trace_modern_white_artifact.mjs
```

The tool writes only ignored `work/modern-white-artifact/**`, records Git/source-byte hashes, verifies those sources did not change during the trace, and serves allowlisted local source assets through an ephemeral loopback preview. `trace.json` contains all draw callbacks, exact uniforms/material/source identities, sample transitions, camera/engine context and cleanup. `framebuffer-traced.png` records the resulting scene. No user accounts, credentials, live backend, deployment or main/runtime source are modified. Active native camera/output parity beyond the explicitly source-selected parent policy remains qualified; the causal white-producing draw is directly measured under that policy.
