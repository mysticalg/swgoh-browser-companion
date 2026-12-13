# Immutable frontend delta transport

`tools/private_frontend_transport.py` builds and composes frontend-only archive
deltas using Python's standard library. It makes no network, SSH, deployment,
game or account calls. The existing reviewed installer remains unchanged.

The caller retains an immutable full parent archive and its complete plain JSON
file map, `{ "app/path": "lowercase-sha256", ... }`. A rebuilt target must retain
**every parent file**, including old content-addressed assets. Only files under
`app/dist/` may be added or changed. All helper/backend/catalogue bytes remain
identical, and no account data, sessions, credentials, keys or logs are admitted.

## Builder contract

```text
python tools/private_frontend_transport.py build
  --parent-manifest /private-work/parent-files.json
  --parent-archive-sha256 PARENT_SHA256
  --target-archive /private-work/target-full.tar.gz
  --expected-target-archive-sha256 TARGET_SHA256
  --target-manifest /private-work/target-files.json
  --delta /private-work/frontend-delta.tar.gz
  --receipt /private-work/receipt.json
```

Inputs are immutable; outputs must be distinct, new files in existing
directories. Existing files are never overwritten. The builder verifies the
original target archive's complete compressed SHA-256 and every file against
the complete target map, rejects removals/backend changes, and emits only
added/changed regular `app/dist/**` members in the delta archive.

`receipt.json` is a **separate canonical sidecar**. Embedding it in the delta
while also putting that delta's SHA-256 in the receipt would create a circular
hash dependency. The sidecar contains exactly:

| Field | Meaning |
| --- | --- |
| `schema` / `kind` | `1` / `private-frontend-delta` |
| `parentArchiveSha256` | Exact immutable full-parent compressed archive |
| `targetArchiveSha256` | Original target compressed archive, for provenance |
| `deltaArchiveSha256` | Exact emitted delta compressed archive |
| `parentTreeDigest` | SHA-256 of canonical complete parent file map |
| `targetTreeDigest` | SHA-256 of canonical complete target file map |
| `targetFileCount` | Exact target regular-file count |
| `targetFiles` | Complete target path-to-SHA-256 map |
| `changedFiles` | Map of each delta path to `{beforeSha256, sha256, size}` |

`beforeSha256=null` identifies an addition. Changed existing paths carry their
old hash. All identities are unique. Canonical JSON is UTF-8, sorted keys,
compact separators, no nonfinite numbers, and one terminal newline. Duplicate
JSON keys are rejected. The builder prints one JSON result with
`deltaSha256`, **`receiptSha256`**, `targetTreeDigest`, `fileCount`,
`changedFileCount`, `addedFileCount` and `deltaBytes`.

Pin `receiptSha256` in the authorized private workflow. It authenticates the
complete target file map and all archive pins. Do not accept a replacement
receipt hash supplied alongside an untrusted uploaded receipt.

## Linux runner composer contract

```text
python tools/private_frontend_transport.py compose
  --parent-archive /private-work/parent-full.tar.gz
  --delta /private-work/frontend-delta.tar.gz
  --receipt /private-work/receipt.json
  --expected-receipt-sha256 AUTHORIZED_RECEIPT_SHA256
  --workspace /private-work/composition
  --output /private-work/composition/composed-full.tar.gz
```

The explicit workspace must already exist. Output must be a new file within
it. After validating the receipt and both compressed-archive pins, the composer
allocates **one fresh `frontend-compose-*` tree** directly inside that workspace.
It never extracts into an existing release or copies an old checkout over a new
one. It provides no arbitrary recursive cleanup operation. The fresh tree is
retained on success/failure for inspection; normal runner workspace disposal
can remove the job-owned workspace later.

The composer streams and hashes the entire parent, verifies its exact file map,
and **skips writing old versions of changed files**. It then admits exactly the
receipt's changed regular members from the delta: no missing/extra/duplicate
entries, directories, links or helper paths. It verifies every final file and
the exact complete target count/map before writing a new full archive. It then
streams that newly written archive again and verifies its complete file map.

New archive files have regular mode 0644, zero timestamp/UID/GID and no owner
names. The composer prints one JSON result:

```json
{"bundleSha256":"computed-full-archive-sha256","fileCount":123,"targetTreeDigest":"verified-target-tree-sha256","receiptSha256":"authorized-receipt-sha256","bundleBytes":123456,"workspaceTree":"fresh-job-owned-tree"}
```

Use the **computed `bundleSha256`** with the unchanged installer. The composed
gzip archive is not claimed to be byte-identical to the Windows-built target:
compression headers, entry ordering or metadata can differ. The pinned receipt
and exact per-file target map are the byte-admission authority; the computed
full archive SHA-256 pins the actual installer input.

## Bounds and rejection rules

Both paths enforce maximum 4 GiB expanded file bytes, 512 MiB per file and
200000 regular files. Tests can lower these bounds; callers cannot raise them
above the production ceilings. Input compressed streams, total tar header
work, per-file PAX/GNU long-name metadata (64 KiB maximum) and trailing padding
are bounded separately. File bodies are copied/hashed in bounded chunks.

The reader does not use `extractall` or unbounded `getmembers`. It validates tar
headers and bounded PAX metadata itself before body allocation. Paths must be
portable canonical POSIX application paths: no absolute/traversing paths,
backslashes, drive/alternate-stream syntax, control characters, hidden path
components other than retained `.gitattributes` leaf metadata, portable case
collisions or file/directory collisions. Symlinks,
hardlinks, devices, FIFOs, sparse files, special mode bits and private state/key
extensions are rejected. Compressed private-state filename suffixes are checked
too. Only the existing installer application scope is admitted.

The complete application map must retain `app/helper/server.py`,
`app/dist/index.html` and `app/assets/roster/catalogue.json`. A receipt cannot
authorize changing helper files or deleting old assets, even if its digest has
been freshly pinned. Inputs changing while held open also fail verification.

## Validation

```text
python -m unittest discover -s tests -p test_private_frontend_transport.py -v
```

Synthetic fixtures cover full byte/manifest roundtrip, safe final modes,
changed-only small payload, old asset retention, backend/addition/deletion
refusal, corrupt parent/delta/receipt/target bytes and digests, malformed or
noncanonical receipts, duplicate identities, missing/extra delta members,
escaping/private paths, links/special files/modes, PAX long names and bounded
metadata, small resource-limit fixtures, immutable outputs, workspace scope and
the actual CLI build/compose contract. No multi-gigabyte fixtures or real user
account/application archive extraction is required by these tests.
