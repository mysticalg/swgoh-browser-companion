# Durable native SIM bursts and integrated Smart control

The source now includes a persistent intent ledger, a real multi-route farming
caller in `helper/smart.py` / `helper/farming.py`, and a controlled 1/2/3 choice
in `smart-ui.js`. The 77-line reviewed caller diff was applied only after both
original source hashes matched. Existing uncommitted refill/daily/quest logic
was preserved. No game requests, job cancellation, helper reload or deployment
were performed by this worker; the primary owner controls idle loading.

Owned tracked additions in this continuation:

- `helper/smart_burst_intents.py`
- `tests/test_smart_burst_intents.py`
- this document

Ignored owner-review artifacts are under `work/smart-burst/`:

- `proposed-integration.patch`: only the two shared caller files above.
- `proposed-integration-manifest.json`: exact base/candidate source hashes.
- `validate_proposed.py`: applies the diff **only to disposable temporary file
  copies**, then executes the resulting full Smart routine against fixture
  accounts. It never changes the primary source or starts a real Session.
- `proposed-integration-validation.json`: full-caller fixture results.

The prior native packing module and its 23-test suite remain in
`helper/smart_burst.py` and `tests/test_smart_burst.py`; see `smart-burst.md` for
original schema/source evidence and measured request reductions.

## Persistence and exact lifecycle

`IntentStore(absolute_private_sqlite_path, web_roots=...)` accepts only a path
in an existing private directory, rejects served-root paths and filesystem
links, creates a private regular database, and uses SQLite transactions with
`BEGIN IMMEDIATE` and `synchronous=FULL`. On Unix the database is mode 0600;
Windows directory/file ACLs remain the deployment owner's responsibility.
No connection/credential export, request token, auth token, raw payload,
full profile or account envelope is stored.

Its records contain an exact nine-digit account key, source revision and
digest, observation timestamp, caller intent and reservation owner IDs,
distinct mission/count targets, explicit goal/lifecycle definitions and the
combined ticket/energy reservation. Crystal reservation must be zero. One
account can hold only one prepared/dispatched/unresolved reservation, across
threads and separate store instances.

The transitions are:

```text
confirmed fresh snapshot -> prepared -> dispatched -> confirmed
                                |             |
                                v             v
                   cancelled-before-send    unknown
                                              |
                           exact fresh authoritative goal proof
                                              v
                                          reconciled
```

The `dispatched` write is committed **before** transport can be called. A crash
after that marker, including the ambiguous gap before the actual send, leaves
the account blocked. An actual child-process `os._exit` fixture proves the
marker survives process exit. A new job/owner/intent ID does not bypass it.

`cancel_before_send` is legal only while still prepared. It races atomically
against `mark_dispatched`: exactly one can win. After dispatch, cancellation
is unknown and no request is replayed. A prepared intent found after a restart
can only be recovered as not-dispatched using a genuinely new authoritative
snapshot. It cannot be dispatched using an old process's held baseline.

Opening a new store instance does not bless its stored latest revision as a
new observation. `observe_snapshot` requires a genuinely new revision before
new dispatches in that process. Reused older revisions, changed data under the
same revision, older observation times and stale baseline references fail
closed. Normal same-process re-use of the exact latest confirmed observation
is idempotent. Every subsequent successful burst gets a new post-write snapshot
and replans from it.

Confirmed, cancelled and reconciled intent IDs remain replay tombstones.
Unknown/dispatched rows never expire or get pruned into permission to retry.
Retention is bounded by **hard capacity**, default 32 accounts, 4096 intents
and 16384 snapshot identities per account. Capacity exhaustion stops new
dispatches without deleting proof. The owner may increase bounded limits after
review (maximum 50000 intents / 200000 snapshots per account); there is no
automatic destructive reset or history-expiry API.

## Unknown is not inferred success

`DurableBurstExecutor` composes the existing ordered native runner with this
ledger. It commits preparation/dispatch before transport, performs the one
post-burst snapshot/resource check, and confirms only the exact same account,
reservation and fresh source revision. It distinguishes native rejection from
unconfirmed/partial outcomes, preserves the durable blocker, and never falls
back to replaying failed group entries individually.

