# Helper-only quest update

This tool prepares a new managed release containing the frozen helper tree while preserving the **current** frontend, all published assets, existing venv, open browser mode, encrypted sessions and history. It does not call the game, stop/start services, install packages, edit nginx or change access controls. Root owns the maintenance lease, deployment lock, fresh idle checks and service lifecycle.

## Frozen payload

- Archive: `work/private-deployment/quest-backend-update/helper-update.tar.gz`, 10,030,371 bytes.
- Archive SHA256: `26507b7c0d68425fced26efde535360d10c2a715de61141ba5d5fde4800097ca`.
- Canonical receipt SHA256: `7c59d1325c3eaf5a8a43d170f56cda83e638bcca1ca413aa5ef12b57f0f70d48`.
- Full 217-file helper manifest SHA256: `1c1c363c3f4575691b349e3a60a6555bf992a7fd646494f7d59c48b8438ed62e`.
- `helper/server.py`: `a96b48da1eb741530cc95c9538e2a20acbb09763006b76fe0cf40716dcb50412`.
- Parent release: `38053615d51c6186b88bf245970ac6eef52c39953403853b790d288a02ff31bf`.
- Preserved frontend index: `e855564932e0f4a247191772492490a8396849931c01bb33f995e5a4908962d0`.

Versus the sealed actual parent's helper inventory: nine changed, six added, zero removed, 202 unchanged. Changed: energy_refills, grand_arena, grand_arena_quests, live_controls, private_scene_preferences, questcomplete, questdonations, server, upgrades. Added: gac_quest_journal, gac_quest_reconcile, native_asset_cache_policy, quest_donation_diagnostics, status_transport, upgrade_batch. These names are Python modules under helper. The status transport startup hook is **not enabled** in this payload. Scene preferences include the third-view whitelist. The receipt records every member and the exact baseline linkage; the local sealed archive's hash differs from the served parent identifier, with an independently recorded logical-tree identity.

## Owner execution contract

Use a root-owned mode0700 workspace **outside** `/opt/swgoh-companion`, `/var/lib/swgoh-companion` and `/etc/swgoh-companion`. Upload only the tool, test, archive and receipt there. Never upload a raw account/status snapshot as a web asset or build artifact. Serialize the entire operation with the existing installation lock; this tool deliberately does not acquire a second nested lock.

While jobs continue, run the nine temp-directory fixture tests on Linux and read-only preflight/verification. These do not mutate the installed service:

```sh
python3 -B -m unittest discover -s tests -p test_private_backend_update.py -v
python3 -B tools/build_private_backend_update.py preflight
python3 -B tools/build_private_backend_update.py verify --archive helper-update.tar.gz --receipt receipt.json --receipt-sha256 7c59d1325c3eaf5a8a43d170f56cda83e638bcca1ca413aa5ef12b57f0f70d48
```

Keep the relative `tools/` and `tests/` layout for the fixture test import. Windows passes eight fixtures and skips the POSIX atomic directory-symlink replacement fixture; **run all nine on Linux before stopping**. The actual production read-only preflight found only `venv/lib64 -> lib`, supported unchanged. All payload links and escaping/absolute source links are rejected. Local full package verification took 31.762 seconds; measure production hashing time before stopping rather than assuming it fits the freshness window.

The owner must independently verify its existing maintenance file SHA256, drain queued/running commands and prove `busy=false`, `connected=false`, no running multi/account/link/operation/owning worker and exactly eight saved accounts. A busy run must continue untouched. Retain the final complete cached status privately outside webroot **before** service stop. Record the previous maintenance value for later restoration. Do not remove the hold until the owner has validated startup and safely releases it.

The current owner hold expected SHA256 is `b0805b09571ed5d8ca318277a9cbb34c6fffaa9f3f1b1eaa3d45f1516ade3375`; requestedAt is `1797175927.2533824`. This is a specific lease, not permission to adopt an unrelated future hold. Stage checks the exact marker bytes and matching observed requestedAt. Root must stop the service only after fresh idle/drain proof; CLI also independently requires systemd inactive/failed and MainPID0.

After stop, with the final status snapshot private0600 and less than120seconds old, invoke:

```sh
python3 -B tools/build_private_backend_update.py stage --archive helper-update.tar.gz --receipt receipt.json --receipt-sha256 7c59d1325c3eaf5a8a43d170f56cda83e638bcca1ca413aa5ef12b57f0f70d48 --status-snapshot /PRIVATE-WORK/final-status.json --maintenance-sha256 b0805b09571ed5d8ca318277a9cbb34c6fffaa9f3f1b1eaa3d45f1516ade3375 --composition /PRIVATE-WORK/composition.json
python3 -B tools/build_private_backend_update.py switch --status-snapshot /PRIVATE-WORK/final-status.json --maintenance-sha256 b0805b09571ed5d8ca318277a9cbb34c6fffaa9f3f1b1eaa3d45f1516ade3375 --composition /PRIVATE-WORK/composition.json
```

`/PRIVATE-WORK` is a placeholder for the separate root0700 workspace, not a literal deployment path. Defaults are the established SWGoH paths only. Capture the final snapshot there before stop; never falsify/touch its timestamp to evade freshness. If validation/hashing exceeds120seconds, abort the cutover and review timing rather than bypassing guards. Finish any private handoff files under the protected data tree before staging: it must remain unchanged through switch. Composition output must be outside that tree.

Staging hardlinks unchanged files, replaces changed helper files with fresh fsynced inodes, and never edits old linked contents. It validates parent integrity, full non-helper inventory including all977 added frontend assets, eight encrypted session records, data metadata and existing config markers. The new composition release has its own hash and `.backend-update.json`/`.release-files.json`; `.bundle-sha256` retains original base archive provenance, not a false claim that the helper tar is a whole-app installer bundle. Switch rechecks the entire staged app, old parent, private metadata and hold before atomically replacing `current`.

Root should compile/smoke imports using the existing venv without bytecode output/new dependencies, then start with the existing unit's `--no-browser --no-auto-connect --saved-only` flags. Validate read-only saved-account count, open browser access, frontend index, stage/control availability, maintenance and absence of unintended game jobs. Do not run a live battle or spending benchmark for this load.

## Rollback and retained results

If startup fails, root stops the new process and invokes:

```sh
python3 -B tools/build_private_backend_update.py rollback --composition /PRIVATE-WORK/composition.json
```

This requires the exact current composition, unchanged config markers and owner hold. It restores only the old symlink; **never** rewinds encrypted sessions, histories or keys. Root then starts the old service and restores/releases its previous maintenance policy as appropriate. No other website/configuration is modified.

Full last-run UI restoration is not implemented: startup initializes multiRun/results empty; existing private migration restores account balance cache, and the limited results/restore API is not full multi-account-run recovery. The final private full-status handoff preserves diagnostic evidence. Durable histories, encrypted sessions and operation logs persist, but this tool does not claim all previous UI run cards automatically reappear.
