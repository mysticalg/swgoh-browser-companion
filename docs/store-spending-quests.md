# Guild Store spending quest conditions

`queststores` handles the three native Guild Store lessons: "Spend 400 Guild
Tokens to purchase a Guild Store item", "Spend 400 Guild Tokens in the Guild
Store", and "Spend 400 Guild Tokens". It requires their native GUILDS navigation,
a matching numeric spend target and an active unclaimed, unlocked task.

Currency-ids.json identifies GUILDCURRENCY as 17. The extracted native
Protos.ShipmentType identifies SHIPMENTGUILD as 7 (the client UI enum has different
ordinals for some other stores). Only current shipment type 7 offers costing
currency 17 qualify. Crystal offers, paid packs and other stores are excluded.

The planner chooses a subset of current offers with minimum total token spend
that reaches the remaining quest target, then minimizes request count. If the
owned allowance cannot finish, only an affordable contributing subset is used.
It respects the owned wallet, optional tokenLimit, maxPurchases and one purchase
per current offer. Key/end-time attempts persist in the session to prevent stale
repeat purchases on later quest passes. No paid store refresh is performed.
This is spend-target optimization, not a claim of relic-scrap economic value.

Purchases use the existing native buyer and verify cost/inventory, then verify
that the saved child counter advanced by the spend (or reached its target).
Uncertain writes, unexpected debits and stalled counters stop without replay.
Observed unexpected credit/crystal debits are reported rather than hidden.

Smart Complete and Complete All include this handler only with automatic
resource purchases enabled, separately from farming and character upgrades.
They avoid the extra handler account read when no matching active lesson exists.
The default token allowance uses that account's own wallet; no other account's
currency is pooled. Existing completion passes claim ready lessons afterward.
A focused public action, quests.store-spend, accepts tokenLimit and maxPurchases.

## Validation and current live limitation

Fourteen constructed handler/integration checks cover all native wordings,
wallet and exact counter changes, least-spend/fewest-call selection, partial
progress, stale offers, wrong stores/currencies, purchase toggles, mismatches and
uncertain writes. Eleven shipment, eighteen Smart Complete, five preparation,
eight buyer-batching and two reload checks also pass: 58 focused checks total.

The bounded live Brill test recognized Protocol_Guild_Store_1 but made no
purchase because its Guild-token balance was zero. It returned a visible blocker
with no error, credit or crystal spend. The current saved alt balances were also
below the full 400-token target. This does not prove a live Guild Store purchase
or saved spend-counter increase; those remain unverified until an active lesson
and an affordable eligible offer coincide. Receipt:
work/validation/brill-guild-store-quest-live-20261211.json.
