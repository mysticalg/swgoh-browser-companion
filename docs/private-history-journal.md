# Private per-account history journal

`helper/private_journal.py` provides an isolated, standard-library archive for
already-confirmed telemetry. It makes no network/game requests, runs no worker,
and has no automatic singleton, server endpoint or integration side effect.
The primary owner must connect the existing sanitized authoritative event flow.
Do not pass raw profiles, account/session records or RPC envelopes.

## API

```python
from private_journal import PrivateJournal

# Absolute directory supplied by the private server operator, outside all
# served directories. No default path or private deployment address is stored.
journal = PrivateJournal(private_data_directory, web_roots=served_directories)
journal.append(confirmed_event)       # True for new durable row; False for replay
journal.import_events(confirmed_rows) # {appended: n, duplicates: n}; at most 2000
page = journal.read_events(ally_code, after=0, limit=1000)
report = journal.recover(ally_code)
```

`append` accepts the flat event objects returned by
`TelemetryHistory.history()['events']`. Source `sequence` is validated and
discarded: it is an ephemeral database cursor, not a global event identity.
Existing journal rows may also be imported. Inputs are copied into strict
schemas; caller changes after a call cannot mutate retained history. The
returned read page contains `schema`, `allyCode`, `events`, `cursor`, `hasMore`
and a recovery report. Its cursor counts retained rows in that account's file,
independently from the existing telemetry database cursor. No open connection
or background resource needs closing.

Each account gets `<nine-digit-ally-code>.jsonl` and a private `.lock` sidecar.
Only the validated ally code determines filenames. No account name, event ID,
item ID, URL or arbitrary input path is used to construct a filename. The
constructor rejects relative directories, directories under the project or
declared served roots, and ancestors of those roots. Supplied served-root
aliases must all be declared; a storage helper cannot detect an external web
server's arbitrary URL alias configuration.

## Confirmed schema and provenance

Every row includes schema1, stable `eventId`, `allyCode`, source `occurredAt`,
derived UTC `occurredAtUtc`, UTC `recordedAtUtc`, `kind`, `source` and restricted
`provenance`. UTC strings use an explicit `Z` suffix. Reimported journal rows
retain their original recorded time; first retained source timestamps win when
the same identity is replayed with a later ingestion timestamp.

Only these existing telemetry kinds and their known fields are accepted:

| Kind | Required authoritative source | Allowed content |
| --- | --- | --- |
| `snapshot` | `confirmed-snapshot` | Revision, baseline/incomplete flags, sanitized profile level/GP/roster count, timestamp, account/name/revision, currencies, energy, inventory items, objectives/tasks, resource deltas, quest progress and claim transitions |
| `item-grant` | `verified-receipt` | Stable receipt ID, optional verified revision and bounded identified item rows: category, quantity, optional name/bonus |
| `battle` | `confirmed-battle-result`, `confirmed=True` | Only exposed confirmed metrics: battles completed, wins/losses, kills, damage dealt/taken, healing, debuffs/buffs, assists, revives, critical hits and turns |

Unknown keys are rejected at every supported depth, including auth/session,
nonce, token, request/response, headers, initial account and raw payload
envelopes. Errors do not echo supplied secret values. This is structured
allowlisting, not a general detector for a secret deliberately disguised as a
legitimate display name or identifier; producers must supply sanitized events.
Identity strings are bounded, quantities are finite/nonnegative and cannot be
booleans or numeric strings, integer counters stay integers, and account and
revision identities must agree. Delta arithmetic is checked. A baseline may
not carry historical gains or claim transitions. Missing battle counters or
metadata remain absent rather than being manufactured as zero.

The journal records events without aggregating them or labeling a balance as
historical collection. A reward receipt and its later inventory delta remain
distinct provenance records. Downstream statistics must retain their existing
receipt-versus-delta reconciliation instead of summing both as new collection.

## Replay and durability

Deduplication is account-scoped and survives reload/reopen. Stable event IDs,
verified receipt IDs and snapshot revision plus compact/detailed scope identify
replays. Reimporting a snapshot from another archive may change its derived
baseline/delta context; if its authoritative profile is identical, the first
retained row wins. The same revision with different authoritative profile data,
or the same receipt/event identity with different confirmed values, raises
`JournalConflictError`; no replacement or extra row is written. Exact compact
and detailed observations may coexist under distinct stable event IDs.

Writes are serialized across threads and journal instances using a shared
directory lock. Cooperating processes additionally use per-account OS file
locks (`msvcrt` on Windows, `flock` on POSIX). All writers must use the module;
external file edits are outside its write coordination. Each append writes one
JSON line, flushes it and calls `fsync` before returning True by default. POSIX
also syncs the directory entry when creating an account file. Storage and
filesystem hardware still determine power-loss guarantees. An explicit
`fsync=False` flushes Python buffers but forfeits per-event durable-sync claims;
the private server should retain the default.

No persistent dedupe index exists, so there is no second database/index to
commit or recover atomically. An account's identity index rebuilds lazily from
its validated file and caches only identity fingerprints, not every payload.
Other instances' appends invalidate the cached file signature. Memory used by
the identity index grows with the account's retained event count; a large-file
deployment may need a reviewed durable-index extension later.

JSON records are bounded to 1 MiB, batches to 2000 records, and nested lists
to existing schema limits. Reads return bounded pages, though validation/index
recovery scans the account file. Retention is append-only and unlimited:
**no valid row is automatically deleted, pruned or rotated**. Disk monitoring,
backups and an explicit archival policy belong to private-server operations.
Do not delete files or reset a cursor to simulate a new history baseline.

## Interrupted writes and corruption

Recovery validates all preceding complete rows before changing a final tail:

- A final complete valid JSON event without a newline gets its newline appended.
- An invalid UTF-8/JSON final fragment without a newline is truncated at the last
  verified boundary. The report includes its byte count. Valid prior bytes stay
  byte-for-byte unchanged; the incomplete event is not inferred or confirmed.
- An invalid complete/interior line, invalid schema/account, duplicate on-disk
  identity, excessive line or nesting raises `JournalCorruptionError` and
  preserves the file. No automatic skipping or speculative rewrite occurs.

Recovery itself is flushed/synced with the same policy. A write or sync failure
raises; it is not reported as durable success. If a complete record reached
disk before the error, the next recovery retains it and its retry deduplicates.
Import batches validate all schemas before any append, but successful individual
appends are not rolled back if a later storage/conflict failure occurs.

## Private permissions and integration boundary

Directories/files are created with restrictive modes and enforced as 0700/0600
on POSIX. Symlinks and non-private hard-linked/nonregular account files are
rejected. Windows mode bits do not enforce a private ACL; the operator must
place the directory under a service/user-only inherited ACL and keep it outside
static file serving, repository commits and public artifacts. The module does
not weaken or fabricate Windows ACL guarantees.

The current change does not modify telemetry producers, server/actions, browser
history, running jobs or deployment settings. Only a reviewed primary hook
should append confirmed events; historical imports must use existing sanitized
telemetry records, not account payloads. Keep private history access behind the
server's existing authenticated/private deployment boundary.

## Verification

```powershell
python -m unittest discover -s tests -p test_private_journal.py -v
```

Tests use temporary directories exclusively, including a temporary existing
TelemetryHistory SQLite source. They cover append/UTC/provenance, reopen and
receipt/revision replays, archival import and paging, account separation,
malformed values and nested secret envelopes, conflicts, concurrent instances,
tail/UTF-8 recovery, complete-corruption preservation, durable-sync behavior,
sync-failure retry, path exclusion and private modes where supported. No actual
user history or runtime account data is read or written.
