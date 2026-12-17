# Cantina native scale and pose runtime checkpoint

The primary runtime now restores reviewed character source units at a positive outer placement wrapper. The room remains at 0.72 and the twelve original NPCs retain their authored matrices. Inner rig reflection, transforms, props and fingerprints are preserved. Native profile/portrait identity and confirmed roster ownership are separate checks; unavailable model/basis data becomes an explicit portrait fallback.

The first scale checkpoint below is retained for provenance. The **full-crowd movement correction** section records the subsequent completed eight-account runtime validation; its staged build and source hashes supersede the first checkpoint for movement testing.

## Runtime changes

`main.js` binds each reviewed definition/model SHA to its actual original normalization root and the unchanged native room reference. The conversion is `K = (2.752976417541504 × 0.72) / abs(originalExportRootScaleY)`. No posed height, weapon bounds, all-species height or model-name substring establishes the reference. Dynamic model bytes are hashed before use. Unknown models, changed normalization and unreviewed species fail closed.

Examples are Vader K=2.202214110, restored-skin Mandalorian K=2.068381433, Consular K=2.090266749 and Visas K=1.931364797. The exact loaded source root is asserted again, and its reflection remains inside the positively scaled stand. The redundant 1.75 renderer normalization is removed; the separate roster preview still fits its camera to the actual bounds.

Source envelopes, actor radii, reservations, navigation speed, physical padding and head-anchor offsets use the same conversion. Shared world floor Y remains world-space, with the old avatar-root 0.04 bias removed rather than baked into a native pose. The existing contact guard now accepts only a verified executable scale contract matching its exact motion definition/model/loaded SHA; without that contract it still requires unit scale. Its existing 0.15 local correction limit becomes `0.15 × K` only for a matching contract; inverse-parent conversion preserves local correction equivalence. New exact-axis and Mandalorian native playback do not use that legacy floor-correction path.

The original small-model navigation rectangle had also been used as a physical floor edge, shrinking usable actor centers by the newly restored radius. The same authored center zone remains `[-19,12] × [-14,6.5]`. Floor coverage now includes its radius halo, while **every center still stays in that zone** and full-radius checks still use native floor triangles, props, original NPCs and other actors. The actual floor mesh is much larger; its size alone does not authorize roaming outside the authored zone. This remains local authored navigation, not a recovered native NavMesh.

Destinations use deterministic floor samples, with bounded path searches and at most two concurrent movers. A safe fixed-yaw standing envelope can fit where a full rotation/travel circle cannot: such placements are explicitly yaw-locked, cannot accept a route, and cannot rotate into an unreserved volume. Compatible fixed-yaw native fidgets can still play within their full reserved envelope. No actor, weapon or NPC is shrunk to make a route fit.

Idle fallback bounds are cached per actual clip set, fixing the previous reuse of a full walking/fidget envelope for an idle-only fallback. Reference templates are no longer animated to measure their bounds; measurements use temporary clones, preserving the original reference state required by exact loaders.

## Native animation admission

- Vader uses the exact target-axis/body/twist home idle, look-left and shoulder fidgets from `rig-native-axes`. The malformed borrowed walk is never used as a fallback; its contact gate remains disabled.
- Han's actual direct-bone native home idle is wired when confirmed ownership permits it. Generic Han/Consular Avatars have no valid target Human muscle axes; their borrowed common walks/fidgets are withheld.
- Luke keeps its existing original native idle. New corrected diagnostic paths remain disabled where target contact or direct-path binding proof is incomplete.
- Confirmed-owned `THEMANDALORIAN` uses **only** the new original-skin model SHA `9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20`, original home idle/run and five explicitly local pre-IK entry/exit bridges. The old rebaked `53912c…` model is not used for that player. Actual loaded mesh/skin arrays are verified by its adapter.
- The native run remains labelled **run**; donor slow walk is disabled. Navigation waits until the player is actually in the full native run phase, with no pending bridge, before translating the stand. Idle phases are staggered by advancing the original bounded player clock, not altering curves.
- Original native toe overlap is retained, not hidden with a floor shift. Entry/exit timing belongs to the supplied phase-gated local bridge adapter; full native Animator or social scheduling parity is not claimed.
- Old grounded-package fidgets are not applied to the corrected Mandalorian skin without compatible proof. Its unverified generic look-down overlay is disabled. Other established motion providers and native NPC cup/seated actions remain intact.

Each actor owns one mixer. View/modal hiding stops scene-driven updates; account/model generation changes dispose the old motion. Existing account status, gain anchors, selection, holoboard and paused manual-battle source are preserved. Caption gaps follow the scaled head bone, and motion notes sit inside the existing caption identity column instead of creating a thin extra flex column.

`window.__game.cantinaModelDiagnostics` exposes exact definition/model SHA, native scale receipt, active native motion, player phase, missing-model/basis and fixed-placement reasons for read-only diagnosis. Compact captions identify native idle/run/fidget and unavailable slow walk; tooltips preserve the detailed blocker.

