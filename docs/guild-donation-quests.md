# Guild gear-donation quest conditions

`questdonations` recognizes active root and child "Donate N Gear to Guild
Members" and "Donate N Gear to a Guild member" tasks. Smart Complete and
Complete All run this actual quest action even when farming, shipments and
character upgrades are disabled. The selected action consumes only eligible
owned surplus gear, with no energy use or authorized currency cost.

The extracted native IGuildRpc and GuildService define GetExchangeDonationRequests
and DonateToExchangeDonationRequest. The donation request sends request_id at
field 1 and quantity at field 2. ExchangeDonationRequest identifies the other
player, requested BucketItem, received/requested quantity, this player's donated
quantity, native donation maximum, available quantity and expiry. Only equipment
(type 11) requests qualify. Existing guild membership is required; the handler
neither joins a guild nor creates a request or sends chat/ally messages.

One request-list read starts an active lesson. Quantity is the minimum of the
remaining quest target, recipient capacity, native donor capacity/availability,
and owned gear minus existing objective_resources.needs reservations. Thus
gear for current objective dependencies is preserved. Response request status
is reused after a donation. Each donation verifies the exact gear debit, no
currency debit and saved quest-counter advancement before continuing. Unknown
writes and stalled counters pause the same saved quest state without replay;
request ID/donated-count attempt stamps also protect against stale status.

`quests.donations` accepts maxDonations (1-50) and inspectOnly. The default maximum
is ten requests. Inspection lists eligible quantities without issuing a donation.
Actual donation reward deltas feed the existing reward log; observed unexpected
credit/crystal debits are reported and stop execution. Ready objectives are
claimed by the enclosing quest completion flow.

## Evidence

Fifteen constructed donation/integration tests cover native request bytes,
exact inventory and saved counters, quest reservations, donor/request caps,
self/expired/full/wrong-item requests, disabled preparation, missing membership,
inspection, uncertain writes, stale quest states and unexpected crystal debits.
Eighteen Smart Complete, five preparation-option, fourteen store-spend and two
reload checks also passed (54 focused checks total).

Live Brill inspection recognized its five-gear achievement and successfully
read guild donation status, but found no eligible surplus-gear donation. No gear,
currency or energy was spent, and no live donation-counter advancement is
claimed. Receipt: work/validation/brill-guild-donation-inspection-live-20261211.json.
