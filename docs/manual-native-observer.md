# Passive native BattleStart observer adapter

Implemented on `codex/manual-native-observer` from clean `596b1b2`. Only new
`manual-battle/native-encounters/observer.py`,
`tests/test_manual_native_observer.py` and this document are committed. The
extractor, catalogue, UI, helper, Session/RPC, Cantina, account/runtime/dashboard
and all other checkouts remain unchanged. No registration hook was installed.
No game action, request/RPC, account refresh, spending, job, poll loop or live
capture was performed. No real packets were available or claimed in these tests.

The adapter synchronously receives an **already-successful** observation. It
validates an explicit original MissionIdentifier/BattleData pair, reuses
`extractor.capture_projection`, and retains a bounded enemy-only projection.
It never enables native combat or reports an account/quest outcome.

## Exact API

With the repository root on the owner's existing Python module path:

```python
from importlib import import_module

PassiveBattleStartObserver = import_module(
    'manual-battle.native-encounters.observer'
).PassiveBattleStartObserver

observer = PassiveBattleStartObserver()
result = observer.observe(
    mission_identifier=original_identifier_bytes,
    battle_data=successful_response_battle_data_bytes,
    successful=True,
    provenance=pairing_marker,
)
records = observer.records()       # detached safe records, FIFO order
limits = observer.diagnostics()    # counts/byte limits only
observer.clear()                   # discard retained records and pairing memory
written = observer.export('work/manual-native-observer/observations-001.json')
```

Import emits no output, reads no catalogue/data file and writes nothing. The
constructor reads the existing local 27-node catalogue once. Missing/corrupt
catalogue data produces `missing_catalogue` from `observe`, without fetch/retry.
`observe`, `records`, `diagnostics` and `clear` write no files. Only an explicit
`export(path)` call can write. The owner invokes the observer from one serialized
context; it creates no worker/thread, timer, listener or global observer.

Inputs must be immutable native `bytes`, **not** a full request, RPC response,
account snapshot, owned squad or decoded Session object. Success must be the
explicit boolean `True`, based on the existing operation's native success path;
it is not inferred from HTTP status, a truthy object or desired battle outcome.

The exact provenance dictionary contains these eight keys only:

```python
from hashlib import sha256

pair = object()  # opaque local marker at the point the existing pair is known
pairing_marker = {
    'schema': 1,
    'kind': 'existing-local-observation',
    'source': 'existing-success-hook',
    'pairedFromSameObservation': True,
    'requestMarker': pair,
    'responseMarker': pair,
    'missionIdentifierSha256': sha256(original_identifier_bytes).hexdigest(),
    'battleDataSha256': sha256(successful_response_battle_data_bytes).hexdigest(),
}
```

Use source `existing-held-packet` for an already-held successful pair. Synthetic
input requires **both** kind `synthetic-test` and source `synthetic-fixture`.
Synthetic labels remain in records/exports. Mixed synthetic/native provenance,
unknown/preview-derived sources, extra provenance fields, differing markers or
wrong byte digests are rejected. Markers must be the same plain `object()` by
identity; they cannot be a Session, account ID or arbitrary diagnostic string.
Do not reuse a marker across operations.

The caller must actually know that the bytes belong to the **same** completed
successful operation. Never select an identifier from the UI, enemy previews,
the latest global request or an unrelated cached request. A held packet with
only a mission text key, missing original identifier bytes or uncertain pairing
does not meet this contract. Do not manufacture missing inputs to admit it.

Native BattleData has no independent mission identifier, so neither matching
numeric encounter IDs nor hashes can authenticate a caller's false pairing
assertion. The adapter therefore requires explicit same-observation attestation,
identical opaque markers and matching digests. It additionally rejects a retained
BattleData byte identity if reassigned to a different identifier, even when both
missions share the same numeric encounter IDs. It never guesses a pairing from
composition. Original identifier/response digests and markers are not exported.

## OWNER-ONLY future hook example

This is a reviewable example, **not installed integration**. Call it only inside
the owner's existing BattleStart success branch, where the original request
field-1 MissionIdentifier bytes and **that same response's** field-1 BattleData
bytes are already held:

