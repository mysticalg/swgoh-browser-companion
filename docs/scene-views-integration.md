# Actual Cantina and Roster Room views

The main app now mounts the original Modern room, preserves Classic, and mounts the separate source-posed Roster Room through the compact Scene/Room controls. Modern becomes the default only after its actual asynchronous factory succeeds. Failures preserve the previous view. This work adds no account poll, game operation or remote deployment.

## Ownership and mounting

`main.js` creates one `createCompanionSceneViews` owner after the original Classic initialization. It supplies the existing renderer/canvas, left control host, held account/status inputs, and exact native motion loader. The bridge observes the existing status/scope events and does not own backend state. Initial inputs are reconciled again after asynchronous preference restoration so the first existing status event cannot be lost.

`companion-scene-views.js` owns Modern room, native NPC extension, account actor generations, orbit control, native source provider leases and Roster Room lifecycle. Classic stays mounted and paused during other views. Modern uses the existing WebGL renderer; Roster Room owns its existing static-photo renderer. Reentry cancels stale actor loads and releases account leases before disposing the NPC extension and room. The bridge exposes read-only scene, identity, placement, motion and source diagnostics through the existing `__game` debug interface.

`scene-preference-client.js` persists only `swgoh-scene-view-v1` and `swgoh-cantina-variant-v1` via the existing protected browser-settings route in private mode. Its nonce comes from the existing feed and remains in memory. Local mode uses existing browser storage. Generated select IDs are explicitly excluded from generic form persistence.

The parent-owned Vite native scene emitter copies immutable fetch paths byte-for-byte under the build's existing prefix. Resolver URLs use `document.baseURI`; the full app check exercises `/starwars/` rather than only the site root.

## Native world units, actors and motion

Modern keeps its original scale-one mounting root and exactly one source Z reflection. It does not reuse Classic's NPC/room factor. Each exact prefab receipt proves its own normalization and positive outer factor `1 / abs(original normalization scale)`. Inner reflection and rig matrices remain unchanged. Static source poses use their own verified anatomical sole coordinate once when placed on the selected source floor; a signed coordinate is multiplied by the factor, never passed to the nonnegative length API.

The actual eight-account cache produces eight account anchors: seven exact source models and Sebulbah's explicitly unresolved Kel Dor portrait anchor. Four supported owned extras are separately scoped. No portrait species is substituted with a generic character. The three confirmed-owned THEMANDALORIAN account representatives use restored original-skin GLB SHA `9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20`, outer factor `1.0435076637991838`, original run/home cycles and the package's explicitly local phase bridges. Slow walk remains disabled. Other source-posed Modern actors stay static; baked photo meshes are never represented as animated rigs.

`modern-cantina-placement.js` reads original main-floor 912, raised bar floor 757 and lower floor 1688 triangles, plus original physical furniture/native NPC bounds. Static-batch bounds use only referenced draw indices: shared unused attribute vertices are not valid bounds. Source polygon subtraction rejects floor holes even when source triangles overlap. No step/door arrival or native NavMesh is claimed.

The initial authored `z=-6..6` placement zone excluded the source room's usable end areas and admitted no complete-source routes. The corrected authored zone includes verified source floor up to `z=-10.5..12.5`. Eligible movers are placed before static actors. Each receives a source-validated full turn circle and a return corridor reserved against later placements. All original body, cape and weapon bounds remain included. The run controller uses oriented complete-source envelopes and bounded rotational sweeps; it never shrinks characters or ignores props to admit a path. Maximum simultaneous movers is two. Route speed and scheduling are authored, not recovered native AI or no-slip stride claims.

The final 75.0885-second full crowd observation contained 229 samples, three stable exact-model UUIDs and repeated idle/turn/native-run/idle states:

| Account representative | Maximum displacement | Accumulated travel |
| --- | ---: | ---: |
| C3pee0 | 3.0 | 18.0 |
| Hando | 2.0 | 14.0 |
| HandSolo | 3.0 | 18.0 |

