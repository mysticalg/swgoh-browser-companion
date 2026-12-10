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
