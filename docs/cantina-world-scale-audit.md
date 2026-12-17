# Cantina world scale and pose audit

Audit date: 2026-12-13. This is a read-only diagnosis, not a production scene fix. The only authored source is `tools/audit_cantina_world_scale.mjs`; its generated evidence is private, ignored `work/cantina-world-scale/`. No scene, navigation, animation asset, helper, account job or installed game file was changed. No game request was sent.

## Confirmed scale cause

The added actors and original room NPCs use different unit conversions. The original room NPC exporter deliberately calls `write_character_rig(..., normalize=False)` (`tools/export_cantina_patrons.py:36`) and preserves the native actor world matrix. The native humanoid actor matrix has Y scale **2.752976417541504**. The scene then applies the room scale **0.72** (`main.js:389`), giving **1.9821430206298827** source units per rendered world unit.

In contrast, `write_character_rig()` normalizes added models to a renderer height of 1.75 (`tools/extract_cantina_assets.py:606–615`). `loadAvatarTemplate()` normalizes them to 1.75 again (`main.js:143–149`), then the added actors live below the separate unit-scale avatar root. The second normalization is almost an identity operation; the important loss is the original character size and the native NPC/room conversion. The room or native NPC sizes should not be changed to compensate.

Each exported rig retains its original normalization factor `S` in the native actor root's reflected scale `[-S, S, S]`. The targeted source-unit restoration is therefore:

```js
const nativeRoomHumanScale = 2.752976417541504 * 0.72;
const presentationScale = nativeRoomHumanScale / exportedNativeRootScaleY;
```

This is a per-model conversion, not a universal target height. It preserves the original proportional differences between Vader, Han, Consular and Visas. Current and diagnostic-restored values below are animated anatomical sole-to-head/helmet measurements, in scene units, at the sampled idle frame:

| Exact model | Export normalization S | Additional presentation scale | Current height | Restored source height |
| --- | ---: | ---: | ---: | ---: |
| Vader | 0.900068259 | 2.202214110 | 1.835988 | 4.043238 |
| Jedi Consular | 0.948272761 | 2.090266749 | 1.722083 | 3.599613 |
| Han | 0.935426540 | 2.118972401 | 1.734617 | 3.675605 |
| Visas Marr | 1.026291368 | 1.931364797 | 1.612878 | 3.115055 |
| Original bartender | unnormalized | existing 1.982143021 | 3.634730 | unchanged |
| Original Gran | unnormalized | existing 1.982143021 | 3.726300 | unchanged |

These numbers are not human metres or a claim that a posed character has a fixed height throughout an animation. For example, the visibly incorrect current Vader walk measures 1.612400 at the sampled frame; restoring units gives 3.550851 but does not repair that pose.

## Actual served scene and furniture comparison

The audit loaded current served bundle `./assets/index-BL7ip_x-.js` from `http://127.0.0.1:5185/` with cached seven-account status. The cached input was `work/post-load-cached-status.json`, SHA-256 `40f6df939c1903da6474cc0b2c12525beb05d24147d3f62663db861d53d2a1b6`. Every status request was fulfilled from that file. All non-GET and external requests were blocked; other helper GETs were mocked. Audio output was disabled. No live account or game endpoint was queried.

The served scene contained 22 measured roots: 12 original room actors and 10 added actor bodies. One account with no available exact model retained its explicit portrait-only fallback. The final browser report has zero page errors, warnings, failed asset requests, external requests or mutation attempts. To avoid loopback transport pressure in the browser harness, requests for `dist/assets` were fulfilled locally with the identical current built bytes; this is recorded in `served-browser.json`. Earlier transport-only failed fixture loads were discarded rather than treated as a production model defect.

The discrepancy remains at comparable camera depths, so perspective is not the cause:

| Served actor | Anatomical height | Camera-space depth |
| --- | ---: | ---: |
| Original Gran | 3.726449 | -20.1810 |
| Added Mandalorian | 1.778017 | -19.5130 |
| Original bartender | 3.635416 | -31.5459 |
| Added Mandalorian | 1.776224 | -27.3740 |

Room measurements use the actual `cantina.glb` vertices, room scale and centering. The floor top is Y=1.061652. Original barstools reach approximately 1.245875 above that floor, holotable bases 1.979449–2.078412, and the Territory Tournament table 2.288496. An added idle body around 1.7–1.8 scene units is consequently about the height of table hardware, while original standing humanoids are around 3.6. Furniture measurements are aggregate renderer bounds, not collision-certified table surfaces.

Evidence:

- `work/cantina-world-scale/served-before.png` and `served-later.png`: unmodified served scene.
- `work/cantina-world-scale/served-browser.json`: skinned anatomical vertices, world-matrix ancestry, camera depths, request/error ledger.
- `work/cantina-world-scale/pose-scale-equal-depth-before.png`: original bartender and added models at identical depth.
- `work/cantina-world-scale/diagnostic-source-unit-restoration.png`: diagnostic added-model scale conversion only; native bartender remains unchanged. This is not a shipped fix.
- `work/cantina-world-scale/scale-and-pose.json`: all sampled source bounds, bone points, exact asset hashes, normalization factors, furniture and byte matches against dist.

## Crossed arms are a separate conversion defect

The equal-depth render `work/cantina-world-scale/native-source-vs-retarget-restored.png` compares the original `hmn_barpatron_walk` on its own exact `barpatron_05` rig/Avatar, Vader idle, the served Vader retargeted walk, and the served Han retargeted walk. All use original model/clip bytes except the explicitly generated diagnostic source walk. The original source walk has relaxed arms; Vader's retargeted walk folds/twists the arms and Han's retargeted walk drives the upper arms through the chest. Restoring scale makes the defect more apparent, not less. Vader's sampled native home idle does not have that folded walk pose.