Normal confirmation means native receipts and post-snapshot resources match.
It continues to expose `questProgressConfirmed=False`; no daily/quest counter,
per-node loot, kill or victory is invented from ticket use or balance drift.

`reconcile_goals` accepts only `authoritative-goal-snapshot` evidence naming
the exact fresh revision and **every original goal ID, kind and lifecycle**.
Each exact quest/daily counter or inventory-minimum goal must meet its target.
Changed stages, partial counters and balance-only proof fail. A `mission-sims`
goal has no proven authoritative cumulative counter, so a fabricated SIM
count cannot unlock an unknown dispatch. Such a case remains Needs attention;
this implementation deliberately supplies no automatic reset/retry button.

Successful goal reconciliation is recorded as
`goals-satisfied-original-application-unknown`, with no historical reward
receipt or claim that the original action succeeded. The original intent ID
still cannot be reused.

## Receipt attribution and recovery

A resource-confirmed group produces **one** stable receipt identity derived
from account plus intent, and one normalized item list. The ledger stores the
allowlisted list with the confirmation transaction, so a crash before
telemetry/UI publication does not discard the receipt projection. No raw
native response is written to disk.

`pending_receipts(account)` returns these normalized receipts until explicitly
acknowledged with their exact event ID. The owner may submit them to the
existing idempotent telemetry grant sink using that same ID, then acknowledge.
An unavailable sink leaves the receipt pending; it does not turn the game
action back into runnable work. Repeated delivery must use the same identity.

The finished caller receives the native group once into `RewardTotals`, marks
items with the same receipt ID, emits a batch-scoped summary, and records that
grant once. It does not copy the whole group to each mission, and it does not
add the resulting inventory change as a second reward. The existing confirmed
snapshot/telemetry path continues to own resource and quest sampling.

## Current Smart integration and UI compatibility

The merged caller accepts the Smart payload option `nativeSimBurstLimit`, default
**1**, maximum **3**. It preserves the exact existing default single-node
route. It adds a durable guard immediately after Smart's initial read, before
refill preflight or any other mutation, and at single-node farming entry.
Thus switching the option back to 1 cannot bypass an unknown prior burst.

The first opt-in multi-route caller is the **existing Galactic Legend shard
prerequisite stage**, only when the user already selected a Legend goal and
enabled automatic farming. It uses existing `legends.priorities` evidence,
selects the same first currently useful route for each ordinary energy kind,
and requires distinct prerequisite base-unit identities. With at least two
routes, it calls `farming.run_multi` and the finished
`farm_independent_nodes` sidecar. Otherwise the original loop runs.

The sidecar packs up to the configured number of eligible ordinary **short
tails**, reserving at most 20 combined SIMs and all shared energy/tickets. A
route must fit its complete currently available tail below 20 SIMs, and the
entire group must fit 20. Full 20-SIM/bulk routes retain the original deferred
single-node path: splitting those under a 20-total group cap would not reduce
SIM calls and would add confirmation reads. A regression explicitly prevents
that performance regression. It keeps the
existing maximum **100 SIMs per selected node for this stage**, checks source
identity/resources, performs one native group request and one authoritative
post-group check, then calls the native Legend planner again. Satisfied or no
longer needed routes stop immediately. It never adds a new route merely to
fill a group. Unsupported/capped/cooldown routes and leftover work use the
existing sequential farming/refill code only after the durable guard is clear,
with the original remaining per-account crystal budget and node ceiling.

Refill quota -> selected dailies/claims -> later selected work remains the
source order. These bursts do not combine a daily's probe with a dependent
continuation, quest prerequisites, claims, same-unit upgrades, refills or
BattleStart/Finish. They introduce no same-Session concurrency or extra
cross-account threads.

This first caller does **not** make all of Smart concurrent. Runs without an
eligible multi-route Legend farming stage, single-node farming, native combat
simulation, capped event routes and quest-effect submission retain their
existing behavior. Expanding to generic objective-material routes requires
proving that their goals/drop coverage are independent before grouping them;
the existing receipt-deferred generic resource scope is unchanged.

