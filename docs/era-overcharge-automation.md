# Era rewards and Overcharge automation

Smart Complete claims earned total-Era-level milestones when free rewards or
Era activities are selected. With **Apply upgrades** enabled it also adds
Overcharge stats to released owned Era units and unexpired loaned units.
It runs before battles, after daily work, after owned Coliseum upgrades, and
again when later quest/upgrade stages have created new work.

Existing allocations are retained. The planner uses the game's ordered starred
recommendations (last recommendation has the highest star priority), fills
earlier native tiers first, and respects each stat's tier capacities and costs.
It never removes levels, buys points, buys refills or spends crystals. Each
unit has its own allowance from the account's earned Overcharge total; that
total is not a shared spendable currency wallet.

The obsolete `applied_overcharge_points` wire counters may remain zero after
a successful update. The native `EraTypeUnitStatusDO.Factory` derives spend
from saved stat-group levels and native tier costs. The helper does the same
without changing those received obsolete fields.

Total-level rewards are claimed at each native `RankStart` milestone in order.
The current total, a range end, and the next integer are not interchangeable
with that milestone. `TotalEraLevelRenderData.Factory.Get` picks the first
milestone start above the saved claimed rank; the view submits its
`TargetTotalEraLevel` unchanged.

Native requests:

- `SagaRpc.ClaimTotalEraLevelReward`: reward rank at field 1; inventory delta
  at response field 1.
- `SagaRpc.UpdateOverchargeStatGroups`: base ID at field 1, complete retained
  nonzero group list at field 2. Group ID is field 1 and absolute level is
  field 3. Response field 1 is the native Era status. Owned and loaned units
  are verified against their distinct Era-status collections.

The normal Smart owner applies those receipts locally and uses its final
independent account read to confirm milestone progress and every assignment.
Pending operations are recorded per account before sending. A lost response
is not replayed; saved native state must reconcile it first. Native
acknowledgements can continue within their owning job, and later monotonic
acknowledgements coalesce prior targets. Corrupt history remains intact and
blocks new changes. Existing currencies and materials cannot be debited by
this operation.

Live verification on FlingyFartBanger confirmed owned Moroff's Offense level 1
and loaned Pao's recommended Critical Damage level 1. Their independent
10-point allocations both persisted while the account's earned total remained
10. A subsequent Smart Coliseum run updated nineteen additional eligible
allocations, verified one free participation entry through the existing
client-reported fallback, and finished without error: two full account
snapshots, 21 local updates, no fallbacks in account projection, and zero
crystals spent. This does not claim an authentic turn-by-turn Coliseum win.