There were zero sampled source-floor/prop/actor sweep failures and zero account/label association mismatches. Three actual native-run screenshots were recorded in an explicit whole-room diagnostic overview. Rotation checks subdivide observed turns into at most 0.12 radians, matching the runtime's conservative arc contract; a single coarse quarter-second hull can falsely overinflate a turn.

Actual transformed baked anatomical sole probes met their selected floors within `6.5e-11` source-world units. Mandalorian skin probes retained original run flight and toe-skin overlap: observed residual ranges across the three actors were approximately `[-0.01650, 0.28122]` source-world units, inside the package's scaled source range. There is no per-frame ground projection or extra root/foot offset.

## Camera, environment and normal labels

Normal Modern entry and Reset use `resolveModernHomeState` under its explicit constructor-default assumptions: original Home scene resource, pinned rig only, no solo/Brain/timeline override, scroll 0.5, ArcMain priority 50 versus CloseUp 10, original vertical FOV 40 and source pose. This is a code-backed conditional endpoint, not a measurement of a current native client. Actor loading never expands or reframes the camera. Some source-safe account routes are naturally offscreen from this close native entry view; offscreen labels/gains are hidden. The whole-room content fit remains an explicit debug `sceneViews.showOverview()` action, never the normal default or Reset.

The same source selection supplies original scene-resource purple Linear fog 6–60 and baked lightmap decode multiplier 5. The parent review output pipeline is retained. Active original render-target/HDR/sRGB-write/later-output state and some native shaders/FX remain unproved; no exposure or geometry fitting is used to claim native presented parity.

Normal head labels retain account identity/level/GP, actual task/progress and gains. Technical motion/source strings are data attributes/debug diagnostics. A missing exact model retains a small visible “Portrait only”; exact selected/fallback identity remains in the existing tooltip. Moving account labels/gains use the same stable account actor key and actual projected head.

The original NPC extension is updated after the room and disposed before it. Exact B7N5 humanoid idle and Gonk direct tracks join the room's existing original Feyzara/Jawa/Pyke playback. Gonk's original raw seam is retained; full Animator/social/audio parity is not claimed.

## Roster scope and privacy

The actual eight-account union renders **214/214** source-posed definitions with zero pending, representing **770 confirmed ownerships**. Light/Dark/Neutral totals are 124/89/1. Exact source provider overlays and Captain Rex's static helmet qualification are retained. The source photo is static, not a promise of live native pose/graph parity.

The existing feed supports all/single/subset scopes. Missing or malformed selected scope hides and releases the previous roster instead of displaying another account's collection; a later complete scope reshow is explicit. Wallet-only status ticks do not rebuild ownership. Global `swgoh:privacy-mode` events update the mounted Shadow-DOM room. Its Privacy button requests the owner `setPrivacyMode`; it does not silently create a second privacy mode. The global checkbox and both directions of privacy updates passed the actual mounted browser check.

## Validation and artifacts

The staged full-app browser test is `tools/check_scene_views.mjs`. It reads the held final idle status cache locally, replaces the nonce with a synthetic fixture value, intercepts every request, blocks game/non-fixture mutations and silences audio. Only mock POSTs for the two exact settings enums are accepted. No real helper, private host or account operation is contacted.

The full mounted check passes Modern/default, Classic return with twelve original NPCs, all 214 actual roster scene objects, single account, unavailable-scope hiding, reshow, desktop/narrow overflow, both privacy directions, repeated Modern teardown/reentry and private-prefix settings. Screenshots/reports are ignored under `work/scene-view-integration/`. The 75-second movement report is sealed separately so a later camera/text-only check does not falsely claim a second motion run.

The initial focused integration/regression group passed 118 tests. Additional source camera/output tests are included in the final check. Full source builds are staged only under `work/scene-view-integration/build/`; neither local dist nor the private production artifact is modified by this task.
