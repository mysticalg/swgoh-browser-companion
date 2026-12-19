# Compact collection photo and display lighting

`roster-room/layout.js`, `view.js` and `display-lighting.js` own this app-authored viewing-stage presentation. Native source model/pose/color/scale admission, account projection, helpers and deployment are unchanged.

## Spacing evidence

The present provider supplies verified anatomical sole/head samples and an inclusive posed radius. It does **not** supply a verified shoulder/body-only width. The view therefore measures the actual faced, scaled, frozen model geometry, including every held weapon and prop, and passes those exact posed bounds into layout. An inclusive X/Z envelope safely replaces the wasteful enclosing circle: a long forward rifle no longer manufactures broad shoulders. No body dimension is estimated from character height, no prop is ignored and no character is rescaled.

Within a row, complete posed envelopes have a 0.12 source-stage-unit gap. Between rows, the previous complete rear extent and next complete forward extent retain a 0.22 gap. These are authored presentation clearances, not native shoulder/contact distances. Alternate rows shift by a quarter of their measured average cell width. Anatomical height still determines shortest-front/tallest-back order, deterministic identity ties and unchanged tier rise. Light, Dark and genuine neutral/unknown identities keep their separate groups; no collection member is dropped. Missing posed bounds fall back to the conservative inclusive-radius spacing. Tier surfaces use the same measured depth rather than the original radial footprint.

The dense overview suppresses unselected floating names above 48 actors so faces remain visible. Click/focus still exposes the selected actor's label; the searchable coverage list retains every identity and ownership count.

## Lighting and shadows

The new helper creates an explicitly authored hemisphere/key/fill/rim rig and fits its key shadow camera to the actual stage/actor envelope. It changes no source texture, material color, body pose or source light evidence. One 2048² PCF directional shadow map has `autoUpdate=false`: scene/layout changes dirty it, ordinary camera orbit does not redraw the shadow map. Native model meshes cast and receive actual geometry shadows; tier surfaces/floor receive them. One instanced draw provides up to 1024 soft contact gradients based on each complete measured footprint. These gradients are an authored grounding approximation, distinct from the geometry shadow.

No animation loop or simulated breathing is introduced. Diagnostics still report `animatedActors: 0`: 214 rendered source snapshots are not 214 animated native idles. A future animated provider must supply admitted full-cycle bounds and own its sole pose updater; frozen pose bounds alone cannot certify compact animated spacing. The renderer's current native-color/tone-map policy is unchanged here.

The helper owns only its lights, shadow target, contact geometry/material/texture and instance buffer. Per-mesh shadow flags are restored on detach; provider geometry/materials/textures are never disposed by the lighting helper. Teardown disposes the owned shadow/contact resources idempotently. Visibility/reduced-motion behavior remains the existing render-on-demand view.

## Validation

```sh
node --test tests/roster-room-model.test.js tests/roster-room-responsive-layout.test.js tests/roster-room-display-layout.test.js tests/roster-room-display-lighting.test.js tests/roster-room-feed.test.js
```

The six new tests cover 214 exact placements, all pairwise envelope separations, full-prop retention, deterministic stagger, radius fallback, fitted shadow camera, bounded allocations and shared-resource/mesh-flag restoration. Existing model/feed/layout tests also pass.

Ignored `work/roster-room/display-lighting/` contains before/after builds, the actual-collection Edge checker, screenshots and geometry report. It uses only already-held confirmed roster data, original local model assets and intercepted/allowlisted static GETs; no account refresh/game mutation is performed. Account codes, names and instance IDs are not exported in its report. The actual union stays 214 rendered / zero pending with unchanged source scale/anatomy. At 1686×1080 median projected body height improved from about 34.47 to 58.61 pixels; this is a body-height metric, not a claim about facial pixel resolution. Compact desktop and mobile scopes remain fully framed; selection and disposal are checked separately.

Browser plugin unavailable in this session; validation uses existing Playwright/Edge fixtures. These changes are not a live build/deployment, full Animator parity or a new native room/light reconstruction.

## Owner-controlled exit

`createRosterRoom({..., onExit})` accepts an optional owner transition callback. When provided, its first header action is **Return to Cantina**, with an Escape shortcut active only while this view is shown. Show focuses this button for keyboard entry. Requests are serialized while the callback is pending. `false` or a rejected/thrown result leaves the room visible with a retryable error; the view does not pretend to return by hiding itself or writing a preference. The primary scene controller must switch the actual scene and persisted selection, for example `onExit: () => controls.selectView('cantina')`. Its underlying transition must also work: a button is not a cure for a rejected Modern-room mount.

The keyboard listener is removed on destroy. `requestExit(source)` is also exposed for an owning controller; no callback means no added exit action. `tests/roster-room-exit.browser.test.js` exercises mouse/Escape, pending deduplication, rejected/declined callbacks, desktop/mobile button visibility, hide/reentry and listener cleanup using a clearly synthetic UI-only fixture without model/game requests.
