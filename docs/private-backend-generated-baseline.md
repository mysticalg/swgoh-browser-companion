# Updating a generated backend release

The second helper update must use an explicit, independently hash-pinned generated baseline. It must **not** reuse `previous-380-source-sealed` with a fabricated `sameVerifiedLogicalTree` assertion. Original sealed-parent schema1 builds remain supported only for the original380parent. A non-original parent without all generated-baseline evidence fails closed.

Three evidence files are required:

1. The helper receipt that created the current generated parent. Its complete217member inventory must hash to its helper-tree digest, server member and static-file metadata must be valid, and its helper archive/parent/frontend pins must match the parent's composition.
2. The actual current release's `.backend-update.json`. Its SHA is independently pinned. The tool **recomputes its release identifier** from the original composition seed fields and requires it to equal the requested parent. It checks original `.bundle-sha256` provenance, not a boolean identity claim. For a schema2 parent, the prior generated-baseline evidence digest must also match the composition seed.
3. The actual current `frontend-overrides.json`, independently pinned after any frontend update completes. Its current index must match the requested index. A new additive frontend marker must identify the current parent and explicitly say helper/configuration were not changed. An unchanged older marker may be inherited only when its SHA and index are already proven by the generated parent's original protected-marker/index fields.

The resulting helper receipt is **schema2** and carries the complete old helper inventory plus evidence hashes. An old schema1-only stager rejects it instead of silently ignoring the new baseline guards. Before cloning, the updated stager independently compares the actual parent composition SHA, recomputed identity, original bundle marker, every actual parent helper file/hash/size and current frontend override SHA/index against that evidence. This prevents a nominal three-file delta from hiding a different live helper tree. The original first-update receipt/output cannot be overwritten by the second builder.

The first generated parent's `.release-files.json` can legitimately predate later assets-first/index-last frontend updates. It is not falsely accepted as a manifest of the new current frontend. Instead, current index/override pins authorize that frontend, and the stager captures/checks the **entire current** parent inventory before/after cloning and switching. Existing frontend assets/overrides, original bundle provenance, venv, open mode, encrypted sessions and durable history remain intact. Changed helpers and new composition/inventory files use new atomic inodes; unchanged files may remain hardlinks. Parent files are never edited through hardlinks.

## Exact current baseline and usage

The owner's completed read-only metadata audit supplied:

- Parent: `f7a3b45b28a4ccd309727c44f5eadaf9d5c1468f4cba4bf0fa8ca06e6c621b85`.
- Frontend after its completed independent update: `0189fe841080396c77ed90e60157016ebb84ac98a5429c486a78a4e552d62a3d`.
- Prior helper receipt: `work/private-deployment/quest-backend-update/receipt.json`, SHA `7c59d1325c3eaf5a8a43d170f56cda83e638bcca1ca413aa5ef12b57f0f70d48`.
- Actual composition copy: `work/private-deployment/gac-inspection-update/current-composition.json`, SHA `e73f1643fe76254409acd879ca3ee2f1f392516164babd9baa0a702a65867f06`.
- Actual current override copy: `work/private-deployment/gac-inspection-update/current-frontend-override.json`, SHA `da52c0f5295bce52613108f26127ba1000ad893b2483c8d569a9a520b0e7d1e7`.

These three actual files were accepted by the new generated-baseline validator:217prior helper files, original helper-tree digest `1c1c363c3f4575691b349e3a60a6555bf992a7fd646494f7d59c48b8438ed62e` and original380bundle provenance. This is offline evidence validation, not a new deployment or confirmation that a later working helper tree is frozen.

Root freezes the intended complete helper tree, obtains `digest`, and substitutes that digest below. Do not include later isolated author candidates or change the already frozen first-update artifacts:

```sh
python -B tools/build_private_backend_update.py digest
python -B tools/build_private_backend_update.py build \
  --expected-helper-sha256 FINAL_HELPER_DIGEST \
  --output work/private-deployment/gac-inspection-update/package \
  --parent-release f7a3b45b28a4ccd309727c44f5eadaf9d5c1468f4cba4bf0fa8ca06e6c621b85 \
  --frontend-index-sha256 0189fe841080396c77ed90e60157016ebb84ac98a5429c486a78a4e552d62a3d \
  --baseline-receipt work/private-deployment/quest-backend-update/receipt.json \
  --baseline-receipt-sha256 7c59d1325c3eaf5a8a43d170f56cda83e638bcca1ca413aa5ef12b57f0f70d48 \
  --parent-composition work/private-deployment/gac-inspection-update/current-composition.json \
  --parent-composition-sha256 e73f1643fe76254409acd879ca3ee2f1f392516164babd9baa0a702a65867f06 \
  --frontend-override work/private-deployment/gac-inspection-update/current-frontend-override.json \
  --frontend-override-sha256 da52c0f5295bce52613108f26127ba1000ad893b2483c8d569a9a520b0e7d1e7
```

After copying the new helper archive/receipt to the private root workspace, run read-only package verification and generated-parent preflight **before stopping**. Preflight now takes explicit parent/index and the new receipt pin; it refuses an unpinned generated parent:

```sh
python3 -B tools/build_private_backend_update.py preflight \
  --parent-release f7a3b45b28a4ccd309727c44f5eadaf9d5c1468f4cba4bf0fa8ca06e6c621b85 \
  --frontend-index-sha256 0189fe841080396c77ed90e60157016ebb84ac98a5429c486a78a4e552d62a3d \
  --update-receipt /PRIVATE-WORK/receipt.json --update-receipt-sha256 NEW_RECEIPT_DIGEST
```

`stage`, `switch` and `rollback` keep their existing arguments and all original stopped-service, fresh-idle/disconnected/empty-command-queue, exact maintenance-lease, eight-session, protected data/config, ownership, inode/byte-integrity and atomic-pointer rollback guards. Root must acquire a **new actual** idle/maintenance lease; this document does not reuse an expired first-update hold. The utility still never stops/starts services, contacts SSH, changes nginx/config, sends game requests or restores/replays run results. Run all15fixtures on Linux before cutover; Windows skips the two POSIX atomic-pointer tests. A multi-generation fixture proves exactly three GAC helper changes, updated frontend/added immutable asset retention, unchanged old release/hardlinks/private data, valid original bundle provenance, and a third child inheriting a verified unchanged frontend marker.
