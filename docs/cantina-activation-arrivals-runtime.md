# Confirmed activation arrivals — independent parent adapter

Base: `39e342e092c552c84c670ee9d6b2d35d6e768693`.
This package adds a working evidence reducer and arrival lifecycle controller.
It does **not** wire the primary/live feed, choose its routes, or enable another
rig's motion. No existing source files were changed. Manual battles remain paused.

## Import and ownership

```js
import {createArrivalObserver, createActivationArrivals}
  from './cantina-activation-arrivals/index.js';

const arrivals = createActivationArrivals({scene: parentHooks, maxActive: 2});
arrivals.setContext(parentPresentationContext);
const observer = createArrivalObserver({
  definitionFor: exactCatalogueResolver,
  ledger: existingRootLedger, // atomic state + outbox transaction, per account
  notify: () => wakeExistingOutboxConsumer(),
});
// In the EXISTING confirmed account-update subscriber only:
const token = arrivals.token; // capture before asynchronous normalization/ledger
await observer.observe(normalizedConfirmedSnapshot);
// Existing outbox consumer: enqueue only current-presentation events with token.
// queue-full => retain outbox item; unavailable => explicit retry after capability.
// accepted/duplicate/outdated-session => root acknowledges by its own policy.
await arrivals.pump(); // existing scene scheduling turn, not a new poll loop
// Existing animation loop: arrivals.update(dt); no second renderer or mixer tick.
// Account/room/privacy/reduced-motion change: setContext(newContext).
// Modal/hidden: setContext({...context, visible:false}); restore true to resume.
// Final unmount: arrivals.dispose().
```

`index.d.ts` is the explicit hook/schema contract. The production parent retains
the persistent confirmed history and outbox, confirmed ownership, admission,
native asset/skin verification, exclusive actor pose ownership, nav, entry geometry,
reservations, scene and idle ticking. The core imports no Three.js, assets, browser
globals, storage, network, timers or account modules. No new store/schema is installed.
The observer's `notify` is only a post-commit wake-up: root must persist state **and
events** atomically inside `ledger.transact(accountId, reducer)`. A crash after commit
must not lose the outbox. Visual playback is intentionally at most once per accepted
instance in a controller; it is not a distributed exactly-once delivery claim.

## Existing source boundary — no invented activation history

Read-only source inspected at the base commit:

* `helper/protocol.py`, `account()`: existing initial inventory field 1 records;
  definition from unit field 2 (base before `:`), current stars from field 8.
  Its compact `roster` omits the original instance ID and explicit locked status.
  This package does **not** guess those wire fields or call that RPC.
* `helper/account_updates.py`: source revision is process epoch + counter;
  `snapshotRevision`, `balanceRevision`, `balanceSyncedAt`, `roster`, `rosterCount`
  and existing status/update propagation are distinct fields. Not every delivery
  proves a fresh complete roster. Balance-only notifications are not activations.
* `helper/cantina_unlock_history.py`: separate root-owned durable observed
  additions, silent baseline, revision dedup, latest-five
  `{definition,observedAt,revision,sequence}`. This SQLite observation `sequence`
  is **not** a game activation ID. The summary alone lacks stable instance and
  consecutive completeness witnesses; it is not accepted as an arrival receipt.
* `assets/roster/catalogue.json` supplies exact definitions and character/ship
  `type` (1/2), **not initial rarity**. `assets/cantina/roster-models.json` supplies
  exact original model capability mapping, **not ownership**. Portraits never do.

Therefore primary must normalize only its existing authoritative complete feed,
preserve a source-backed stable unit instance, and assert completeness/lock semantics
from actual data. If its compact feed cannot supply these facts, do not fill them
with definition-derived instance IDs or `locked:false`: keep arrivals unavailable
until the root adapter has adequate evidence. No live account/feed integration was
performed by this fixture.

### Normalized snapshot v1

`schema:'confirmed-account-roster/v1'`, `confirmed:true` and:

| Field | Meaning/guard |
|---|---|
| `accountId` | Exact stable account key, root's ledger partition; no cross-account merge |
| `scopeKey` | Exactly `account-owned-roster/full/v1`; selected alts/filter/portrait inventories are not full absence evidence |
| `sourceGeneration` | Root's source epoch; changes silently establish baseline |
| `presentationSessionId` | Root's current view lifecycle, new on reload; old outbox visuals cannot replay |
| `revision` | Opaque confirmed roster revision; unchanged revision never activates |
| `sequence` | Root's monotonic per-account **delivery ordinal**, includes partial deliveries; a transport witness, not native event ID |
| `observedAt` | Positive confirmed observation timestamp in a single consistent source time unit; not invented acquisition time |
| `complete/cached/restored/partial` | Require complete true and all others false |
| `expectedCount` | Full source sample count, including any ships/locked rows; must exactly match `units.length` |
| `units[]` | Exact `accountId,definition,instanceId,stars,locked,source:'confirmed-inventory-unit'` |

`definitionFor(definition)` must return that exact base ID, source type, exact
modelKey (or null when unsupported). Optional `initialStars` may only come from a
verified UnitDef; absent, the reducer requires positive current stars, and makes
no claim about initial rarity. Locked zero-star/shard placeholders are ignored;
positive locked/ambiguous rows break continuity. Ships do not arrive. Ordinary
star upgrades are not new units. Duplicate definitions/instances, wrong account,
unknown definitions and missing instance/ownership evidence break continuity.

First baseline per account is silent, even if it contains activation receipts.
Only newly owned exact instances between consecutive complete, fresh same-context
samples produce `consecutive-complete-owned-addition`. This proves an **observed
owned addition during that interval**, not an exact native activation timestamp.
Skipped ordinals, partial/truncated/filtered/cached/restored reads, missing known
characters, instance substitution, generation changes and reload establish barriers;
the next complete inventory is silently unioned into known ownership. Known history
never loses old definitions. Stale sequence/time and replayed revisions cannot emit.
An unchanged revision with identical unordered ownership can advance the ordinal.
Root must not falsely mark a truncated sample complete with a fabricated count.

Alternatively, after a baseline, a root-provided original authoritative activation
receipt can bridge missing delivery continuity. Every field must match:
`producer:'authoritative-unit-activation', confirmed:true, sourceEventId, accountId,
definition, instanceId, confirmedRevision, sourceGeneration, presentationSessionId,
observedAt`. Timestamp must lie within current observation interval; owned unit
must actually exist in the current complete sample. This is an injected receipt
schema, **not a claim that the existing compact feed currently emits it**. Message
text, notification labels, history observation sequences and portrait changes are
not accepted proof. `eventKey` is explicitly an application dedup tuple; it is
never passed off as a game event ID. Receipts/revisions/known state remain root-owned.
Root migrations must preserve known ownership or silently baseline, never replay.

## Scene hooks: safe begin/update/end/restore

1. `setContext` carries exact allowed account IDs, source generation/session,
   full scope, room and geometry evidence key, privateAllowed, visible, reducedMotion.
   Semantic change cancels transit and releases only this controller's arrivals/
   resident handles. It never evicts unrelated actors. Old async work and enqueue
   tokens cannot attach to a new room/account. Hidden/modal freezes current sessions.
2. `resolveCapability` returns exact definition/model + modelSHA/AvatarSHA/evidence
   key, `originalRigVerified`, `idleVerified`, and verified native `moveKind`/flag.
   Unknown/proxy/motionless rigs wait as unavailable; never translate a mannequin.
   Reduced motion permits a verified original idle even without move capability;
   root must still return `available:true`, `moveVerified:false` for that case.
3. `reserveArrival` must atomically reserve real safe entry, reachable route AND
   assigned destination, against actual floor/furniture/other actors using the full
   original body/held-prop swept footprint and scheduled transition poses. It returns
   `fullSweepReserved:true`, matching geometry evidence key, validity/release methods.
   Reduced-motion mode reserves its safe destination; entry/route are unused then.
   Null means waiting-route; retry is explicit, not a background search loop.
