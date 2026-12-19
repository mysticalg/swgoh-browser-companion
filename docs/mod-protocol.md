# Mod inventory and sale evidence

Inspected locally on 6 December 2026: installed PC SWGoH 0.41.1, metadata v39. Cpp2IL 2022.1.0-pre-release.21 diffable C# signatures supplied ProtoContract/ProtoMember attributes. Binaries, metadata, generated signatures, credentials and account snapshots are not included in this repository.

Verified contracts in `ProtoOutput/Protos`:

* `Inventory.UnequippedMod`: field 13. `Unit.EquippedStatMod`: field 21.
* `StatMod`: id 1; definition ID 2; level 4; tier 5 (default 1); sell CurrencyItem 9; locked 11 (default false); primary StatModStat 12; repeated secondary StatModStat 13.
* `StatModStat`: Stat 2; stat_rolls 4.
* `Stat`: unit_stat_id 3 (default health); obsolete stat_value_decimal 5; unscaled_decimal_value 6. Observed live read-only secondary values agree with unscaled/100,000,000 (speed 300,000,000 = 3; offense 3,900,000,000 = 39). Percentage stat values multiply this fraction by 100 for display.
* `CurrencyItem`: currency 1, quantity 2; currency 1 is credits.
* `IStatModRpc.SellMod(SellModRequest)` exists. `SellModRequest.ModId` is repeated string field 1. This is the only new mutation added to the fixed RPC allowlist.
* Stat IDs and names are mapped from `UnitStat` with the native UI meanings for potency (17), tenacity (18) and critical avoidance (54).

The version-matched public [statMod catalogue](https://github.com/swgoh-utils/gamedata/blob/main/statMod.json) was inspected to validate the three-digit definition encoding: set, dots, slot index. Slot indices 1–6 map to Square, Arrow, Diamond, Triangle, Circle, Cross; their native enum values are 2–7.

Live sale execution has deliberately not been tested. The request schema is established; server acceptance is only established for an individual sale when a user explicitly runs it. A response alone does not count as success: fresh inventory must confirm the ID disappeared. An error or uncertain response stops the batch without retries.