```python
# Owner bootstrap: construct once, using the import above.
manual_observer = PassiveBattleStartObserver()

def owner_after_existing_battle_start_success(identifier_bytes, battle_data_bytes):
    pair = object()
    return manual_observer.observe(
        mission_identifier=identifier_bytes,
        battle_data=battle_data_bytes,
        successful=True,
        provenance={
            'schema': 1,
            'kind': 'existing-local-observation',
            'source': 'existing-success-hook',
            'pairedFromSameObservation': True,
            'requestMarker': pair,
            'responseMarker': pair,
            'missionIdentifierSha256': sha256(identifier_bytes).hexdigest(),
            'battleDataSha256': sha256(battle_data_bytes).hexdigest(),
        },
    )

# At the existing successful observation point only:
# result = owner_after_existing_battle_start_success(
#     identifier_bytes_from_this_original_request,
#     battle_data_bytes_from_this_successful_response,
# )
# Keep the owner's original operation result, retry/spending policy and progress.
# Optional, separately chosen owner logging action; no implicit export:
# manual_observer.export('work/manual-native-observer/observations-001.json')
```

**No new request/RPC is needed.** Do not initiate, replay or retry a BattleStart
to populate this observer. Do not change retry or spending policy, refresh an
account, start another job, alter automatic mode, submit a win/retreat, or enable
native combat. A missing/unsupported/error observer result is a logging result;
it must not become an operation failure, an automatic retry or a progress change.
Primary owns any later registration and export policy. Already-held real packets
can be supplied without re-running a battle if their original native bytes and
successful same-observation pairing are established.

## Returned records, retention and privacy

`accepted` / `recorded` and `duplicate` / `unchanged` return a detached `record`,
eviction count, retained record count and retained canonical byte count. A record
contains `contentId`, closed-category provenance and `projection`. Its projection
uses the existing strict importer's enemy data shape: exact mission/encounter
order, cell order/slots, full PVE variants/counts, returned enemy definitions,
actual levels/tiers, raw fixed-point stats, stat controls, skill/ability references,
and matched enemy state/cooldowns. Absent values stay null; explicit zero stays
zero. No formula, default full health, unlock or playable status is invented.

The existing 27-node scope, complete encounter order, returned definition checks,
duplicate slot/instance/definition guards, explicit cell-index requirement and
ambiguous state-source rejection remain in force. Unknown runtime fields retain
only wire kind, encoded size and fingerprints, never their raw values. New
observer preflight also bounds field/repetition work and rejects a full RPC body
where known BattleData field types do not match.

The observer further removes **unmatched** unit-state values: they lack a proven
enemy cell association. Only `unmatchedUnitStatesOmitted` remains as a count, with
an empty `unmatchedUnitStates` array. Known native reference tokens and numeric
pool/meter strings receive conservative format bounds. A projection outside
those supported formats is rejected without echoing its values. The projection
fingerprint is recomputed after this privacy restriction.

The canonical safe projection fingerprint is the stable content ID. A replay
does not update FIFO position, provenance, counts or bytes. Seeds, rewards and
unit-instance IDs do not create durable identities: changing only those excluded
fields deduplicates to the same safe content. Changes to retained enemy evidence,
including unknown-field fingerprints, can produce another bounded record.
Synthetic and native kind labels are distinct. A duplicate preserves the first
admitted record's closed-category source.

Defaults and hard configurable bounds:

| Limit | Default | Hard range |
| --- | ---: | ---: |
| max_records | 16 | 1–64 |
| max_total_bytes | 2 MiB | 1 KiB–16 MiB |
| max_record_bytes | 256 KiB | 1 KiB–1 MiB; cannot exceed total |
| max_input_bytes (BattleData) | 4 MiB | 256 bytes–32 MiB |
| max_wire_fields (shared streaming budget) | 20,000 | 16–40,000 |

