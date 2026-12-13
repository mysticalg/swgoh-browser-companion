# Additive original lightsaber families

The new `assets/roster-room-native-weapons-families/` package expands the original four-reference-rig pilot without changing **any bytes** in the deployed `assets/roster-room-native-weapons/` namespace. The parent bridge imports the new modules and fetches the new prefix. Existing compiled clients can continue using the original package and its hash guards. Future updates must preserve both published namespaces or use another versioned namespace.

`source.json` SHA256: `fa605d8a5fe31127f0284fdea89df59ee201f8a107b23c2ae88d616f58e864ff`.
`audit.json` SHA256: `5c889c857054933493cb031a5a0cfab65eadf0b9d46c34972e5481af07feec86`.

All 94 audited model candidates, 148 original effect roots and 27 literal referenced prefab names now have original source records. Each compact runtime model points to its complete `source-records/` receipt by SHA256. The compact projection preserves every retained original value; unused fields remain in the original records. Shader programs, disassemblies and texture pixels retain their hashes. These are read-only installed/cache observations, not new game requests.

## What works

The bounded source-derived constant Local/Shape stretched-particle branch supports at least one active effect on **71 models**; 62 have every audited root supported. There are 93 compatible effect roots. Purple, dual/small, double-ended and ordinary blades use their original material colors, source transforms, texture, gradients, ignition curves, negative stretch, size, speed, lifetime, emission and render state. A source-disabled ancestor, renderer or emission module stays disabled. No blade is assigned from allegiance, no cylinder is substituted, and blade extents never normalize anatomical height.

The original additive shader fragment and blend evidence from the first package remains applicable: source programs are unchanged. Constant particle geometry is a source-derived reconstruction, **not original Unity CPU vertex bit parity**. Variable/random/unsupported modes, transform ignition channels and original TronTrail geometry remain unavailable. Do not advertise complete particle or native Home-controller parity.

Actual browser reference renders used original native GLBs, original weighted skins and idle poses for Mace Windu (purple), Maul (two staff ends), Ahsoka (green plus small yellow), Asajj Ventress (two recovered-skin attachments), and Seventh Sister (recovered-skin double blade). These fixtures prove rendering and attachment on those rigs, not ownership by a live account. The earlier Jedi Knight Luke pilot is also reference art; it does not assert the user owns him.

## Attachment and display contract

`createRosterNativeWeaponsRuntime` retains its existing parent API. The parent supplies `unitsToWorldForLease`, attaches only exact confirmed-owned dynamic leases, updates after the sole native-idle update, and disposes the effect before releasing the model. No renderer, RAF, account selection, native-pose replacement or game request is introduced.

The bridge now additionally accepts a hash-pinned `recoveryCatalogueSha256` in the existing `lease.animation.sourceReceipt`. It loads the original skin-recovery catalogue/cycle/skin receipt, verifies model, bundle, Avatar, controller and basis identities, and checks `recoveredSkinsInstalled` plus `recoveryOverlaySha256`. Recovered extra bones require exact `originalSourceTransformId`, native bone identity and unique dynamic node-index tags. A namesake, static skeleton or forged receipt is rejected. This supports Asajj and Seventh without a four-definition allowlist.

The default `presentation: 'source-on-for-roster'` is an explicit **app-authored lit roster display policy**. It selects only a present original `_saberOnAnimation` clip after normal source admission. It never activates an inactive hierarchy or disabled emitter. `presentation: 'native-autoplay'` instead retains the original Animation default PPtr. Some source scripts request a clip not present in their Animation references; that request returns a typed unavailable result and original autoplay remains. Diagnostics separate `nativeAutoplayClip`, `scriptRequestedOnClip`, `sourceOnSelected`, and `sourceOnReason`.

The original `SaberTrailOn` spans at RVAs `0x1227720`, `0x1227880`, `0x1227a50` are preserved in `lifecycle/saber-trail-on.json`. OnEnable resets the trail/latch. Update calls `Animation.IsPlaying` at `0x44e17f0` and enables the trail once false. It **does not call Animation.Play**. The original actor/Home caller choosing ignition clips remains unproved; the lit roster policy is not mislabeled as that caller.

Maul's third duplicate effect belongs to the original `UnitShadow` layer21 branch. Its shadow transform is absent from the admitted original exported model, while the two real staff transforms are present. The receipt pins native TagManager, ancestor GameObject and idle-metadata hashes. That unadmitted branch is typed unavailable. No existing room/model geometry is hidden as a rendering fix, and original shadow lifecycle is not claimed.

## Held collection coverage and remaining limits

`tools/roster_room_native_weapons_coverage.mjs` consumes the existing confirmed 214-character union report without refreshing it. It reports source capability separately from actual reference rendering. In that held collection: **34 base-idle plus two recovered-idle characters** have supported source and a recorded dynamic attachment contract; 10 have no compatible active constant branch; three retain static poses and have no certified dynamic attachment; 165 have no matching saber effect in this bounded native audit. That last group includes physical weapons already in model GLBs; it is not a claim they all lack weapons. The report contains definition/model identities only, no account payloads.

Remaining root reasons: 33 source-inactive hierarchies, nine unsupported particle modes, four disabled emitters/renderers, two unsupported ignition-channel sets, six unavailable autoplay states, one unadmitted UnitShadow duplicate. Source readiness does not certify every actor's animation, current account selection or complete native effects.

## Reproduction and validation

Run the source recovery/compiler only when the pinned installed cache is available:

```powershell
python -B tools/roster_room_native_weapons_families.py
python -B tools/roster_room_native_weapons_compile.py --publish
python -B tools/roster_room_native_weapons_lifecycle.py
node tools/roster_room_native_weapons_coverage.mjs
node --test tests/roster-room-native-weapons.test.js tests/roster-room-native-weapons-constant.test.js tests/roster-room-native-weapons-families.test.js tests/roster-room-native-weapons-runtime.test.js
node --test tests/roster-room-native-weapons-runtime.browser.test.js
node tools/roster_room_native_weapons_families_pilot.mjs
```

The deterministic tests are portable and use checked-in source receipts. Native browser checks require existing local original character payloads; the four-rig regression skips explicitly if those payloads are absent. The diverse pilot reuses that real-provider harness and fails rather than substituting mannequins if its original assets are unavailable. Outputs are under `work/roster-room-native-weapons/families/`.

The final canonical-package diverse pilot added 12,478 pixels over hilts-only. The two Maul staff ends independently contributed 1,568 and 1,393 pixels. Five actors share one original texture, with 18 glow-layer leases and nine rendered effects. Pause/reduced-motion, camera changes, native-idle movement, per-effect visibility proof and full teardown pass; final GPU geometry and provider-retained bytes are zero, with the fixture's preexisting one texture unchanged. Only local static GETs occur, no game/helper/API requests or external requests. Frame hashes pin the bridge and actual new source/library/player bytes.

Parent integration must emit the **entire new namespace** in the next frontend asset package, retaining v1. Parent owns actual full-collection/browser verification, outer world scale, ownership, lifecycle mounting, account scope and deployment. This milestone itself does not deploy or mutate game state.
