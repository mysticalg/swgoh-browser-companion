# Upgrade verification and actionable failures

The owned-resource upgrade runner compares its quote with the existing fresh
post-action account snapshot. Unit level/XP, stars, relic/gear tier, equipped
slots, crafted output, item consumption, credits and crystals remain checked.
A mismatch stops the batch without repeating the mutation.

Failures now identify the unit and upgrade kind and emit separate warning rows
for the exact differences. For example, a credit failure reports the quoted
debit and observed debit. These details are also included in the result's
`mismatches` list, and the failed receipt is published before stopping, so it
remains visible to callers that subscribe to progress. Verified upgrades use
the success log color.

Native diagnostic receipts use the original response schema: `TrainUnitResponse`
has `inventory_delta` at field 24, whereas `PromoteUnitResponse`,
`PromoteRelicResponse`, `SlotEquipmentResponse` and `TierUpUnitResponse` use field
1. `InventoryDelta.debit` is field 2; its segment contains currency at field 1,
materials at field 4 and equipment at field 13. The diagnostic parser now uses
the correct field for training and includes equipment debits. It does not use
an apparently matching receipt to override a snapshot mismatch.

Source: the installed 0.41.1 native `ProtoOutput/Protos` response definitions,
recovered in the workspace's `work/analysis/signatures/DiffableCs` tree. Tests
cover native field selection, capped level-85 training, real level/XP/cost
mismatches, publishing a failed receipt and stopping after a single request.

This change improves diagnosis; it does not establish a cause for an older
generic warning whose detailed receipt was not retained. Successful live
upgrades in a later run do not prove that every upgrade path is correct.

## Rejected training candidates

Code 32 is RECORDNOTFOUND; it does not establish which record was missing.
Errors now name the unit, upgrade kind and target. Generic group-training
lessons may exclude a rejected unit and replan only after a fresh snapshot
confirms that the exact unit's XP/level, requested material counts and all
wallet balances are unchanged by the rejected request. Named-unit lessons,
authentication errors, other rejection codes and any unexpected debit still
stop. Three distinct rejected candidates stop the training pass. Already
qualified group members still count toward the objective, and skipped candidates
do not consume the lesson limit. Exclusions last only for the current run.

A live HandoCumriseian test completed Luke level 4 (1→4), Luke level 13
(4→13), then the previously stuck five-characters-at-level-14 lesson (4→5).
All three rewards were claimed; verified gross training cost was 5,439 credits,
zero crystals. The original code 32 did not recur: the refreshed planner selected
Luke for the group lesson. Alternate-candidate recovery is covered by constructed
tests, not claimed as live-proven. No loaned-unit explanation was established.
