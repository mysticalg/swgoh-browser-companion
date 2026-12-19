# Modern native color presentation

The Modern room samples its original textures as raw bytes (`NoColorSpace`). Its translated 796/808 shaders already compute the original Gamma-project RGB. The former final Three `colorspace_fragment` encoded that result again. `modern-native-color-pipeline.js` removes only this final encoding for the exact Modern room and its raw-input native/fallback materials. The global renderer, standard character materials, geometry, camera, source shader equations, lightmap multiplier, fog and exposure are unchanged.

The adapter is reversible, idempotent, requires the original `env_home_pre` room identity, and rejects unrelated texture color domains. The cached-room wrapper applies it by default and restores its owned changes before room disposal. `colorPolicy: 'legacy-three-srgb'` remains an explicit diagnostic/transport comparison option.

## Evidence and limits

Original PlayerSettings selects Gamma. Original material programs and raw texture flags support this authored source branch. The active original Home render-target view, runtime-added blits and final compositor remain unobserved; diagnostics therefore retain `nativeFinalTargetVerified: false`. This correction is not a claim of complete native lighting or final-output parity. Missing hologram programs, additive passes and other effect inputs are tracked separately; no fitted exposure or synthetic bloom is introduced.

Actual Edge/D3D presented-pixel test: a raw native texel `[51,127,229]` previously appeared `[124,187,243]`; both the translated-program and raw-texture fallback paths now present `[51,127,229]`. A standard character material retains its original output. Restore returns the old pixels exactly. No new renderer, geometry or texture is created by the adapter.

The full original room fixture renders original, cached legacy, and corrected modes at exactly the same camera and times 0/1.5. Cached legacy remains pixel-exact with original; corrected mode changes more than 100,000 pixels while retaining identical source world/skin poses, triangles and draw calls. All three modes release their resources. Before/after screenshots and reports are in ignored `work/modern-static-load/`; actual served fixed-pose diagnostic captures are in `work/modern-gfx-audit/served-run-2/`. These captures establish a visible output-domain difference, not a matched-camera reproduction of the supplied in-game screenshot.

Run: `node --test tests/modern-native-color-pipeline.test.js tests/modern-native-color-browser.test.js tests/modern-cantina-asset-cache.test.js`.

No game RPC, account refresh, session mutation or job restart is required for this frontend correction.

## Campaign object effect integration

The cached-room wrapper also attaches the independently recovered shader824 on its two exact Campaign planet rim/glow renderers. The parent explicitly selects the authored soft-particles-off branch and opaque-white missing-COLOR0 input, matching the old fallback's supplied vertex color. **Native missing-stream filler is still unproved**, so the effect diagnostics retain that qualification; this is not a new native-parity claim. `lightingFx:false` isolates color/transport review. The color adapter applies the same authored Gamma output policy to these two recovered passes. Their geometry, tints, UV transforms, source SrcAlpha/One additive RGB blend and preserved destination alpha remain unchanged. Effect resources are released before the original room; late cancellation rejects through the original load lifecycle.
