# Shipment purchase quest conditions

`questshipments` handles native root and child objectives with exact
`STORE_SHIPMENTS_PVE` navigation and wording such as "Buy 4 Shipments" or
"Purchase 100 items from Featured Shipment". The low-level daily
"Purchase 3 store Shipments" is included using native daily metadata; a ready
daily never triggers an extra purchase. It excludes claimed, ready,
shard-locked, blocked and Episode Pass objectives.

Smart Complete runs the condition after ready quest work when automatic
resource purchases are enabled. Complete all quests includes it only when
Buy materials / scavenger is selected, using the remaining shared credit
allowance. Farming and character upgrades can remain disabled. Smart Complete
preserves the existing mod-quest credit reserve.

Only current PVE shipment-table offers accepted by the existing native daily
credit-shipment filter are considered: credits, exact displayed cost, active
and available, at most 10,000 credits per offer. The cheapest offer is selected
for this purchase-count objective. Other stores, crystal offers and expensive
offers are not substitutes. This is separate from material-specific relic
purchase economics.

Each offer is bought once, through the existing verified buyer. Its cost and
inventory are checked, followed by the saved quest counter. A stalled counter
pauses that quest state for the session. An uncertain purchase is never retried.
The run stops at its credit allowance, purchase count, quest target or exhausted
current offers. Missing offers require a later store rotation; the handler does
not refresh the store or spend crystals.

The buyer reuses the current starting snapshot and defers expensive profile
enrichment until the enclosing quest run completes. A native post-purchase
snapshot remains necessary for cost, inventory and quest-counter verification.
Actual purchase receipts feed the existing reward log.

Eleven handler/integration checks and the Smart Complete checks pass,
including native root/child conditions, cheapest-first selection, premium/store
exclusion, credit/count limits, stalled counters, uncertain replies, disabled
purchases, mod credit reserves and shared quest credit accounting. Commerce,
shipment watcher and reload checks also pass. These are constructed tests;
no live purchase-counter increase is claimed before a bounded account test.
