# Standard Smart Complete Galactic War routine

Every standard Smart Complete request now includes full Galactic War plus spending its token balance. This applies per selected saved account, including newly added alts. Old requests with an unchecked GW activity, Shop omitted, quest priority, autoResources false, or a saved currency-14 cap of zero still receive the standard routine. Other currencies retain their explicit limits.

The browser always submits galacticWarRoutine=true and keeps the GW activity checked without restoring old checkbox preferences. A visible note describes full-board completion, all earned chests and full available GW token spending on needed character shards and ship blueprints. It no longer presents a contradictory Smart GW token cap. Manual shop controls retain their separate custom budgets.

The backend adds galacticWar to a copy of the validated selected steps and forces only currency 14 to balance for the standard routine. GW runs even if its daily was already claimed. The no-dailies path includes native bootstrap eligibility checks. The needed-only GW purchase stage runs independently of Shop, quest priority and automatic resource preparation, after the GW step so newly earned tokens are included. Other shop stages exclude currency 14. No paid shop refreshes. Known seven-star units and sufficient owned shards are excluded.

An explicit galacticWarRoutine=false is reserved for scoped internal maintenance. Standalone Complete Quests uses this when invoking its nested Daily/Arena/event helper; it must not introduce a second whole-board/spending routine outside a requested Smart Complete. Standard UI runs do not disable it.

Normal safeguards still apply: locked modes wait until eligible, free restart/attempt caps are respected, pending or ambiguous battle outcomes block retries, and authentication or reconciliation failures remain visible. A completed board with no free restart causes no further battle. Token balances below an affordable needed offer remain unspent.

Tests cover ten separate account runs with old GW/Shop exclusions and zero caps, daily-only scope with already claimed credit, explicit internal maintenance, invalid options and uncertain-result stopping. A native-reply regression confirms 12 battles, 12 chests and the daily reward with two account snapshots; no missing native progress is fabricated.

Ready named character-quest actors are also activated from owned shards before optional upgrades when Apply upgrades and Quests are selected, including quest-priority runs. Credit and ship-credit limits and exact receipt verification remain in force.
