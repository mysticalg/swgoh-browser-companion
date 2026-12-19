# Cantina patrons: bounded local milestone

Work is confined to `codex/cantina-patrons-interactions` in this checkout. Starting HEAD was the clean, tested owner commit `323600df09470210aeff43acd40f19dbe18dfddd`. No other checkout was accessed, no companion/game RPC was run, and nothing was pushed, published or deployed. The final commit subject is `Add verified Cantina fidgets, attached cups and unlock tracking`.

## Delivered behavior

Up to four additional **confirmed owned** characters are selected fairly across accounts, filling remaining capacity from each account. Supported exact definitions remain `JEDIKNIGHTCONSULAR`, `VADER`, and `AHSOKATANO`. Their source-Avatar walk retargets are preserved. They now also play the verified native `hmn_cantina_standingfidget_shoulder` and `hmn_cantina_standingfidget_lookleft`, with one mixer per actor and .25-second transitions. These are native animation data adapted to these rigs; target stances retain rig differences.

Movement stays on the extracted lowest floor, outside furniture, native patrons and account representatives. Named standing areas are supplemented with collision-tested floor destinations because four reserved actors can exhaust the original sparse targets. At most two actors turn/walk, one actor plans per update, and a plan attempts at most three bounded path searches. Actors turn before translating around corners. Swept actor collision, blocked-route waits and conservative radii prevent tunnelling and overlaps. No body is repositioned into a chair or across furniture.

Standing fidgets occur during pauses or after arriving at a clear standing destination. The planner accepts only verified contact-free standing contexts. Paired contexts additionally require explicit opposite `role`/`partnerRole`, a matching `pairKey`, and `verifiedRoles:true` on both participants. Windows end together after at most six seconds (and before either clip ends), followed by a 10–15 second cooldown. Removal of either partner ends the survivor's interaction. **No production pair descriptors are supplied:** native speaker/listener role and contact compatibility have not been established. Tests exercise this contract with synthetic descriptors; they do not establish native paired AI.

The twelve authored native patrons remain at their original matrices. Two seated patrons now have their exported visible cup meshes restored under the exact corresponding native wrist/cup transform. Their verified `hmn_barpatron_sitting_takedrink` is decoded onto their own Avatars. The standing bar patron's inherited take-drink alternate is suppressed because its exported model has no cup. It retains its native idle. This avoids an empty-hand drinking gesture or a detached stand-in prop.

The scene caps account representatives at eight, plus four owned visitors and twelve native patrons (24 total). Existing lighting, materials, audio, HUD, camera controls, render cadence and hidden/modal safeguards are preserved. Pose files load only for selected rigs; immutable decoded poses and templates are shared. Switching accounts disposes old mixers/skeleton instances and invalidates pending loads. No poll, timer, refresh or RPC loop was added.

## Native evidence and provenance

`assets/cantina/poses/audit.json` is the reproducible installed-cache audit: actor/controller/Avatar IDs, exact clip references, 48 chair/stool/table/cup candidate transforms, parent chains, matrices, bundle hashes, target model hashes, and output hashes. These candidate transforms are evidence, not newly certified vacant seats.

The room bundle is `env_home_screen_cantina_01_pre`, SHA-256 `6742c75957d633202d054174914d110ba9df789fdc54fe8c1dec8868765e961b`. The audit separately fingerprints its shared animation/resource/shader dependencies and each target character bundle. All sources were read from the installed Unity cache; originals were not changed.

The active `cantina_gran_pre` controller references both standing fidgets. The existing verified humanoid source Avatar is `unit.char_barpatron_05_pre`, ID `967194091658367447`. The unchanged `tools/convert_native_animation.mjs` adapter uses `unity-asset-reader-animation` 2.0.0 to decode source muscles and transfer named-joint rotation deltas relative to source/target rest rotations. Each new owned-rig clip has 21 normalized quaternion tracks and no translated root. Native playback spans are approximately 3.083336 and 4.583336 seconds. The runtime and exporter both explicitly allow only these two standing clip names.

