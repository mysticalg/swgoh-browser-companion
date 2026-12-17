# Confirmed Cantina activation arrivals

`cantina-activation-arrivals.js` is a pure, bounded controller and persistent
ledger. It does not load assets, find doors, invent navigation coordinates,
choose substitute models, start animation loops or call game APIs. Scene wiring
and browser verification remain with the primary owner.

## Existing source evidence and boundary

`helper/cantina_unlock_history.py` baselines complete revisioned rosters and
records later observed owned-base additions. Its source is
`confirmed-owned-additions`, with at most five recent definition/observedAt/
revision/sequence rows. Those are **observation times**, not proven acquisition
dates. They also lack instance IDs, so they cannot independently prove the exact
unit required for an arrival.

`cantina-roster-patrons.js` correctly intersects recent additions with confirmed
owned definitions for patron selection. However `account-roster.js`'s normalized
`ownedDefinitions`/`rosterConfirmed` UI summary likewise lacks instances and is
too weak for entrance proof. This controller consumes the existing full native
profile shape, including actual `instanceId`, `definition` and optional full
`definitionId`, with the existing native unit catalogue's type1 classification.
Portrait selection, supported-model lists, log text, shards and inventory totals
never establish ownership here.

## Construction and confirmed observations

```js
const arrivals = createCantinaActivationArrivals({
  clock: () => estimatedEpochMilliseconds, // Explicit source-consistent clock.
  catalogue,                              // Existing {units:{base:{type:1}}}.
  storage: existingPrivatePreferences,     // Optional getItem/setItem adapter.
  savedLedger,                            // Optional exported object/JSON.
});

arrivals.observe({source:'confirmed-snapshot', confirmed:true, profile});
```

`clock` is required and returns finite epoch milliseconds, aligned with the
producer's `profile.syncedAt` seconds. There are no implicit timers or wall-clock
reads. `unitType(definition)` may replace the catalogue lookup when the existing
owner already exposes that exact native classification.

Only the authoritative producer adapter may label a frame confirmed. Its
profile must contain a nine-digit allyCode, snapshotRevision, positive syncedAt,
complete rosterCount matching roster length, and true instance/base identities.
`rosterPartial` and `inspectionCached` frames are rejected. A truly empty roster
additionally requires explicit source `rosterComplete:true`. Missing instance
IDs, mismatched full definition IDs/types, duplicate owned bases/instances and
instance rebinding to another base are rejected. Loaned/borrowed/temporary/
preview or explicitly unowned rows are excluded. Ships/unknown types cannot
produce character arrivals; old unknown baseline members do not become new
activations merely when their type later becomes available.

The first accepted roster for each account in a controller session is a silent
baseline, including offline additions after reload. Upgrades, rarity/level/gear
changes and existing-base instance changes do not create arrivals. Known bases
and identities are retained across temporary disappearance, account selection
and generation changes. They are not rearmed by numeric or revision drift.

For later fresh complete snapshots, newly owned type1 bases create arrivals
keyed by account+base+instance. Default freshness is10 minutes, with at most10s
future clock skew. Stale new observations get an explicit expired disposition
and never become a late entrance from a later inventory replay. Older account
timestamps and processed revisions are rejected as out-of-order/replayed.
Each account retains at most64 recent revision IDs; permanent known-unit state
prevents completed arrivals from replaying even after revision/terminal pruning.

## Optional activation receipts

The current addition-history feed is sufficient for observed additions once a
session baseline exists. If an authoritative producer later exposes a stable
activation receipt, it may supply:

```js
arrivals.observe({
  source:'confirmed-character-activation', confirmed:true,
  allyCode, eventId, definition, instanceId, observedAt, // observedAt in seconds
});
```

Receipts require an already-observed account baseline, true type1 metadata and
fresh identified source. A receipt alone never reserves/spawns a character. A
subsequent distinct confirmed roster revision must contain the **same** instance
and base. Its timestamp must be consistent with receipt time, allowing1s for
the current producer's whole-second syncedAt precision. A different actual new
roster instance may qualify independently as an observed owned addition, but
cannot be attributed to that receipt. Already-owned receipts are ignored.

A saved fresh confirmed receipt already waiting for proof may resume across
reload when that subsequent exact roster arrives. This resumes explicit saved
work; unrelated initial/offline roster members remain silent. No receipt ID,
confirmation or native activation endpoint is fabricated by this module. The
existing producer needs a reviewed stable receipt adapter before using this
optional path.

## Exact readiness and owner-supplied resources

```js
arrivals.switchGeneration(sceneGeneration, visibleAccountCodes);
const command = arrivals.next({
  availableMovers: actualRemainingGlobalMoverBudget,
  readiness: candidate => ({
    source: {confirmed:true, account:candidate.account,
      definition:candidate.definition, instanceId:candidate.instanceId,
      revision:candidate.proofRevision},
    model: {ready:true, verified:true, definition:candidate.definition, modelKey},
    walk: {ready:true, verified:true, definition:candidate.definition, modelKey,
      id: verifiedWalkBindingId},
    door: {ready:true, verified:true, id: actualDoorId},
    path: {ready:true, verified:true, id: collisionCheckedPathId},
  }),
  reserveActor: (candidate, resources) => ({actorKey, id: sourceSuppliedSlotId}),
});
```

