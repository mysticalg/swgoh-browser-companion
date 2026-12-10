# Stored and mailbox mod management

Use **Mods → Sort mods + claim mail**, or select **Sort stored and mailbox mods**
in Smart Complete. The standalone Mods controls also allow just empty-slot
equipping or just low-dot sales. These operations use no energy or crystals.

The current policy:

- Sell only known, unlocked, unequipped mods below five dots, with a native
  credit sell value. Unknown, five/six-dot, equipped and locked mods are retained.
- Fill empty slots on level-50+ characters with known-speed five/six-dot mods.
  Prioritize objective units, then developed roster units; choose the highest
  known speed for each slot. Six-dot mods require gear 12. Existing equipped
  mods are never removed or replaced. This is empty-slot improvement, not a
  globally optimized role/set remodder.
- Claim native mod-only mail when enough storage is available. Embedded
  `BucketItem.stat_mod` attachments are recognized, as well as the inbox's
  direct stat-mod list. Their actual instance IDs and definitions must appear
  in inventory after delivery. The inbox UI now counts embedded mods too.
- Recheck newly delivered mods for eligible empty slots.

Mods with unrevealed secondaries are **not** classified as worthless because
they currently have no speed. Revealing and evaluating those mods, advanced
potential scoring, and role-specific set optimization remain separate work.
This policy deliberately retains them rather than making an irreversible guess.

Native protocol: `StatModRpc.SellMod` repeats mod instance IDs in request field 1;
`StatModRpc.UpdateMods` uses unit instance ID in field 1 and equipped IDs in field
2, leaving unequipped IDs empty. Sale receipts are checked against exact native
sell values and removed IDs. Equipping checks ownership, unchanged existing mods
and zero currency cost. Unknown responses stop without replay. Cancellation is
checked before requests and propagates through the job controller.

`GameConstants.StatModMaxStorage` is 500 (constructor store at 0x125E849), and
`UnitStatModLevelRequirement` is 50 (0x125F5D5), in the installed build SHA256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.
Mod rarity, set and slot metadata comes from the pinned mod-farming catalogue.

Mail is claimed in capacity-bounded batches of up to 50 messages, followed by
one complete inventory verification per batch. No full snapshot is fetched
between every successful mail request. Each mod's reward is logged only after
its actual delivery is verified.

## Live evidence, 2026-12-10

Wonky started with 500 stored and 158 equipped mods. A bounded initial test sold
5 low-dot mods for 5,500 credits and delivered one mailbox mod. An equip-only
test filled three empty Bastila Shan slots without spending currency. The full
run sold another 193 low-dot mods for 630,400 credits, delivered the remaining
61 mod messages, and filled another 20 empty slots.

Totals: **198 sold, 635,900 credits gained, 62 mod messages claimed, 23 equipped**.
Final inventory: **341 stored, 181 equipped, no mod mail remaining**, with
**zero crystal spending**. Existing equipped builds were preserved. Native
inventory and currency verification passed in every action.

## Additional quest coverage

The slicing runner now recognizes the native Hyperdrive task descriptions
`Slice 7 mods to 5C`, `5B`, `5A`, and `Slice 6 mods to 6*`. These use the already
implemented native tier/promotion paths, exact costs and real task-counter
verification. Parent/child descriptions do not duplicate the action. Tests
cover these aliases; no new live Hyperdrive counter advancement is claimed.
Exact slicing lessons also select verified positive-speed mods instead of
choosing the first inventory ID.