`unit.char_cantina_keldor_pre` has `home_cantina_cup_mesh` under `Right_wpnJNT` / `Right_wpn_offsetJNT` / `Right_wrstJNT`. `char_barpatron_07_pre` has `home_cantina_cup_mesh (1)` under `Right_wpn_offsetJNT` / `Right_wrstJNT`. The GLBs retain these original transforms but exported their visible cup meshes separately at the actor root. `cantina-native-props.js` restores the binding while preserving the rest world matrix. GLTFLoader makes duplicate names unique; the binding uses its original JSON node associations rather than guessing renamed suffixes. The two new direct native seated clips retain each actor's own Avatar and the original chair placement; playback span is approximately 3.166667 seconds. Their hashes are in `audit.nativeDrinks`.

Export dependencies were installed locally under ignored `work/`: UnityPy 1.25.4, NumPy 2.5.5, Pillow 13.0.0 and the converter above. Export runs use one OpenMP/OpenBLAS thread. Reproduce with `PYTHONPATH=work/python` (Windows environment assignment) and:

```text
python tools/export_cantina_poses.py --clips hmn_cantina_standingfidget_shoulder,hmn_cantina_standingfidget_lookleft
```

## Confirmed unlock integration contract

The account parser exposes current owned UnitDefs but no acquisition timestamps (`helper/protocol.py`, existing account parsing). Existing telemetry's snapshot cleaner omits roster identities; current inventory counts cannot reconstruct their unlock order. A read-only check also found no installed `telemetry.sqlite3` on this computer. No historical events were manufactured or imported from counts, portraits or inventory.

`helper/cantina_unlock_history.py` owns a **separate** SQLite database at `%LOCALAPPDATA%/SWGoHBrowserCompanion/cantina-unlocks.sqlite3`. It accepts stable ally code, nonempty snapshot revision, finite positive `syncedAt`, and a nonempty distinct definition list with matching `rosterCount`. Missing, explicitly partial, cached-inspection, malformed and empty samples are ignored. The caller must supply a complete confirmed account read; a fabricated matching count is not independent completeness evidence.

The first accepted snapshot establishes a baseline and emits zero unlocks. Later complete snapshots record only previously unseen owned definitions, retaining the union of all known definitions so missing/reappearing units cannot become repeat unlocks. Per-account revisions are deduplicated durably, older timestamps are ignored, and `(account, definition)` is unique. Transactions serialize writers and close connections explicitly on Windows. Ships are retained in ownership knowledge but excluded from the public recent-character list using the existing catalogue's character type.

`observedAt` is the **confirmation time**, never an acquisition time. Revisions that reveal multiple additions do not prove their relative acquisition order: the internal sequence provides deterministic ordering within that tied observation, alphabetically inserted, with no claim of exact historical order. The database returns the latest five character observations; `latestConfirmedUnlocks(account,{limit:4|5})` deduplicates, orders and intersects them with current confirmed owned characters. Unsupported recent rigs are not impersonated. Supported owned fallbacks are explicitly labelled in `selectionReason` and the existing Cantina status text.

The narrow `helper/account_updates.py` hook records during the existing confirmed `Session.account` publication and adds `cantinaUnlockHistory` to the profile and existing account balance/status rows. Its summary wrapper preserves `roster`, `rosterCount`, `snapshotRevision` and history when the existing balance refresh serializes that same read. Cached account returns retain this metadata. `account-roster.js` forwards it through the existing `swgoh:alt-roster` event/local cache, publishing only catalogue-confirmed character definitions for patron selection. No statistics/history schema, server endpoint or refresh cadence was changed. Storage failures safely omit new history metadata.

## Files and validation

Owned changes: `main.js`, `account-roster.js`, `cantina-roster-patrons.js`, `cantina-wander.js`, `native-animation.js`; new `cantina-native-props.js`, `helper/cantina_unlock_history.py`, `tools/export_cantina_poses.py`, `assets/cantina/poses/*`; the narrow `helper/account_updates.py` hook; focused tests and this handoff. Screenshots and the synthetic report are under `output/playwright/`.