4. `loadActor` takes AbortSignal and returns exact account/base/instance/model/Avatar
   identity. Late loads are disposed; late reservations released. It must not attach
   actors before the safe `startAt` (avoids visible rest pose). Parent admission races
   are checked again after async loading. Parent must make final admission atomic.
5. `acquireMotion` obtains one exclusive, evidence-matched motion/pose lease. Stop
   walking/fidgets first, restore the reference rig as required by its verifier, and
   use one mixer/updater per rig. `startAt` applies entry placement/native action.
   `advance(dt,reservation)` checks geometry **before** applying nav displacement,
   updates original native action once, and reports moving/arrived/blocked + safe.
   `settle` finishes verified exit/idle transition before reporting idle. Unsafe,
   lost-reservation, wrong identity, timeout or thrown-hook failures clean up.
6. `adoptResident` is synchronous/atomic and checks `isCurrent()`. Transfer actor,
   motion session and destination lease to the existing account actor system.
   Release transit-only reservations while retaining occupied destination. Return
   an idempotent `release(reason)` handle; root ticks resident idle once thereafter,
   including hidden/privacy policy. Controller does not tick residents a second time.
7. `restore/release/disposeOwned/releaseAll` must be idempotent, release only owned
   actions/listeners/actor skeletons/reservations, restore prior root actor mode if
   borrowing an existing actor, and never dispose shared geometry/materials/textures.
   A newly loaded arrival can instead be removed on abort. Reentry requires a new
   genuine activation, not replay of a cancelled event. Root rescheduling existing
   residents after room switch is separate from activation presentation.

Capacity is at most two in-flight arrivals, default one, and 64 pending by default.
Queue-full returns control to the existing outbox; no ownership or full Roster Room
cap is imposed. Unsupported arrivals remain pending for explicit retry/cancel.
Event-key AND exact account/base/instance dedup guard overlap across different proofs.
`pump`/`update` are externally driven; dt is capped (.1s default), travel+settle has
a bounded timeout (120s default). There is no perpetual worker, mixer or polling loop.

## Actual isolated native/room proof

`work/cantina-activation-arrivals/fixture.*` is a **fixture parent implementation**,
not production scene integration. It uses no real account state. A deterministic
full historical snapshot silently baselines Vader; a consecutive complete snapshot
adds one positive-star exact THEMANDALORIAN instance. The historical actor is not
spawned by arrivals. Replayed revision produces no additional actor.

Immutable native dependency is `0a297d65c7a3d3af3b380189457394545c486625`'s
`assets/cantina/mandalorian-locomotion/{player,rig,manifest,clips,model}`. No duplicates:

* THEMANDALORIAN → mandalorian → `unit.char_mandalorian_pre` (no Beskar/KelDor/portrait).
* Corrected original-skin model SHA256:
  `9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20`.
  Old rebaked `53912c…` is not used. Loaded original skin/inverse-bind/rest fingerprints
  are verified by the immutable player; fixture also checks exact bytes.
* Original Avatar tree:
  `be0263ba487c47458b5a97d3fd9014c85efd6a75093033126a0a963941a7f5f3`.
* Native Run: `b1694addbf083ad1d9f69b3bac3aee02b931fc950d05b8766fa1caa491ce385e`,
  full cycle 0.6666679382324219s; home idle and transition SHA pins remain in manifest.
  Source is in-place; external nav speed is APP-authored **1.2 × outerScale stage
  units/s**, not a recovered native speed/no-slip guarantee. Cadence is unchanged.
* Existing exit is a .25s **local pre-IK bridge**, entered at run phase zero, then
  original home idle. It is not an original native enter/social/arrival FSM.
  Enter bridges are loaded by the existing player but prohibited by fixture session.
* Retained source toe extent −17.292mm nominal, intentional run flight; no floor
  correction, pose modification, hidden prop, new IK, height or relaxed-walk claim.
  Shared relaxed walk remains unavailable under immutable `39e342e` findings.

