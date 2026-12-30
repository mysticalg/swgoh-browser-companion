# Smart Complete account snapshots

Smart Complete starts with a full account read, then maintains a private local
snapshot for the run. Successful supported actions update both the native raw
records (`session._initial`) and the public profile used for subsequent planning.
A final full read reconciles the result: **two GetInitialData requests for a
normal run, regardless of the number of nested account() calls**. Ordinary
manual Refresh remains a full read; this optimization is scoped to Smart
Complete. No intermediate account request is dispatched, including on error.

The multi-account wrapper's identity-checked initial read is consumed as Smart's
one-use starting snapshot. Per-account counters include that read. The outer
selected-account repaint reuses the final snapshot within the same operation
scope, even if another account takes longer than the ordinary cache timeout.
A new manual refresh/job still gets a fresh account read. Thus eight accounts
use sixteen account downloads for the complete batch, not twenty-five.

When selected, daily objectives are the first mutating phase for every account.
Daily cards, training/owned gear actions, shipments, bounded energy SIMs/refills
and supported daily battles run before optional achievement upgrades, campaigns
or material farming. Daily counters are published locally as actions complete.

The helper consumes inventory credits/debits and returned Player/roster records,
plus native envelope updates for challenges, campaign progress, daily action
caps, cooldowns, store offers/shipments and inbox additions/removals. Wire tags
are taken from the recovered native 0.41.1 ProtoOutput declarations. Currency,
material and gear quantities are added/subtracted; returned unit records,
including new unlocks, replace their matching instances. Player level-ups and
XP updates apply directly. Returned energy records take precedence over energy
bonuses and calculated mission costs, preventing double counting. SIM receipts,
calendar/inbox claims, mod changes and supported Galactic War status updates
are applied by the same local adapter. Daily/resource/roster projections are
published during the run with `pendingReconciliation`, without creating
confirmed reward/history entries. The final server snapshot clears that marker.

Native symbolic push names (including `DAILYACTIONCAPSTATUSUPDATE`,
`CAMPAIGNSTATUSUPDATEMESSAGESET` and `STOREDYNAMICUPDATE`) use the same local
handlers as their numeric kinds. State-only Conquest and territory replies,
Era/Coliseum battle results, raid rewards and nested Guild donation receipts
also update the held state. Pure lookup failures preserve account values;
authentication policy and unsupported successful push messages still stop
further account mutations. Energy refills reuse the projection already applied
by the RPC wrapper, preserving quest/cap pushes and applying spending once.

Calendar rewards can also credit loaned Era unit levels. Native
`InventoryDeltaSegment` field38 is repeated signed int32. The recovered
`InventoryDeltaHelper.ProcessLoanedUnitEraLevelIncrease` (RVA0x1884BF0) sums
credit values only when the current Era is active, adds them to `EraStatus`
field5 inside InitialData field84, and clamps only to the Era definition's
maximum. The native `EraStatusDO.AddLoanedUnitEraLevels` (RVA0x1AC1070) has the
same upper clamp and no lower clamp. Missing/inactive Era status and debit38
do not change that level. Packed and unpacked integers are supported; malformed
or overflowing additions stop rather than guessing. Later absolute Era pushes
override the projection, and the final snapshot checks its Era identity/level.

The small `helper/loaned-era-level-catalogue.json` pins the four known Era
definitions' timing and caps from `eraDefinition.json`, native data version
`0.41.1:e3_sd4ruRxmH3SwIiNsItA`, source SHA256
`372119228bad90114e6ec3a10a0013236fe1a6dbc41514871b233de6d7d6c4fd`.
Its timing agrees with the existing activity catalogue. The owning native
binary SHA256 is `be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.
This applies the actual state change without an intermediate account read.

Smart's Era and Coliseum selections also check the current Rogue One loaned
level calendar before optional combat. Its free activation offer requires
level 20, no active copy of that calendar, and an owned Edrio THREE_STAR
definition in ROSTERALL. The store planner now admits that exact positive
owned-definition query. It still excludes unsupported roster queries and
paid offers. Activation returns the native calendar; its first ready reward
is claimed in the same two-snapshot Smart pass. Saved native data verifies
the level gain. Later daily rewards use the same path when ready.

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
Historical store records can contain blank or duplicate IDs. Local merges
preserve unrelated records byte-for-byte and replace only the returned ID.
Missing IDs and conflicting duplicate IDs in incoming updates still stop the
run. Byte-identical repeated replacements are applied once. An unsupported
reply records its precise local-merge reason in `snapshotIssue` and the log.

Smart uses its ordinary single-route SIM requests (still up to twenty SIMs per
request). All available owned gear slots for one character/tier are sent together
in one repeated-field SlotEquipment request, followed by a tier-up when full.
Its optional multi-route native bursts
and grouped gear path require authoritative intermediate snapshots, so Smart
does not enter those paths under this policy. Standalone grouped runners keep
their existing snapshot/ledger guarantees. Existing resource projections are
bypassed inside Smart so SIM rewards are applied only once.

Reconciliation checks identity, currencies, energy (with ordinary regeneration
allowed), inventory quantities, unit progression, quest progress/claimed flags
and refill counts. A mismatch reports an error and returns the fresh server
state. Conquest progress and persistent Grand Arena defenses are also checked.
Accepted defense saves stay provisional until this final server read updates
their results and journal. A lost response is never resent. Cancellation clears the private
projection and forces the next account access to read the server; cancellation
before the final update can therefore use fewer than two reads. A failed final
download is reported and never retried automatically.

Each result includes `snapshotStats` with `remoteSnapshots`, `localUpdates`,
`localReads` and `fallbacks`; an operation-log summary shows the counts too.
These counters measure account downloads, not total RPCs or elapsed time.
`fallbacks` counts unsupported state-adapter outcomes; in Smart these end the
run instead of performing an intermediate download.

`tests/test_smart_two_snapshots.py` also runs the real Smart free-reward/farming
path for a quest claim, bonus energy claim and one hundred SIMs with exactly two
account downloads. It covers multiple farms, level-ups, new units, first-route
quest projections, long planning, direct/forced refresh attempts, unknown claims
and lost responses. It also covers the eight-account wrapper and parent repaint,
failed final downloads, and free-store claims with ambiguous historical records.
No live game mutation is needed for these tests.

Load the changed helper code only when the helper is idle. A running process
continues using its loaded modules until a helper feature reload or restart.

Native Daily challenge records can omit their own expiry. When the account's
InitialData22 reset advances across the held native boundary, Smart now treats
an expiry-free Daily record as renewed only if its exact original ID was type
Daily in the held catalogue and its target is unchanged. Explicit stale
expiries, unknown or new IDs, Episode/character quests, currency, inventory
and owned-unit regressions retain their ordinary checks. The final native
snapshot displays the new day's actual counters; old actions are not replayed.