The owner-invoked runtime path is `data_directory()/smart-burst-intents.sqlite3`,
outside the application tree. The module opens no runtime store on import.
Include that database in the private idle-boundary migration/backup together
with other private state once the feature is enabled. Use SQLite backup or a
safe idle copy, preserve restrictive directory access, and never serve it as a
frontend asset or put it in a public repository/artifact.

## Validation and owner loading

The continuation's 27 unique focused tests cover durable append, immutable
intent identity, fresh revision requirements after restart, actual process
exit after dispatch, atomic cancel/send race, concurrent reservation owners,
account isolation, stale/out-of-order/partial evidence, bounded fail-closed
retention, secret-field rejection, recoverable normalized receipts, adapter
cancellation/unknown results, the real farming caller, replan behavior and
unchanged fallback budgets/ceilings.

```powershell
python -m unittest discover -s tests -p test_smart_burst_intents.py -v
python -m unittest discover -s tests -p test_smart_burst.py -v
python -m unittest discover -s tests -p test_smart_burst_integration.py -v
node --test tests/smart-burst-ui.test.js
```

The proposed-source full Smart fixture passes both settings:

- Limit 1: refill preflight, then the two original single-node callbacks; no
  native group call is introduced.
- Limit 3: refill preflight, then one real sidecar/native-payload fixture call
  for the two selected routes, one receipt and no legacy duplicate calls.
- A persisted unknown dispatch blocks **before refill preflight** even when a
  later Smart invocation selects limit 1.
- Source-order validation retains preflight before dailies before later bursts.

All transport in these checks is local fixture code; actual game requests are
zero. The original proposed diff is retained as review evidence and must not be
reapplied to the already integrated source. The merged Smart/preflight/packing
suites passed 105 tests, followed by 5 real-source integration tests. The owner
packages the complete helper and loads it only under the idle guard. No live
multi-node success or whole Smart wall-time speedup is claimed.


## Visible choice and measured merged caller

Under Smart Complete -> Activities and spending settings, **Maximum independent
SIM targets per account** offers 1 (standard/default), 2 or 3. Its select uses
the existing `swgoh-ui-setting-v1:smartnativeburstlimit` browser preference,
including the existing private browser-settings migration. The shared UI choice
is copied into each account's future Smart payload; it does not pool budgets.

`smart.NATIVE_BURST_VERSION=1` is advertised by the primary-owned existing
`actions.enrich` feed as `profile.smartNativeBurstVersion`. The UI disables the
choice and omits `nativeSimBurstLimit` completely for an older helper. During a
run both the setting and Smart start control are disabled, and the start handler
also rejects a programmatic invocation. No new polling or reload request exists.
`ORDER_VERSION=1` remains unchanged because the refill/daily ordering is intact.

The Edge browser fixture passes old-capability payload omission, supported
selection, preserved crystal/shop budgets, all-account context, busy no-submit,
preference restoration after reload and desktop 980x620 / mobile 390x844 checks.
There are zero API/game requests, page errors or unexpected requests. Browser
plugin was not available; the repository's Playwright/Edge path was used.

The **actual merged Smart routine**, including real SQLite intent persistence,
was measured on an identical two-route, 10-SIM-per-route workload. The fixture
models the existing unchanged-read cache and write invalidation; native median
latencies are scaled 1:50, with three trials per mode:

| Path | SIM RPCs | Account reads (including common initial read) | Median elapsed |
| --- | ---: | ---: | ---: |
| Standard limit 1 | 2 | 3 | 0.379089 s |
| Eligible-tail limit 3 | 1 | 2 | 0.312865 s |

Total calls decrease **5 -> 3**, or **4 -> 2** for the eligible work excluding
the shared initial read. That measured fixture was 17.47% faster with identical
final currencies, energy, items and per-node request quantities. Timing varies
with local load and is not a production claim. Full bulk routes are explicitly
covered by a regression ensuring they retain the old deferred path rather than
add confirmation reads. The GUI stays at 1 until the user chooses otherwise.
