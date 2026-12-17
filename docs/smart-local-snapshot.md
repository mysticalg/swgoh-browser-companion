# Smart Complete account snapshots

Smart Complete starts with a full account read, then maintains a private local
snapshot for the run. Successful supported actions update both the native raw
records (`session._initial`) and the public profile used for subsequent planning.
A final full read reconciles the result: **two GetInitialData requests for a
normal run, regardless of the number of nested account() calls**. Ordinary
manual Refresh remains a full read; this optimization is scoped to Smart
Complete. No intermediate account request is dispatched, including on error.

The helper consumes inventory credits/debits and returned Player/roster records,
plus native envelope updates for challenges, campaign progress, daily action
caps, cooldowns, store offers/shipments and inbox additions/removals. Wire tags
are taken from the recovered native 0.41.1 ProtoOutput declarations. Currency,
material and gear quantities are added/subtracted; returned unit records,
including new unlocks, replace their matching instances. Player level-ups and
XP updates apply directly. Returned energy records take precedence over energy
bonuses and calculated mission costs, preventing double counting. SIM receipts,
calendar/inbox claims, mod changes and supported Galactic War status updates
are applied by the same local adapter.

After an accepted action it can also predict refill purchase counts, objective
claimed flags, energy-claim timestamps, store purchase counts and shipment
purchased flags. Native updates override these predictions. Quest progress can
be predicted from the submitted battle criteria, known win counters and native
mission costs, then refined by returned quest updates. A first-route progress
probe no longer downloads the account. Predicted progress is labelled as
projected and checked at the end; it is not an authoritative group receipt.

Unknown reply/delta fields, incomplete responses, unsupported dynamic messages
or uncertain requests end the run before more mutations. They use the final
account request to reconcile rather than adding a third download and resuming.
A known daily reset also ends the run. Long local planning does not expire into
another account download. Free offers with an omitted cooldown are treated as
consumed for the run; the final read restores their actual availability.

Smart uses its ordinary single-route SIM requests (still up to twenty SIMs per
request) and individual upgrade actions. Its optional multi-route native bursts
and grouped gear path require authoritative intermediate snapshots, so Smart
does not enter those paths under this policy. Standalone grouped runners keep
their existing snapshot/ledger guarantees. Existing resource projections are
bypassed inside Smart so SIM rewards are applied only once.

Reconciliation checks identity, currencies, energy (with ordinary regeneration
allowed), inventory quantities, unit progression, quest progress/claimed flags
and refill counts. A mismatch reports an error and returns the fresh server
state. A lost response is never resent. Cancellation clears the private
projection and forces the next account access to read the server; cancellation
before the final update can therefore use fewer than two reads. A failed final
download is reported and never retried automatically.

Each result includes `snapshotStats` with `remoteSnapshots`, `localUpdates`,
`localReads` and `fallbacks`; an operation-log summary shows the counts too.
These counters measure account downloads, not total RPCs or elapsed time.
`fallbacks` counts unsupported state-adapter outcomes; in Smart these end the
run instead of performing an intermediate download.

`tests/test_smart_snapshot.py` exercises the real Smart energy preflight against
an independent simulated protobuf server. Twelve refill purchases require two
full reads (start/end), compared with thirteen for start plus one per purchase.
`tests/test_smart_two_snapshots.py` also runs the real Smart free-reward/farming
path for a quest claim, bonus energy claim and one hundred SIMs with exactly two
account downloads. It covers multiple farms, level-ups, new units, first-route
quest projections, long planning, direct/forced refresh attempts, unknown claims
and lost responses. No live game mutation is needed for these tests.

Load the changed helper code only when the helper is idle. A running process
continues using its loaded modules until a helper feature reload or restart.