## Verification and source boundary

`tests/cantina-native-scale-runtime.test.js` covers unchanged legacy unit behavior, matching/mismatched contract identity, original reflected normalization, nonuniform/tilted rejection, correctly scaled floor contacts, real model fingerprints, native run-entry navigation gating, fixed-yaw route rejection and scaled actor sweep padding. The focused scale/navigation/owned/representative/exact-axes group passes **56 tests**.

The full app is built only under `work/cantina-native-scale-runtime/build/`. The live/frozen `dist/`, helper, jobs and private server are untouched. The staged index SHA-256 is `fed40d358aaa3b6bc160178d4ef6151f2d2e97094efb25a05b2647353fef7f00`. Source checkpoint hashes are in `work/cantina-native-scale-runtime/source-checkpoint.json`:

```text
main.js                              940818f76ba8c5419d5ddf0c4c7aab1536c231efbffde9d1fd2b46f62e439621
cantina-wander.js                     89f6f2b88a86f0c81c4d1bb566578b924342e803d407f031ea909a9263c2e0bd
cantina-owned-motion-catalogue.js     3846a8dba6d4a6f040a5eeec7e73f3b1f8a5ae3253e869bba20c32025947dfea
```

`tools/check_cantina_native_scale.mjs` serves the staged bytes through Playwright interception at the application's required localhost origin. It reads only the named final idle status cache (`%LOCALAPPDATA%/SWGoHBrowserCompanion/private-hosting/handoff-final-idle-status.json`), never credentials or the private service. Every API GET is mocked; mutations/external requests are rejected. Audio output is disabled. The original eight-account view is captured before explicitly labelled local subset/owned-selection fixtures. Object UUIDs distinguish genuine actor displacement from destruction/re-layout; account IDs alone are insufficient evidence of walking.

The final cache has eight accounts. Six account models resolve at reviewed native scale; Sebulbah's exact Kel Dor model is unknown, and Doughpot's Savage Opress has no reviewed room-scale reference. Both are explicitly portrait-only. Three extras give nine added bodies alongside twelve unchanged original NPCs. No missing unit or unlock is invented. The native Vader fixture uses an actually confirmed owned definition and measures approximately **4.030** sole-to-helmet versus the native bartender's **3.635**; corrected look-left is observed in the real app renderer.

Evidence is ignored under `work/cantina-native-scale-runtime/`: `app-report.json`, `app-crowd-report.json`, full-app before/later/wide captures, two confirmed Mandalorian subset captures, owned-Vader pose captures, build/test logs and exact source checkpoint. Earlier equal-depth before/after scale/arm comparisons are in `work/cantina-world-scale/` and `work/cantina-rig-native-axes/`.

In that first checkpoint, full-crowd movement was still blocked. A native run asset being available did not prove a route existed. No sitting/drinking, slow-walk, additional species basis or unsupported interaction was claimed.

The first eight-account capture held the same actor UUIDs across five samples and showed no outer translation during its 20-second observation window. That result did not establish general wandering behavior. Its separately labelled reduced-crowd movement proof was also insufficient. The next section documents the actual full-crowd fix and longer verification.

## Full-crowd movement correction

The stopped crowd was **not** merely waiting through an initial dwell. Repeated diagnostic attempts showed C3pee0 rejecting 229 of 265 sampled targets against static square reservations and another 23 against added-actor squares, without beginning a path search. Hando's otherwise clear circular placement was inside a neighbouring stationary actor's inflated AABB corner. Reduced motion and the account modal were both false; there were no external reservations. Source K/radii had been applied once, not twice.

`cantina-wander.js` now uses the same full-source circle sweep for candidate occupancy, direct route checks and movement. Fixed-yaw actors reserve their complete measured native idle/fidget envelope as an oriented rectangle, including weapon/prop extents and source-scaled padding. Exact segment-to-rectangle distance retains those extents while admitting empty circumcircle/AABB corner space. Fixed-to-fixed placement uses the separating-axis test. Native furniture and all twelve original NPC AABBs remain unchanged navigation obstacles. A conservative A* path fallback is still available, and every returned segment is checked against the actual actor sweeps before acceptance.

`main.js` places actors without travel, and owned extras, at safe fixed-pose locations before they consume scarce free-yaw floor. An extra that cannot travel omits its unused walk from the standing envelope; its original idle and **all admitted fidgets and props** remain included. Free-yaw account representatives retain their full run/turn circles. This preserves all three selected extras in the tested crowd. Placement, planning and movement consistently use those source-correct shapes; native actors/models/weapons are never reduced to make a route pass. The new passive-actor list is also supplied to holoboard gathering, and externally commanded routes are checked against it.

A 75-second intermediate capture exposed a second failure: the finite destination sample could strand an actor away from its exact initial placement. Each admitted actor now retains that original position as a last-choice return destination. It receives the same current floor, native obstacle, actor and reservation checks every time; an occupied original position is rejected. Candidate occupancy no longer adds a second, unrelated margin beyond the exact full-source sweep already used for travel. Radii, fixed-pose source padding and movement clearance remain intact.

