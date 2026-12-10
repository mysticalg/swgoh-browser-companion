# Six-dot mod promotion quests

The quest “Slice a Rarity 5 Tier A mod to Rarity 6 Tier E” uses
`StatModRpc.PromoteMod`, rather than `TierMod`.

The local build 0.41.1 protocol definitions identify `PromoteModRequest.mod_id`
as field 1 and optional telemetry `mod_session_id` as field 2. The native
StatMod definition points to both `promotionId` and `promotionRecipeId`.
`tools/build_mod_promotions.py` extracts the 48 five-dot definitions whose
target is a six-dot definition with the same slot and set. It rejects recipes
with unhandled prerequisites, variable quantities, or unknown currencies.
The bundled catalogue records the game-data version and input SHA-256 hashes.

The native recipe uses 200,000 credits, 50
`MOD_SLICING_SALVAGE_TIER05_05`, 50 `MOD_SLICING_SALVAGE_TIER05_06`, and 20
`MOD_SLICING_PROMOTION_MATERIAL_T5_TO_T6`.

The planner requires an owned level-15 five-dot A mod. Equipped mods on owners
below gear 12 are excluded. It prefers the highest verified current speed
among eligible mods; this is a speed preference, not a comprehensive estimate
of every mod's potential or its suitability for every character. Sell-locked
mods can be upgraded without removing their lock. No selling, unlocking,
unequipping, energy purchase, or crystal purchase is requested.

Execution verifies the exact promoted definition, level and tier, material
debits, currency debits, and the specific native quest counter. A mismatch
stops the operation without a retry. Missing components enter the existing
objective resource plan only when farming is enabled. Smart Complete and
Complete all quests pass their remaining upgrade credit allowance to this
operation. The standalone action also accepts `creditLimit` and `questId`.

Tests cover native costs, speed selection including sell-locked mods, owner
restrictions, Episode Pass gates, insufficient budgets, counter advancement,
and a server result with the wrong promoted definition. These mocked results
alone do not establish live quest completion.