Identifier input is separately limited to 256 bytes. Known nested structures have
a depth bound of 12, encounters are capped at 8, cells at 12 per squad, returned
definitions at 512, and other per-field repetitions at 128. Inputs over these
bounds are unsupported; no fetch, retry or partial record is attempted.

Memory retention stores only canonical safe JSON bytes plus fixed-size first-pair
digests per retained record. FIFO evicts the oldest entries until both record and
byte caps fit. A single oversized record rejects **before** eviction. Byte limits
measure serialized retained data, not Python allocator overhead; raw byte and
streaming field budgets bound temporary parsing work. Caller-owned input bytes
remain the caller's responsibility and are never retained by this adapter.
There is no permanent dedup/pairing history after eviction or `clear`. Duplicate
safe projections keep the first pair's bounded conflict metadata, not an
unbounded list of alternate packet digests. Same-observation caller attestation
remains mandatory for every call.

Exports contain `schema`, kind `manual-native-observer-export`, false
`nativePlayable`, and the bounded `records` array. Consumers use
`records[n].projection` directly as the strict importer's sanitized projection
shape, with the additional unmatched-state restriction above. An export is
**not** the raw base64 input envelope accepted by the prior CLI and deliberately
cannot reconstruct it. No account snapshot, owned squad, session/auth fields,
seeds, rewards, unit-instance fields, raw unknown runtime values, opaque marker
objects or original byte digests are persisted. All native-playable flags remain
false, including valid synthetic observations and exported empty buffers.

`export(path)` requires a `.json` descendant of this workspace's
`work/manual-native-observer/`; relative paths are workspace-relative. Parent
traversal, other roots, symlinks/junctions and other extensions are rejected before
writing. It creates only the explicitly requested export and missing parents,
never overwrites an existing file, and removes its own partial file if a write
fails. Each file is bounded by retained bytes plus a small envelope. Exporting
multiple chosen snapshots is an owner policy; there is no append/poll/export loop
or automatic disk-history growth/rotation. Use generic filenames, not account IDs.

Rejected observations return fixed structured `status`, `code`, `reason` and
false `nativePlayable`; raw inputs, paths, arbitrary provenance and exception text
are never echoed. Main codes include `missing_native_bytes`, `missing_pairing`,
`missing_catalogue`, `unpaired_observation`, `pair_digest_mismatch`,
`pairing_conflict`, `unsupported_mission`, `missing_runtime_encounters`,
`missing_runtime_definitions`, `invalid_native_input`, and byte/field/retention
limit codes. Explicit unsuccessful operations return `ignored`. Unexpected
validation exceptions return `observer_error` without diagnostic input values.

## Verification and remaining input gaps

```powershell
python -B -m unittest discover -s tests -p 'test_manual_native_observer.py' -v
python -B -m unittest discover -s tests -p 'test_manual_native_encounters*.py' -v
python -B tools/extract_manual_native_encounters.py --check
npm test
```

Observer tests: **13/13 pass**, covering labelled synthetic observations, silent
import/public import, unchanged replay/detached copies, FIFO and total/individual
byte bounds, pairing-token/digest/cross-mission conflicts, missing/unsuccessful/
unsupported inputs, inherited importer guards, absent-vs-zero stats, signed
cooldowns, private/unknown data, unmatched states, error non-disclosure, safe
exclusive export, link/path bounds and partial-write cleanup. All accepted test
packets are synthetic and remain labelled synthetic. The previous encounter
suite passes 13/13, archive regeneration passes, and JavaScript regression tests
pass 54/54. No UI/build/browser verification was needed for this pure adapter.

The real input gap remains the original paired native bytes from an already-held
successful observation, with complete runtime enemy encounters and matching PVE
UnitDefs. The adapter supplies no data by itself and cannot authenticate false
caller provenance. Missing default cell indices, incomplete wave subsets,
unsupported native formats or unresolved state precedence stay blocked. Even an
accepted real observation supplies evidence, not native combat execution:
stat/ability initialization, complete rule/turn/effect/AI/lifecycle execution and
engine fidelity remain later dependencies. No real packet, live registration or
native playable battle is claimed by this milestone.