Room is original `assets/cantina/cantina.glb` SHA256
`9cc5d81e374259c91515401bceb1407b7a2fb34bb5febea4d5206ba9e559f422`.
Fixture applies existing Classic centering/floor recipe and .72 room scale. Actor
uniform outerScale **2.0683816992742186** = source donor actor-root scale
2.7529764 × .72 / existing model normalization .95830633036. This fixture-only
Classic alignment is NOT a universal Modern scale; it never alters source body/skin.
Parent must use its coherent actual stage mapping and scale all clearances consistently.

Real source door mesh `kad_walldoor_03e_mesh` derives entrance tangent/normal. The
APP-authored safe **inner threshold**, 2.5 stage units inward and −2 lateral from
the frame center, leads sideways 1.5 stage units to a safe entrance-area hangout spot.
The closed source door is not animated/opened, no off-floor traversal is invented,
and this does not prove a route to the central board. Original floor 140 triangles,
classified furniture/walls/NPC solids 25,543 triangles, original weapons/cape retained.

`motion-bounds.json` independently samples all six original skin/prop parts at 240Hz
plus source times/endpoints: Run171, exit61, idle2454 samples. Full per-part Run sweep
is reserved in transit; full Run/exit/idle sweep at destination. Geometry checks use
oriented swept boxes against actual solid triangles, original projected foot-support
area against source floor samples (.15 stage grid) and occupancy reservations. This
is a conservative bounded fixture proof, not continuous mesh/collision engine parity.
The old player receives a sublease under this constrained scheduled-phase reservation,
not a dishonest promise that every possible idle/enter occurs anywhere on the route.
Do not copy that sublease into unrestricted action scheduling.

Existing navigation helper is used only for optional proposals; exact native sweeps
are final acceptance. Root production reservations/route reachability must be recomputed
for its actual room/actors. The fixture rejects duplicate route occupancy. Same fixed
APP-authored camera shows entry, three distinct deforming Run frames, exit and idle:

* `00-baseline.png`, `01-entrance.png`, `02-run-a.png`, `03-run-b.png`, `04-run-c.png`,
  `05-transition.png`, `06-idle.png` in `work/cantina-activation-arrivals/`.
* `browser-evidence.json`: exact native times, actual skinned body/prop world bounds,
  root positions, room matrix, clearance rejection counts, local GET inventory,
  replay=one resident and zero errors; teardown=zero actor/inner/outer leases.
* Independent `readRig` inverse-bind/original-weight replay at browser times matches
  full browser skin bounds within 0.00002 stage units, and at least five
  distinct deformations. Source foot overlap is preserved rather than tolerance-fit.

## Reproduction and coverage

Serial, local, low-thread commands from checkout root:

```powershell
node tools/cantina_activation_arrivals_bounds.mjs
node tools/cantina_activation_arrivals_room_check.mjs
node tools/cantina_activation_arrivals_browser.mjs
node --test --test-concurrency=1 tests/cantina-activation-arrivals*.test.js
git diff --check
```

The browser tool owns one headless Chrome and an ephemeral loopback GET-only server;
both close in `finally`. Only fixture/immutable local static assets are served,
nonlocal/non-GET browser requests are denied. No helper, account or game calls occur.
No root build/deployment. Sixteen focused tests cover source envelope/ownership,
baseline/order/reload/migration/scope/stale/incomplete/dedup, ledger/outbox ordering,
max-two scheduling, exact identities, late loads/reservations/admission races,
privacy/modal/reduced motion, cancellation, occupancy, native deformation and cleanup.

Enabled here: generic injected arrival lifecycle + demonstrated exact Mando Run/idle
arrival. Not enabled: live feed wiring, all-roster native walking, relaxed Mando walk,
door-opening native animation, production board routing, a new ownership inference,
shared generic retargeting or source-native arrival AI. Primary supplies the narrow
typed hooks and authoritative normalized feed to turn this into live behavior.
