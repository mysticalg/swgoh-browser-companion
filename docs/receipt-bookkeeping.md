# Smart Complete resource bookkeeping

Full `GetInitialData` is not a selective inventory API: native `InitialDataRequest`
only exposes `app_start`. Do not invent inventory/quest filter flags. Existing
event/arena/map read endpoints remain narrow calls for their own state.

Changes:

- Unchanged account snapshots and their expensive quest/Legend previews are reused
  in the same job. Writes, failed/uncertain writes, another job, manual Refresh,
  or five minutes of unchanged data require a new read. Read-only game definitions,
  configuration, profiles, events and map lookups do not invalidate inventory.
- Ordinary shipment gear/material purchases with exact native credit/debit receipts
  keep a private running wallet and item count. Reconcile at ten purchases, before
  returning, or immediately on an omitted/complex receipt. Needs and currency
  limits use the running counts; stale offers are never purchased twice. Unknown
  store bundles remain on the immediate-verification path.
- Uncapped farming SIMs can use exact native SIM-ticket debits, currency/material/
  equipment credits and energy bonuses. Mission energy is conservatively tracked
  using the known cost, count and returned bonus. Verify the accumulated wallet,
  drops and energy after ten requests or at the end, and **before** purchasing a
  refill. Unsupported receipt fields, native level changes and capped missions use
  fresh reads; a format change during a pending batch stops after reconciliation.
  Objective material farming shares this bookkeeping across node changes:
  projected gear/material counts feed the next resource plan, and one final
  verification happens before the planner returns to upgrades or quest battles.
  Only known resource fields are projected; cancellation discards the private
  projection and the next job starts from a fresh snapshot.
- Native `SagaRpc.ClaimQuestsAndHeadlines` accepts repeated challenge and headline
  IDs. Up to fifty currently ready, ungated claims share one request and one flag
  verification. Combined rewards are logged once. Newly unlocked rewards are
  planned from the resulting snapshot. Legacy `ClaimChallenge` is singular.
- Completed challenge dailies do not request the event catalogue.

No quest counter, event star rating, unit upgrade, paid entitlement or unknown
inventory type is invented from an estimated receipt. Those paths retain the
server checks needed by the next decision. Cancellations still interrupt at
request boundaries; uncertain writes are never automatically replayed.

Regression evidence (fixtures, not a live account benchmark): ten shipment buys
use one post-purchase snapshot instead of ten; three farming SIM requests use one
post-SIM snapshot instead of three; twelve ready native Saga quests use one claim
request and one post-claim snapshot instead of twelve of each. Missing receipts,
unexpected crystal costs, missing drops, changed quests and cancellation are
covered separately. Real gains depend on which receipt formats the live server
returns. No blanket claim that every mutation avoids a refresh.

Live check on Wonky Greaseburger, 2026-12-10: two one-SIM requests on Dark Side
1-A used one starting snapshot and one final verification, with no intervening
snapshot. The final wallet, received gear/training materials and 12-energy debit
matched; crystals stayed at 1,835 (zero spent). Initial conservative fallbacks
identified native reason metadata and explicitly zero-valued pass/stamina fields;
these are now accepted, while active unknown fields still require a snapshot.
The ten-purchase and combined-Saga-claim reductions remain fixture-verified,
not a claim of a live full Smart Complete benchmark.