The relevant reconstruction branch is `tools/convert_native_animation.mjs:37–53`, also copied in `tools/representative-convert.mjs`. It selects `sampleAvatar = input.sourceAvatar || input.avatar`, decodes muscles using that source Avatar, then transfers each source rotation using only inverse source-rest and target local-rest rotations. The target Avatar's native `m_PreQ`/`m_PostQ` axes are not supplied to that muscle sampler. Finite, normalized quaternion checks and matching bone names do not establish native pose fidelity.

The held source is not an empty generic Avatar: both source and target metadata contain 22 human skeleton entries and their actual native axes. The source is `barpatron_05_meshAvatar`, target `ahsoka_meshAvatar`. The left-shoulder pre-rotation differs materially: source approximately `[0.2909904, -0.0276595, 0.8957340, -0.3349927]`, target `[0.3268141, -0.0814449, 0.9116253, -0.2355813]`. Full rest, pre/post and limit evidence is retained in `avatar-basis.json`. This establishes the current converter's incomplete basis handling and visible bad outputs; it does not establish that a single quaternion multiplication is a complete repair. Root/body translation, reference basis, native IK/twist and contact-state preparation must also remain correct.

Exact evidence fingerprints (SHA-256):

| Evidence | Hash |
| --- | --- |
| Vader model `assets/cantina/avatars/vader.glb` | `8a75cc76d67cd88d39c41977eb62ca976f58c4542740493e6acb643117f8ae8b` |
| Vader home idle `hmn_homescrn_any01` | `97efc37a69108126dcdd99e72a66306e648f7367ad0959902c343bf82b0043ae` |
| Vader `hmn_barpatron_walk` | `42edc6e4a3dd3996db51853f263ac57e6cbb1f15f3108a0c91c84e04f990c207` |
| Han model `assets/cantina/owned-poses-v2/han.glb` | `85015e46c94054ff689a1e8a1853c08a5a6ace0af3ad2d00dc7cdbfab259345e` |
| Han `hmn_barpatron_walk` | `af4255d6bfc3eb43337355d10010e7402d4edd079e9fcfa6e3c5247c01087d58` |
| Source Avatar metadata | `bc7f26856dd86dd0dd65bbc09c244c010673f7c24f1aa9f88de12bebe638166f` |
| Target Avatar metadata | `05b2e31572ce2ce0619e33d4d881a9f945e1c04a521d4deac661f05100afecac` |
| Existing converter | `618c324557ec28ecdab7a441488fca642244b0a9f8b31602126a6fabfafa95ec` |

The audited Vader, Consular, Han and Visas model bytes all match their current hashed dist counterparts. Full fingerprints for the other sampled models and clips are in the JSON report. The visual conclusion is specifically demonstrated for Vader and Han walks. Other retargeted bindings require the same audit; this report does not certify or condemn every character/fidget. Visas' weapon-bearing idle needs its own exact native comparison.

## Targeted integration recommendation and blockers

1. Apply the recovered per-model presentation conversion at a declared placement wrapper, while preserving the exact source rig and clip identity. Do not normalize original NPCs or choose a universal 1.75/1.8-height target. Preserve the exporter factor as explicit metadata instead of relying permanently on finding a particular bone by name.
2. Update motion admission and contact contracts in the same integration. `cantina-owned-motion-catalogue.js:57–62` currently rejects any world scale other than one; a bare `scale.setScalar(K)` disables that path. Exact-rig/contact validation must admit the declared positive uniform conversion, with contact tolerances, swept envelopes, actor radius/reservations and locomotion world distances converted coherently. Retain level-yaw requirements and reject arbitrary/nonuniform scales. The Han gesture adapter also retains the old nominal placement contract.
3. Ground from animated anatomical soles/contact evidence, not weapons or effect bounds. Revalidate enlarged idle and full animated swept footprints against furniture and other actors; the existing miniature actor footprints are not sufficient. Recheck head anchors and camera visibility after the scale conversion.
4. Keep visually bad retargeted walk bindings unavailable until target-basis/native-body/IK processing is validated on their exact rigs. Use the independently verified standing pose as an honest temporary fallback. Do not hand-edit arm joints to make a bad conversion look plausible.
5. The separate `mandalorian-grounded` package is reserved for the primary owner. Only its documentation/manifest/loader were staged under this audit's ignored `auditread/` folder, never into active assets. Its exact model hash is `53912c2f726ba6dcdd24440e9b291c73a99329e3b11378402864b23192e0886f` with 32 bones. Its source/body/reference/foot-goal correction is not duplicated here. It admits three relaxed poses at the old nominal scale (sole band +1.56–4.11 mm); walk/run remain disabled because native Animator/state feet-IK/contact binding is incomplete. Its scale-dependent measurements must be converted/rechecked before integration. It is not proof that all other rigs or locomotion are fixed.

## Reproduction and scope

```powershell
node --check tools/audit_cantina_world_scale.mjs
node tools/audit_cantina_world_scale.mjs --source-pose
node tools/audit_cantina_world_scale.mjs --source-pose --browser
```

The last command requires the existing local frontend at port 5185, existing Playwright/Edge, held `work/cantina-walk-input.json` and existing offline decoder tooling. It never starts/stops the helper or jobs. The source-pose diagnostic copies the existing converter wrapper into the allowed evidence directory and writes its temporary decoder there; it does not import the side-effectful converter entrypoint into the audit process or overwrite its original working outputs.

An existing game-dev adapter was not present, and none was installed because runtime/config writes were outside this task's ownership. These are reproducible local offscreen/browser captures and source measurements, not sealed game-dev parity certification. No production patch, build, commit, deployment or live spending validation was performed by this audit.
