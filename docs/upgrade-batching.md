# Native grouped gear upgrades

The reviewed live380 backend and the current working `upgrades.py`, `traincraft.py`, and `protocol.py` are byte-identical. This is new functionality, rather than an already-written optimization awaiting deployment. Existing `owned_slot_batch` can equip several pieces, but is opt-in and is not enabled by the normal Smart upgrade call. Native receipt diagnostics do not eliminate the full read after each mutation.

## Original protocol evidence

The installed signatures expose `SlotEquipmentRequest.unit_id` (field 1) and repeated `EquipmentSlot` (field 2), plus `CraftItemRequest.recipe_id` (repeated field 1). `CraftingService.CraftRecipes(IEnumerable<RecipeDO>)` and `UnitService.SlotEquipment(...List<EquipmentSlotDO>...)` agree with those shapes. TierUp remains a separate dependent request. Exact source file hashes are pinned in `work/upgrade-batching/source-proof.json`.

No single native endpoint named Upgrade All is established here. Duplicate recipe-ID semantics and nested recipe execution order are also not established. Groups therefore contain at most six distinct, independently ready recipes, or six eligible owned equipment slots for one already-selected unit's immediate gear tier. Crafted outputs are not reused within that same group. The new module never sends concurrent spending requests.

Each native group is followed by one full authoritative GetInitialData snapshot. An InventoryDelta can contain partial Unit data; this implementation deliberately does not guess a general delta merge. Verification checks exact touched quantities, credit debit, unchanged crystals and other wallets, owned instance identity, slots, and unchanged level/rarity/tier/skills/relic/mod fields. Unexpected spending in unrelated inventory also stops continuation. Independent positive inventory grants are not attributed to the upgrade.

## Owner integration

Only new files are implemented directly. `work/upgrade-batching/upgrades-integration.patch` is a proposed narrow hook into the shared, already-dirty owner file; it has **not** been applied. Its reviewed source SHA256 is `4c17a1f901dad1db259cba467c9b0524cc907ba1ca145adebab7ec4338554283`. Reconcile owner changes before applying. The integration tests apply this patch in memory when that exact source is present, or exercise the real module once the owner adds `batch_actions`.

The hook preserves the original selected targets, budget, quote order, and native-request meaning of `max_actions`. It adds `batch_actions=True` with `False` as the rollback switch. Slot-action quest requirements explicitly opt out, including their preparatory crafting. Gear-tier goals can group preparation; their dependent TierUp and quest confirmation remain the original snapshot-backed path. Training, stars, relic mutations, purchases, farming selection, refill quotas, and Smart ordering are unchanged. This is an engine improvement for existing Upgrade all/Smart paths; no new UI control is included.

The owner starts with its ordinary successful full snapshot, calls `accept_fresh_baseline`, then plans and executes a group. A Session must remain exclusive to its owning account queue. The module lock protects its own groups, not unrelated callers that bypass it. Snapshot hashes and the chained Session request token reject stale plans; requests remain serial. An in-memory per-Session bounded ledger retains 128 intent results and never raw account profiles. Repeated retained intent IDs do not resend; process restarts require the ordinary fresh snapshot and replan, not replay of old plans.

Malformed snapshots, partial execution, server rejection, cancellation, and transport uncertainty prevent dependent spending. There is no automatic retry. A later owner-confirmed fresh snapshot may establish a new baseline. Cancellation still propagates through the existing job controller. Safe-idle backend loading and any frontend Upgrade all affordance belong to the primary owner; nothing here restarts or deploys the helper.

## Deterministic comparison

One selected unit, one complete tier, six distinct ready recipes, the same 60-credit budget consumption and identical confirmed final state:

| Fixture | Native mutations | Full reads | Total requests | Modeled elapsed |
| --- | ---: | ---: | ---: | ---: |
| Existing path | 13 | 14 | 27 | 47.8 seconds |
| Grouped path | 3 | 4 | 7 | 12.8 seconds |

This uses 1.2 seconds per mutation and 2.3 seconds per full read, within the supplied log's approximate ranges. It is a deterministic transport model, **not a measured live speedup**. No game requests were sent. Exact fixture output is `work/upgrade-batching/benchmark.json`. Nested crafts, repeated recipes, training dependencies, or only one eligible slot produce smaller savings or retain the old path.

Tests cover original wire shapes, shared inventory and future-slot reservation, credits, selected targets, partial and malformed outcomes, stale sequencing, duplicate intents, cancellation, account changes, locking, bounded retention, real upgrade-loop integration, and slot-action quest exclusion. Public source/logs do not contain account names, session tokens, or the original personal log.
