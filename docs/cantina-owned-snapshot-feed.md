# Confirmed owned-roster producer for Cantina arrivals

`cantina-owned-snapshot-feed.js` projects the existing authenticated helper
`swgoh:resource-status` event. It adds no polling, game requests, timers,
session/account changes or persistence. It does **not** detect an activation,
create an activation receipt, load a model or select an entrance.

The primary source is already present: `protocol.Session.account()` reads native
Inventory.Unit fields 1 and 2 into `instanceId` and `definitionId`, alongside the
base `definition`. `roster_identity.attach()` can recover those fields for older
in-memory profiles from that **same account's held native inventory**, without
another request. Neither log wording, shards nor portrait names provide IDs.

## Producer contract

```js
const feed = createCantinaOwnedSnapshotFeed({
  catalogue, // Already loaded original {units:{BASE:{type:1|2}}} catalogue.
  eventTarget: window,
  onGap(gap) { arrivalAdapter.breakContinuity(gap); },
  onFrame(frame) { arrivalAdapter.observe(frame); },
});
// Optional first delivery from the owner's already-held latest status:
feed.update(latestResourceStatusDetail);
// A capacity-deferred consumer can retry without a new game read:
const held = feed.getLatest(exactAccountCode);
// On application teardown:
feed.destroy();
```

The two `arrivalAdapter` methods are examples of an **owner integration**, not
existing controller method names. Adapt the separately delivered arrival
controller's actual interface. The producer is not mounted in the live app yet;
do not mount it until its consumer handles the baseline/gap semantics below.

Every frame is an immutable, allowlisted object:

```js
{
  source: 'confirmed-snapshot', confirmed: true,
  profile: {
    allyCode, snapshotRevision, syncedAt, // Original seconds, never "now".
    rosterComplete: true, rosterCount,
    roster: [{instanceId, definition, definitionId?, type: 1|2, stars}],
  },
  continuity: {
    baseline: true|false,
    kind: 'baseline'|'rebaseline'|'continuous', generation, reason,
  },
  provenance: {
    source: 'native-owned-inventory',
    revisionField: 'snapshotRevision'|'balanceRevision',
  },
}
```

This trust label is appropriate **only** when the owner supplies the existing
authenticated helper's status and original catalogue. The producer cannot make
arbitrary caller data authoritative. Personal display names, auth/session
envelopes, wallet balances, shard totals and optimistic operation rows are not
copied. Account identifiers remain private application data; they must not be
written to public assets, reports or unauthenticated endpoints.

## Baselines, gaps and source revisions

The first complete roster for each saved account is a silent baseline. Each
subsequent complete new native observation may be continuous. **The consumer
must silently replace its comparison baseline when
`frame.continuity.baseline === true`.** It must not diff additions against the
pre-gap baseline. This prevents an offline unlock, incomplete inventory or a
reload from making old inventory look like a fresh activation. Explicit native
activation receipts, if supplied separately, retain their own proof/lifecycle.

An incomplete, foreign, malformed, absent or ambiguous current roster emits one
`onGap({allyCode,reason,generation,lastRevision})` per changed gap reason. The
next valid, newer complete observation is explicitly `rebaseline`. An old
pre-gap complete revision cannot clear a gap; nor can a complete copy older
than a timestamped partial observation. An account removed from saved accounts is
forgotten by this producer; the consumer's durable activation ledger must
retain permanent deduplication. Visible account selection does not alter the
producer's all-saved-account scope.

The resource publisher intentionally retains older foreground quest fields.
For the **same complete roster** a valid `balanceRevision` with
`balanceSyncedAt >= syncedAt` takes precedence over `snapshotRevision`. The
source field is recorded. No new revision or observation time is fabricated.
Cached inspection responses (`inspectionCached`) cannot establish a fresh
arrival boundary; normal cached **account-balance** observations remain valid
baseline input, using their original revision/time.

Older responses, older partial observations and retained revision replay do
not disrupt valid continuity. The current producer's UUID-epoch:counter
revisions can be ordered within one Session epoch even within the same second.
Different epochs are not guessed to be ordered. Same-time observations with
different inventories and incomparable epochs break continuity. Reusing a
revision with different identities or rebinding an instance to another base is
also an explicit gap.

Only complete, uniquely identified rosters with known original character/ship
types and actual positive current rarity (1–7) are accepted. Current rarity is
copied from native Unit field 8, never synthesized from a full-definition suffix.
Duplicate bases/instances, missing IDs, mismatched full IDs,
loaned/preview/NPC/unowned rows and unknown native types invalidate the whole
observation rather than manufacturing a false absence. An empty roster needs
explicit `rosterComplete:true`. Ships remain in the complete inventory; only
the arrival consumer's verified type-1 character logic may create patrons.

## Bounded lifetime and delivery

At most 64 saved accounts, 2048 units/account and 64 recent revision IDs/account
are retained. Only one latest immutable frame is held for each account.
Permanent activation deduplication and server-side persistence belong to the
arrival ledger, not browser local storage. Missing status breaks continuity;
repeated invalid samples do not grow queues. `destroy()` removes the one
existing-feed listener and clears held state; repeat destruction is harmless.

Callbacks are synchronous. They should enqueue/adapt data without throwing or
starting a new polling loop. If the consumer reports capacity deferral, retain
or retry `getLatest(account)` according to that consumer's documented contract;
do not fetch another account snapshot solely for the animation. Native model,
exact rig, route, entrance, reservations and presentation scope remain separate
scene-owner responsibilities. This producer alone does not prove a walk-in.

Validation: `node --test tests/cantina-owned-snapshot-feed.test.js` covers 15
deterministic baseline, identity, revision/order, partial/reload, source choice,
account isolation, event lifecycle and bounded-input cases. A private cached
eight-account status can additionally be projected read-only without copying it
into committed fixtures or printing account identities.