Route auditing exposes bounded attempts, rejection counts, chosen destination/source, current phase/wait, native phase wait and a bounded transition history through `__game.cantinaCrowdDiagnostics`. It owns no timer, polling or requests.

The final **75.0735-second** full-app test collected 258 samples from the unchanged final eight-account cache. It kept six modelled account representatives, two explicit portrait fallbacks, all three selected owned extras, and the same twelve original NPC instances. Every actor UUID remained stable; no re-layout/teleport is counted as movement.

| Account / exact actor | Furthest displacement | Travelled distance | Observed behavior |
| --- | ---: | ---: | --- |
| C3pee0 / THEMANDALORIAN | 2.9573 | 17.2563 | repeated idle → turn → original native run → idle |
| HandoCumriesian / THEMANDALORIAN | 2.3394 | 18.9024 | repeated idle → turn → original native run → idle |
| Shahnit Sleemo / VISASMARR | 4.4765 | 12.9883 | walk, pause and supported standing fidget |

Both travelling Mandalorians retain original-skin SHA `9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20`, K=2.068381432773346 and full radius=2.977157100350412. Captures explicitly record `active=native_run`, no pending transition, for each account. Translation still waits for that phase. HandSolo's separate Mandalorian remains honestly fixed-yaw where a full turn/run envelope cannot fit. Other unverified walks remain disabled; the original native toe extent and local transition-bridge limitation are unchanged.

Maximum simultaneous movers was **two**. The sampled full-radius relative sweeps against added actors, exact fixed source rectangles, and unchanged native prop/NPC obstacles reported **zero collisions**. Account/character label associations remained correct. There were zero page errors, warnings, missing requests, external requests or attempted mutations. The original NPCs were neither removed nor moved to clear a route. This is authored local navigation and verified native clip playback, not recovered native social/Animator parity.

The focused group now passes **63 tests**, including false square-corner blocking, oriented complete prop rectangles, destination/travel margin agreement, safe return destinations, rejection when the original destination becomes occupied, native phase gating, legacy scale guards and account switching. The source-only full build passed under `work/cantina-native-scale-runtime/build-crowd/`; its index SHA-256 is `72844604afed951a09281d12f265bbf38f5b7e13068273089aa178ccfbf5200a`.

Current source checkpoint: `work/cantina-native-scale-runtime/crowd-source-checkpoint.json`. Main SHA is `dbf268b2fb74e47c5b6b187c17789e5b472ea41670327942933237d12ff5c21b`; wander SHA is `bf779af7a809d961281158e99551f3043bedbf639b8058afe4165e8b036f2eb2`. The approved shared motion guard remains unchanged from the first scale checkpoint.

Ignored evidence includes `full-crowd-movement-summary.json`, detailed `full-crowd-movement-report.json`, the retained failed intermediate `full-crowd-before-home-return.json`, `full-crowd-start.png`, `full-crowd-later.png`, and `full-crowd-native-run-412432289.png` / `full-crowd-native-run-214545447.png`. The browser tool defaults to the new staged build and never switches to a reduced account subset. Every GET is intercepted with local fixture bytes; non-GET/external traffic is blocked and audio is silent.

## Ownership and reproduction

Modified runtime paths are `main.js`, `cantina-wander.js` and the narrowly approved `cantina-owned-motion-catalogue.js`. New paths are the focused test, QA tool, this document, and the granted immutable Mandalorian asset handoffs. Only new `assets/cantina/mandalorian-locomotion/**` runtime files and its supplied handoff document were extracted from the verified run archive; no archive version of main/shared source was copied. The earlier granted grounded asset directory is retained but not imported by this runtime.

The supplied archives were checked against hashes `fde2c1d7b8157c82812a85bb047e774c8ccabaf32cc628846c3a1331c3e395a8` (grounded) and `1c05c6faf5fa8c33466187894a234badbde1455b40e9111f6016b6b3211f9cdd` (restored-skin locomotion). Installation and cache files remain read-only.

```powershell
node --test tests/cantina-native-scale-runtime.test.js tests/cantina-native-scale.test.js tests/cantina-navigation.test.js tests/cantina-owned-motion-runtime.test.js tests/cantina-representative-motion-runtime.test.js tests/cantina-rig-native-axes.test.js
$env:CANTINA_NATIVE_STAGE='build-crowd'
node work/cantina-native-scale-runtime/build.mjs
node tools/check_cantina_native_scale.mjs
```

Main/wander already contained unrelated owned changes. Their original working copies are preserved as `main.before.js` / `wander.before.js` in the ignored evidence directory; combined task-only comparisons are recorded there without staging/resetting/committing either mixed file. This checkpoint is source-only for the primary owner's complete private build/review; frozen artifacts and `dist/` are unchanged. No publication, deployment, service restart, spending or game request was performed.
