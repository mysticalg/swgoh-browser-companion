# Response-confirmed gear bursts

`upgrades.run` groups ready recipes or owned equipment slots in the native
request, then accepts only an exact inventory receipt. Supported single
recipes and slots use the same checks. Requests remain sequential on the
existing account queue and advance the native session sequence normally.

Up to six such requests share a complete account read. Another read occurs
before a tier promotion, training, stars, relic upgrade, quest-counter action,
or task completion. An unsupported or incomplete receipt falls back to one
full read for that action; it never resends the mutation. A mismatch blocks
later mutations. Replayed intents do not resend. Cancellation or a failed
read discards private projections and preserves the last complete baseline;
the result retains confirmed cost facts and flags uncertainty. No projected
quest progress, reward claim, or mission flag is published as complete.

The receipt projector preserves native inventory/unit wire fields and proves
exact currencies, materials, equipment outputs, and requested equipment
assignments. The final read reconciles all touched units/resources and
wallets. Quest action-count requirements retain their existing single-step
fresh checks.

The deterministic six-recipe full-tier integration fixture produces identical
final inventory and 60 credits spent: 27 requests/14 full reads become
6 requests/3 full reads. With its injected 1.2s mutation and 2.3s read delays,
modeled time is 47.8s versus 10.5s. These are offline fixture measurements,
not a live server latency claim. Default direct `NativeGearBatchRunner`
consumers retain their full-read-per-group behavior.
