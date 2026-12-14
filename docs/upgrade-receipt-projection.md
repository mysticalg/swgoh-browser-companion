# Gear receipt projection contract

`helper/upgrade_receipt_projection.py` exposes the pure function
`project(plan: upgrade_batch.GearBatch, initial, profile, response, diagnostic=None)`.
It returns independent `(new_initial, new_profile)` copies or `None`. The optional
diagnostic dictionary receives a static `reason` code on rejection; it receives
no native bytes, account or unit identities. No input plan/profile/initial/response
is modified. A successful call clears an old diagnostic reason.

Both single-entry plans (`prepare(min_entries=1)`, as opted into by the owner)
and ordinary multi-entry plans are supported, through the existing six-entry
maximum. The default two-entry planning policy is unchanged by this module.

## Owner integration boundary

Supply the exact **pre-RPC** held raw snapshot and compact profile, copied before
the owning Session can be changed by an RPC/fake transport. The pure helper
checks the GearBatch source stamp, native account/ally code/level, complete
currency quantities and bonuses, original unit, and all original equipment and
material quantities. It also checks the request kind, source instance, exact
slot payload or distinct recipe IDs, action count and gross affordability.
Only the existing pure `_stamp`, `_account` and final `verify` helpers are used;
the batch runner and any account read are not called.

The owner still owns request-token sequencing, replay protection, queue exclusion,
bounded sequential burst size, cancellation, publication, rollback of unconfirmed
settlement, and **final authoritative reconciliation**. A receipt projection is
not a new authoritative account snapshot. Do not infer quest counters, completed
missions, unlocks, GP or other derived progress from it. Existing progress/export
flags and snapshot revisions are copied unchanged.

The normal compact native profile has currencies and roster summaries. Only
currency quantity changes there; raw material/equipment quantities and confirmed
slots change in `initial[5]`. Profile roster fields (gear tier, skills, mods, etc.)
do not change for these two operations. Enriched `inventoryItems` caches are an
explicit fallback, because retaining their old item counts would be misleading.

## Native source field receipts

Recovered original definitions are under
`C:/Users/drhoo/Documents/Codex/2026-12-04/pleas/work/analysis/signatures/DiffableCs/ProtoOutput/Protos`.
These are schema receipts, not evidence that a particular live action succeeded.

| Original type | Relevant fields |
| --- | --- |
| `CraftItemResponse`, `SlotEquipmentResponse` | **Singular** `InventoryDelta InventoryDelta`, field 1 |
| `InventoryDelta` | singular credit 1, debit 2; reason detail 4 and reason code 6 are metadata |
| `InventoryDeltaSegment` | repeated currency 1, unit 2, material 4, equipment 13; source item type 18 is metadata |
| `Inventory` (held initial field 5) | units 1, materials 5, currencies 9, equipment 10 |
| `CurrencyItem` | currency 1 (original default GRIND/1), quantity 2, bonus quantity 3 |
| `CraftingMaterial`, `Equipment` | ID 1, quantity 2, bonus quantity 3 |
| `Unit` | owned instance ID 1, definition 2, equipment slots 18 |
| `EquipmentSlot` | equipment ID 1, slot 2 (original default slot 0) |

The decoded protocol stores **every** tag in a Python list; that does not make
the original response field repeated. Both native declarations explicitly use
`public InventoryDelta InventoryDelta`, without `List<InventoryDelta>`. Duplicate
outer field-1 messages therefore reject, including split credit/debit messages
and a duplicated full delta. Singular credit/debit segments also reject duplicate
occurrences. Legitimate repeated resource rows **within** the segments are added
and must exactly equal the complete planned totals. No last-row-wins behavior.

Original file SHA-256 receipts:

| File | SHA-256 |
| --- | --- |
| `CraftItemResponse.cs` | `4AAF4724349EA40BDBC116B80DA81E2294EF7F911789BFABE81FAA6BF212F401` |
| `SlotEquipmentResponse.cs` | `3DB788A9F20083BFC535B8C48CD3A2F5A63F0B00BA169FB21E5833868FFB9B03` |
| `InventoryDelta.cs` | `F79CEA09F804035ED49A9C146F2618F00B61E57AE54BA85EAC3F5196959AA46F` |
| `InventoryDeltaSegment.cs` | `B1FAB22533936FFB48DB79C10A7F9892054C89083CE53BCF78201551A20C144C` |
| `Inventory.cs` | `8B730A17E01CE672A81F9E9F0FACADD1A444EA9EF0984DCCB64077EB5C541C80` |
| `CurrencyItem.cs` | `DF8F82AEA48ABAFEE83DD3FC91E0B1AD67B532A2783C05A645C1CD1D45FC4E82` |
| `CraftingMaterial.cs` | `39D5EBF901EA4853A11D0193847BAD569D639F5EDA45DA69F44213D80536DF75` |
| `Equipment.cs` | `C0B06981CD85A76C47D201F9FF8B6E31BF2AA04C5AFED9A526B47B124F8F33EF` |
| `EquipmentSlot.cs` | `680C95ED91C097A4D1D6DBCB4179530F6DC8524DAEE6410947D8B25B64EF9B29` |
| `Unit.cs` | `3FA7922529E0F17C90DCFC972D9D7D3EFCC9B4B0E1E5E70B4654733D52ACA5EE` |

## Accepted effects and fallback

Craft must explicitly credit exactly all planned equipment outputs (13), debit
exactly the planned materials (4), equipment ingredients (13), and GRIND credits
(1). Equipment outputs may introduce a new inventory row. SlotEquipment must
explicitly debit exactly the planned equipment and credit exactly one same-owned
unit echo. Every requested slot must appear with the requested item. Already held
slots may also appear unchanged. A sparse echo is merged into the full original
unit; it never replaces it. Echoed unrelated fields must match their original
wire type/value exactly. Changed stats/skills/mods/tier/definition, an extra unit,
unrequested slots or missing requested slots require a fresh read.

Unrelated currency or material credits, extra rewards, partial effects, unknown
fields (even unknown zero fields), nonzero bonus amounts, duplicate scalar fields,
duplicate baseline identities, invalid quantities/wire types, overdraw and a
receipt larger than 1 MiB reject. Known native scalar no-op defaults at segment
25/27/28/29/34/35/37 = 0 and 32 = empty text may be present; nondefault values
reject. Reason fields 4/6 and source item type 18 never participate in totals.

Quantity rewrites preserve all other original wire tokens, including unknown
fixed-width fields in the unit or inventory. Untouched units and native quest,
mission and unlock payloads remain byte-identical.

## Validation

`python -m unittest discover -s tests -p test_upgrade_receipt_projection.py -v`

The 28 tests prepare real `GearBatch` values from synthetic native snapshots,
including the owner's single-entry opt-in, and cover full/sparse unit echoes,
exact aggregation, successive settled baselines, replay/stale/account rejection,
all resource mismatch classes, unknown/bonus effects, duplicate fields, malformed
wire data and retained original fixed-width bytes. No Session or real accounts
are used. A successful and failed projection are also run with filesystem,
socket, wall-clock and UUID access disabled. No live savings are claimed by this
sidecar; owner integration and final-read behavior remain separate validation.