Deterministic validation commands:

```text
node --test --test-concurrency=1 tests/cantina-navigation.test.js tests/cantina-roster-patrons.test.js tests/cantina-native-props.test.js tests/native-animation.test.js tests/cantina-layout.test.js tests/cantina-render.test.js tests/cantina-floor.test.js
python -m unittest discover -s tests -p test_cantina_unlock_history.py
python -m unittest discover -s tests -p test_account_updates.py
python -m unittest discover -s tests -p test_account_balances.py
```

All 36 JavaScript tests and all 24 Python tests pass. Coverage includes ownership rejection, exact model bindings, recent4/recent5 selection, baseline/dedup/reload/replays/account isolation/partial reads, ship exclusion, summary-feed propagation, deterministic navigation and swept collisions, opposite pair roles/window/cooldown/removal, hidden freezes, bounded movers, fidget cleanup, normalized tracks and hashes, all 351 existing idle bindings, cup rest placement and animated wrist following without duplication, and mixer disposal.

The staged build uses `UV_THREADPOOL_SIZE=2`, `RAYON_NUM_THREADS=2`, `GOMAXPROCS=2` and `npm run build -- --outDir dist-cantina-fixture --emptyOutDir`. Vite's existing large-bundle advisory remains. The build directory is local and ignored; no deployment was performed.

`tests/cantina-browser-fixture.cjs` runs with Playwright CLI `run-code --filename` against an isolated Vite preview at `http://127.0.0.1:5201`. Every external/API request and non-GET is blocked. Two synthetic accounts supply four owned visitors plus two stationary representatives. The fixture observes native idle/turn/walk/context phases, both standing clips, at most two movers, modal freezing, rapid account switches and final empty-roster disposal. Inspection screenshots temporarily freeze the loop and restore the camera; the normal camera controls are used to bring a seated native patron into view. No performance parity or hardware benchmark is claimed.

The final guarded run passed: all three supported owned rigs fidgeted, walking displacement occurred, maximum movers was two, seated native drinking was observed, and both original cup meshes had their correct native parents. It reported zero page/console errors, zero mutations and zero account/API requests. The drinking inspection image visibly shows the attached cup at the seated patron's mouth.

Evidence:

- [Owned native walk](../output/playwright/cantina-owned-walking.png)
- [Ahsoka standing fidget](../output/playwright/cantina-fidget-AHSOKATANO.png)
- [Consular standing fidget and multiple owned patrons](../output/playwright/cantina-fidget-JEDIKNIGHTCONSULAR.png)
- [Vader standing fidget](../output/playwright/cantina-fidget-VADER.png)
- [Authored native seated drinking](../output/playwright/cantina-native-drinking.png)
- [Authored seated/table patrons](../output/playwright/cantina-authored-patrons.png)
- [Synthetic fixture report](../output/playwright/cantina-fixture-report.json)

## Remaining limitations / owner review

Owned-character seating, bar leaning and drinking remain disabled: no free chair/bar contact anchor with validated target pelvis/feet/hand offsets and compatible entry/exit clips has been established. Existing authored seats are occupied. Their native actors and wrist/cup offsets cannot safely be reused as owned-rig contact solutions, particularly with target weapons occupying those hands. No body is teleported to a seat and no cup is attached to an unverified owned-character grip.

Pairs remain safe idle fallback until opposite native roles are evidenced. No new rig beyond the three previously validated walk targets is advertised. The latest five observations can prioritize only those supported rigs; a newly unlocked unsupported character requires its own validated motion bindings. Multiple additions between reads have observation ordering only. These paths, pauses, fidget scheduling and pair guards are browser reconstruction, not recovered native navigation/controller AI parity. No authenticated/live-account integration was exercised; the owner should review the narrow serialization hook before integration.
