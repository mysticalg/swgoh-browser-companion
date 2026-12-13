# Third-view Ship Hangar mount

The primary scene owner now mounts `createCompanionShipHangar` as the `ship-hangar` selection alongside Cantina and Roster Room. It shares the existing main canvas, renderer and frame loop; Roster Room's existing renderer/retained resources are unchanged. Modern remains the default Cantina variant and an explicit Classic preference stays authoritative. The separate frozen two-view release is not changed by staging these sources.

The selector/controller, preference client and private-store enum all accept `ship-hangar`. No new preference key, account field, polling loop, account request or game operation is introduced. `helper/private_scene_preferences.py` is **source-staged only**: the running helper was not restarted or reloaded. Private server persistence of the new enum needs the primary owner's normal safe-idle helper update. Local browser selection works independently; a failed private save never rolls back the visible scene.

Hangar preparation loads through the existing app-relative asset resolver while the current view remains active. Controls/panel become active only at scene commit. Cancellation/generation checks prevent a late preparation from taking over, and an account/collection change during preparation is rechecked against the latest existing feed. Later single/subset/all selection changes use that same confirmed normalized feed and ownership rules. This does not claim to fetch fresh accounts.

Back to Cantina and active-only Escape call the same controller request path as the selector. `frame`, `getScene`, `getCamera`, reset and overview route to Hangar only while selected. `getAnchor` returns null outside Modern Cantina, and the existing scoped CSS now hides the Cantina menu/character caption layer in both Roster Room and Ship Hangar; overall task status and account/view controls remain usable. Root owns the corresponding main callback `menu.inert = view !== 'cantina'`; no main file was edited by this work.

Ordinary view changes keep the bounded native room/ship cache warm. They do not abort a fully loaded TIE capability's signal, because that would release its retained original hull lease. Pending preparation is aborted, final destruction releases all leases, and warm-reentry tests check the actual 33 model objects in addition to the counters. Inspection work is included in `whenSettled`. Privacy mode hides account details in the existing Roster Room; Hangar never renders usernames/ally codes and does not blank an otherwise shareable fleet just because the global username-hiding option is enabled.

Build/deployment ownership stays with the primary. Exported `SHIP_HANGAR_PRIMARY_PACKAGES` names exactly these required immutable paths:

- `assets/ship-hangar`
- `assets/ship-hangar-hmp-shader`
- `assets/ship-hangar-tie-silencer`
- `assets/ship-hangar-primary-definitions.json`

## Actual scene-owner validation

`node tools/ship_hangar_scene_browser.mjs` mounts the real controller with held cached account data and original Classic, Modern, Roster and Hangar source assets under a loopback-only `/starwars/` prefix. The fixture Classic camera is parent-authored; the other views use their actual factories. This is source-stage integration evidence, **not verification of a private production deployment**. The reduced-motion setting bounds this lifecycle test; native animation correctness/coverage is verified separately by the existing animation work.

Verified sequence: Classic → Hangar → Back → Modern → Roster → Hangar → Classic → Roster → Hangar, followed by single/subset/all fleet changes, more returns, a superseded warm preparation, Escape, mobile and final cleanup. Actual selected collection: **214/214 characters, zero pending**, and **33/33 unique ships representing 87 ownerships**, zero missing. No profile records or credential envelopes are written to the fixture/report. Actual collection screenshots remain ignored local evidence.

On the local D3D11 headless fixture, cold Hangar was **1.95s**, cold Modern **4.83s**, and the first full 214-character Roster load **31.39s**. Repeat transitions were **0.33–0.59s**, all with **zero additional static GETs**. These are local fixture timings, not server/network guarantees. A forced software-renderer exploratory run was considerably slower; it was not reported as production performance. The final four-view run completed with no page errors, failed requests, clipping or game/API traffic. Native source dimensions and models were retained.

Focused validation: **35 Node/browser checks passed** across scene controls, preference transport and fleet projection/capability tests. Private-store tests: **12 passed, one pre-existing POSIX-specific case skipped on Windows**. Standalone Hangar validation additionally proves full GPU geometry/texture cleanup and all 33 real model objects survive warm reentry. The previously documented installed TIE dependency-bundle source-reproduction drift remains an explicit separate limitation; no original runtime asset pins were changed or bypassed.

Local evidence: `work/ship-hangar-scene/browser-report.json`, `classic.png`, `modern.png`, `roster.png`, `hangar.png`, `mobile.png`; standalone fleet proof remains under `work/ship-hangar-primary/`.
