# Mod storage and mail

Open **Smart complete → Activities and spending settings**. Keep **Sort stored and mailbox mods** selected. Expand **Mod storage and quality** for the per-account settings. The **Mods** shortcut also opens the equipment tools and **Smart mod review** for the selected account.

## Automatic cleanup

1. Fill empty slots on eligible level-50 characters. Prioritize objective units, developed characters, five- and six-dot pieces, speed, role and set fit. Reserve lower-dot pieces where needed so that six-dot restrictions do not leave another character without a match. Six-dot pieces require seven stars and gear 12. Existing builds stay in place. Locked and unreadable pieces are skipped.
2. Sell known, unused low-dot pieces with a native credit quote. If five-dot sales are enabled, also sell spare five-dot pieces that have reached level 12, have four distinct verified secondaries and fail the configured quality review. Six-dot, locked, equipped, incomplete and unknown five-dot pieces stay protected. A sale is permanent.
3. Collect mod-only messages, earliest expiry first, in batches of at most 50 messages within the storage target. Check for newly usable pieces and safe sales after each delivery. Mixed reward messages stay with the ordinary rewards collector.
4. If existing inventory and waiting mail still exceed the target, use the bounded reveal process. Revisit remaining sales and mail. Check again after new rewards or newly eligible characters, sharing the original account limits.
5. Compare the final account data against the expected ownership, removals and stats of the affected pieces. An unconfirmed operation stops the cleanup without replaying it.

## Storage target

Smart Complete reserves **50 of the 500 unequipped slots** for incoming rewards. It stops requesting new mod drops at 450, on pending mod mail or after an unexpected overflow. It limits each batch to the remaining room before spending energy or buying a refill. This includes daily objectives, XP farming, campaign progression and multi-mission requests. Six verified slicing-material missions do not need mod slots.

The target applies to companion-controlled farming and automatic mod collection. The game can still deliver event, login or other rewards. Direct manual inbox actions use the game's physical limit. Equipped mods use no storage slots. When automatic cleanup cannot achieve the target, the result reports outstanding mail and the number of additional slots needed. Run outcomes depend on the actual rolls, eligible characters and budget. A backlog may take multiple runs to clear.

## Reveal credits and keep rules

Turn on **Apply upgrades** for automatic stat reveals. The default reveal limit is **1,000,000 ordinary credits per account per Smart run**. A lower remaining upgrade limit, the current credit balance and slicing reserves take priority. Spending is measured before sale proceeds. A zero reveal or upgrade limit disables paid rolls. Equipping and eligible sales remain available. The reveal process never purchases energy, crystals or materials.

For eligible spare five-dot pieces, read the native per-increment price and current XP configuration. Buy only enough increments to reach the next of levels 3, 6, 9 or 12. Recheck XP, level, stat changes, ownership, materials and all currency balances after each step. Stop as soon as a keep rule is satisfied. Skip a step that cannot be priced or afforded. The [mod guide](https://swgoh.wiki/wiki/Mods) explains secondary milestones and six-dot eligibility.

Use **Edit keep rules** to adjust minimum speed, offense percentage, survival percentage and specialist protection. The default rules also keep speed primaries, five-dot speed secondaries that can improve by slicing, and coherent stat combinations for damage, survival, potency and tenacity.

## Manual controls

**Equip empty slots** spends no credits and sells nothing. **Sort mods + claim mail** fills slots, sells spare low-dot mods and collects compatible mail. **Sell low-dot mods** is restricted to those low-dot pieces. None of these buttons initiates a five-dot sale or a paid roll.

**Review mod quality** reads a single account and explains each decision. A separate explicit confirmation is required to sell up to 50 manually selected candidates. The review expires in five minutes, is consumed on first use and is checked against a fresh inventory. Changing accounts or selection clears the confirmation.

## Implementation

The native storage constant is 500 and the character eligibility level is 50 in the installed build. Mod rarity, set and slot metadata come from the pinned mod-farming catalogue. Equipment requests only add mods. Sales require exact removed IDs and credits. See [mod enhancements](mod-enhancement-quests.md) for XP qualification and the distinction between quest progress and evaluating spares.