These readiness values are a contract, not a way to invent verification. The
primary adapter must return actual loaded model/native walk receipts for the
exact definition/rig and current authoritative roster, actual scene-door
evidence and a collision-checked route. Missing proof, hidden accounts, wrong
characters/rigs, unsupported walk clips, missing door/path or unavailable actor
slots leave explicit waiting reasons. Models and doors are never selected here.
The callback is synchronous/status-only: start lazy asset work in the owning
loader, return not-ready while pending, and never claim an unresolved promise is
a loaded model. No readiness callback runs for an unproved/hidden account.

`reserveActor` is optional. An existing source-supplied `resources.slot` may also
provide `{actorKey,id}`. A reservation callback must atomically reserve or return
false; it owns any cleanup if its own operation fails. Without a pre-reserved
actor, the owner supplies the actual actorKey in acknowledgement. No arbitrary
coordinate or actor is synthesized. Selected slot/path/model IDs are command
receipts, not serialized Three.js objects or navigation positions.

`enter-arrival` commands include token, generation, account/base/instance,
optional actor/slot IDs, source/receipt/revision and exact resource IDs. At most
one entrance is reserved/in flight globally, even if the caller supplies two
mover slots. The caller still enforces its existing total max-two-mover and
swept-collision policy across ordinary patrons and arrivals.

## Acknowledgement and lifecycle

```js
// Only after the exact actor/route is actually accepted:
arrivals.acknowledge(command.token, {accepted:true, actorKey});
// On a rejected reservation, clean any provisional owner resources first:
arrivals.acknowledge(command.token, {accepted:false});
// Only when the actual arrival reaches its goal:
arrivals.complete(command.token, {account, definition, instanceId, actorKey});
```

Reservation is not completion. Completion before acknowledgement, duplicate
completion, changed actor identity and old-generation tokens are rejected.
Known owned identity survives complete/cancel/expiry, so a status replay never
creates another activation. Finishing does not remove the now-owned scene actor
or release its permanent placement; the scene owner handles that transition.

Changing scene generation or visible account scope cancels an active entrance.
Reservation timeout(default10s), stale arrival(default10min) or later loss of
exact roster proof also produces `cancel-arrival`. The command repeats until
the owner actually stops/disposes/releases the provisional actor and confirms:

```js
arrivals.cancel(command.token, {released:true});
```

No new arrival can consume a mover while cleanup is outstanding. Cancellation
commands are returned even with zero mover budget. Generation/scope/timeout
cleanup normally retries after release when source is still fresh. Explicit
owner cancellation may request `retry:true`; `terminal:true` prevents retry.
Expired arrivals remain expired. The owner must cancel late model/route work by
token and never attach an old async result after its generation has changed.

## Bounded queues, persistence and migration

Defaults:32 accounts,1024 known instance identities/account,256 arrival ledger
entries,16 pending slots,128 receipt records, and a bounded observation batch of
maxAccounts+maxReceipts. Deferred arrivals remain in the bounded ledger, with
explicit pending-capacity/readiness reasons. A later ready arrival can proceed
past an older unsupported one; ordinary existing patrons are not inserted into
this queue. Only terminal ledger rows are pruned when capacity is needed, while
the known identity/baseline remains to deduplicate them permanently.

If all ledger capacity is occupied by unfinished work, a new account frame is
returned as deferred **without consuming its new identities or revision**.
The owner can retry its already-held confirmed frame after capacity frees;
this never requests another game snapshot. Account/known/receipt/batch caps also
report explicit deferral/rejection reasons. The controller cannot retain
unlimited upstream frames, so the existing feed owner must retain/retry a
capacity-deferred observation if that work should remain queued.

`inspect()` returns entries/receipts, active token, blocking/readiness reasons
and persistence/restore errors without changing time/state. `observe`/`next`/
`complete` evaluate injected time. `exportLedger()` returns a detached version1
object containing only bounded account/revision/owned identity and arrival/
receipt disposition data. No entire profile, credentials, native envelopes,
models, route geometry or raw logs are stored. This exported ledger is ready
for a future reviewed private-preferences/server migration hook; none is added
here.

Optional storage is injected; the module never accesses browser storage on its
own. String storage has a4MiB budget. Quota/read/write failures are explicit;
in-memory work continues but must not be described as durably saved. Invalid
restored ledgers are rejected and the next roster silently baselines. Saved
unfinished entries resume in waiting state with no actor/token/resource claims
until fresh exact roster proof arrives. Generations and live model/slot claims
are not trusted across reload. Use one controller per scene; multi-client/server
global execution coordination is outside this local cosmetic ledger.

## Focused verification and remaining integration

```sh
node --test tests/cantina-activation-arrivals.test.js
```

20 deterministic tests pass. They cover silent baselines, exact ownership,
fresh additions, optional receipt proof/reload, account/generation isolation,
native resource gates, global sequencing, ready-behind-unsupported behavior,
capacity retry, terminal pruning, upgrades/loans/shards/previews, stale work,
cleanup acknowledgement and malformed/unavailable persistence. All clocks,
storage, resource receipts and navigation IDs are fixtures. There is no rendered
walking-scene claim from these tests.

Primary integration still needs: authoritative full-profile producer adapter;
existing private preference wiring; actual door/source placement evidence;
exact lazy native model/walk adapter; collision/reservation/mover-budget bridge;
token-safe scene lifecycle; and a real local scene check showing the correct
freshly owned character entering once without displacing unrelated account
representatives or replaying initial inventory.
