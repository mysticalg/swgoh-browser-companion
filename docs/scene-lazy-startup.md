# Load the chosen scene directly

`main.js` no longer loads Classic's room GLB, native patrons, render preparation or floor/navigation before creating the view controller. Those steps are held behind one cached `prepareClassicCantina()` promise, invoked only by an explicit or restored Classic selection. Modern remains the default. After the first Classic visit, room/NPC/navigation resources remain cached for reentry.

`createCompanionSceneViews` accepts the injected `prepareClassic` hook and exposes a `ready` promise plus `getState().ready`. The initial logical controller state is not treated as a rendered Classic scene. The existing loading cover remains until the chosen view is actually prepared; the main RAF starts once, after that acknowledgement. No Classic frame is shown while Modern is being prepared. The saved-Classic case explicitly prepares Classic even though the control's selected enum was already Classic and therefore did not itself request a transition.

Saved Roster Room and Ship Hangar entries prepare their own views directly. If the existing confirmed status feed has not arrived yet, they show an explicit waiting/unavailable account/fleet state and receive the normal feed update. They do not load Classic to wait for accounts or issue another poll/refresh. No account jobs, helper process, spending policy or game request changes.

Modern account captions previously depended on labels created during Classic character construction. Lightweight identity-only label records now use the existing Modern actor/head lookup for every projected position. These records are never added to a 3D scene and do not substitute a fake actor/model. Account task/progress/reward selectors and Inspect actions retain the same DOM/account identities. Classic model/pose work is deferred while another view is active. Label observers are released on replacement; a later Classic visit rebuilds its proper actor-backed label records without duplicating the room or its NPCs.

The existing owner changes `exactBodyPacking:true` and menu inertness outside Cantina are retained. The requested `allowNativeSourceRepeat:true` option is passed to the existing Roster provider: fourteen original source clips can use the documented APP-authored unchanged-source repeat policy, not a claimed native LoopBlend. The existing Hangar static fetch boundary uses `createRevalidatingNativeAssetFetch`; it changes only stale-prone `force-cache` requests to normal response-policy revalidation. It does not create a poll, retry or cache manager.

## Local checks

```powershell
node --test tests/scene-view-controls.test.js tests/scene-view-controls-browser.test.js tests/native-asset-fetch.test.js
node node_modules/vite/bin/vite.js build --base=/starwars/ --outDir work/scene-lazy-startup/build --emptyOutDir
node tools/check_scene_startup.mjs
# Optional automated owner-fixture test (skipped in normal portable/CI runs):
$env:RUN_SCENE_STARTUP_BROWSER='1'
node --test tests/scene-lazy-startup.test.js
Remove-Item Env:RUN_SCENE_STARTUP_BROWSER
```

The full-app checker is an optional owner-only cached-input check. It reads the existing private handoff status file, or `SCENE_STARTUP_FIXTURE`, without copying that payload into source/assets. `SCENE_STARTUP_BUILD` can select another staged build. All asset and API responses are fulfilled from local files/in-memory fixtures. Only simulated browser-preference saves are accepted; no game/helper/service mutation reaches a server. The portable controller/fetch tests do not need that private fixture.

The browser checker verifies default Modern, saved Modern, saved Roster Room, saved Ship Hangar and saved Classic starts. It records first visible WebGL scene metadata and asserts no Classic room/patron payload request for the four non-Classic starts, no visible Classic flash, and the exact selected view. It exercises repeated Classic/Modern/Roster/Hangar transitions and asserts the Classic room GLB is requested once after the first explicit Classic selection. Source/build/fixture hashes and sanitized counters are written to `work/scene-lazy-startup/report.json`; owner-only screenshots stay in that ignored directory and are not committed as account data.

The controller's `variant` enum is a remembered Cantina choice while Roster/Hangar is active; a logical `classic` enum in another view is not evidence that Classic was loaded. Network requests, `cantinaBuildState.ready` (Classic preparation) and the actual visible scene are checked separately. Modern room preparation remains distinct from its progressively loaded account actors.

Validation:19 focused controller/fetch checks pass; the staged build passes; the final five-case full-app browser regression passes (six transitions, zero errors/blocked service requests). The saved Hangar race found during QA is fixed by rechecking a feed that arrives during its initial unavailable-state preparation before committing that view. Its final first visible draw is the populated Ship Hangar.

This change does not deploy or restart anything. Parent owns staged/private release verification and publication.
