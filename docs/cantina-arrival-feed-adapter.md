# Primary arrival-feed bridge

`cantina-arrival-feed-adapter.js` maps the strict
`cantina-owned-snapshot-feed.js` projection to the isolated
`cantina-activation-arrivals/index.js` evidence reducer. It owns no network,
storage, timers, renderer, motion or navigation. It is not mounted in the live
application yet; a durable owner ledger/outbox and actual room hooks are still
required before calling the walk-in feature complete.

```js
const adapter = createCantinaArrivalFeedAdapter({
  sourceGeneration: ownerDeliveryGeneration,
  presentationSessionId: ownerPresentationSession,
});
const feed = createCantinaOwnedSnapshotFeed({
  catalogue, eventTarget: window,
  onGap: adapter.breakContinuity,
  onFrame: frame => ownerSerializedQueue.enqueue(() =>
    observer.observe(adapter.normalize(frame))),
});
```

The queue and `observer` above are owner integration points, not implemented
global variables. `observer` uses the caller's atomic persistent ledger/outbox;
the bridge must not substitute browser localStorage or optimistic reward logs.

`sourceGeneration` and `presentationSessionId` are explicit **application**
lifecycle identifiers. They are not native activation IDs, timestamps or wire
sequence numbers. Both must match the arrival controller's presentation context.
The adapter assigns each account its own monotonic delivery ordinal. A
rebaseline skips an ordinal, so an incomplete interval cannot be used as
consecutive absence evidence; another account's good interval is unaffected.
Repeating the identical frame returns the same normalized object/ordinal for
transaction retries. Removing/readding an account keeps its ordinal within the
current presentation. At most 64 account delivery records are held; exceeding
that capacity is explicit and requires a fresh presentation with silent
baselines, not discarded known ownership.

## Real ownership facts

The primary's current `protocol.Session.account()` projects actual native
`Inventory.Unit` records, field 1 instance ID, field 2 full/base definition and
field 8 current rarity. Shard materials live in a different inventory collection.
Unlike the older remote checkout inspected during the controller's development,
the current primary already supplies exact `instanceId`/`definitionId`.

The strict producer requires complete, unique, positive-rarity owned records
and excludes previews, loans, NPCs and unowned records. The adapter's
`locked:false` is a **normalized ownership fact derived from that container
membership and positive native rarity**; it is not a claimed wire-schema field.
No native field number for an imaginary lock flag is invented. `stars` is copied
exactly from the source, never from an initial-rarity assumption or definition
suffix. Unknown or missing rarity/identity is rejected. Ships remain in the
complete sample/count but the evidence reducer excludes them from arrivals.

All normalized samples retain the original native observation timestamp and
revision. No current clock is substituted. Initial/restored page input and
post-gap input explicitly baseline silently; they do not become new activation
receipts. A new exact character observed between continuous complete snapshots
is labelled `consecutive-complete-owned-addition`, not a proven native activation
timestamp. The bridge never fabricates `sourceEventId` or activation receipts.

## Imported controller and owner adaptations

The immutable source handoff was commit
`d2d1be2e04d0e67996858fa50ebd2314401b4d5f`, archive SHA256
`d31acb510b45e65374309619cb94ef4334c5a46b556604a00af05d3fde7abaf8`.
All 24 source/fixture/evidence files were imported without overwriting existing
files. Its documentation is named
`docs/cantina-activation-arrivals-runtime.md` here because the original target
name already belongs to an older, separate root prototype.

The primary adds bounded replay witness retention to the imported application
reducer: 64 recent revisions, 256 receipts and 2048 known character identities
per account. Permanent known ownership prevents an evicted receipt/revision from
replaying an old unit as new. Over-capacity samples/history are explicit barriers.
No native model, clip or geometry proof is modified by that application change.

The imported native fixture proof uses **Classic** source room geometry and a
specific exact corrected Mando model/Avatar/native Run and idle. Its tests
independently replay those recorded native skin bounds; they are not a new live
Modern browser test. Modern entrance geometry, shared actor reservations,
capacity/adoption, durable producer state/outbox and primary lifecycle wiring
remain separate owner integration work. Unsupported motion must wait explicitly.

Validation: 15 strict producer, 5 bridge, 18 imported-controller/retention/native
proof and 4 existing roster-feed checks pass (42 total). The private cached
eight-account sample projects 857 exact units (770 characters, 87 ships), first
baseline silent and unchanged replay empty. No game calls are made by any bridge
or unit test.
