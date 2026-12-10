# Owned-shard collection quest conditions

`questcollection` handles exact native descriptions asking to collect a number
of Light Side or Dark Side characters or ships, including the native
"Activate 3/4 Dark Side Characters" lessons. Named activation lessons resolve
the validated `UNIT_DETAILS` base ID rather than guessing from old quest IDs:
`Protocol_Activate_Ewok_Scout` activates Rey (Scavenger), and
`Protocol_Activate_Royal_Guard` activates Kylo Ren (Unmasked).
It uses native unit type and
alignment metadata, current unlock recipes, owned shards and available currency.
It selects only affordable, unowned matching units. Locked recipes, missing
shards, unmet unlock levels and unsupported costs remain blocked.

The handler runs only with Apply upgrades enabled. It does not farm, buy shards,
spend energy or purchase refills. It respects its ordinary-credit and ship-
material limits and never authorizes crystals. Complete all quests uses the
remaining credit allowance and owned ship materials. Smart Complete includes
remaining upgrade-credit and configured ship-material limits, preserves credits
reserved for mod quests, then rechecks
quests after a successful collection unlock.

Each native Craft request is followed by verification of the new roster unit,
all currency changes, exact shard debit and the saved quest counter. If a unit
unlock succeeds without increasing the quest counter, that quest state is
paused for the session. Uncertain results and cost mismatches stop without
retrying. Confirmed new units are recorded as individual reward-log entries,
with their actual unit ID and quantity one.

The general quest-prerequisite unlock path also now permits owned ship-building
materials when upgrades are enabled and material purchases are disabled. It
still accepts only verified ordinary-credit/ship-material recipe costs, and
logs each confirmed acquisition.

Seventeen collection checks cover alignment/type selection, credit and ship-
material caps, missing shards, owned units, stalled counters, unexpected costs,
uncertain replies, claim gates, reward quantities, actual native category tags
and Complete all integration, activation aliases and exact named targets.
Smart Complete checks cover the upgrade toggle, remaining budget,
disabled farming and the post-unlock quest recheck. Existing unlock, shipment,
training, player-level and reload checks pass.

These are constructed tests. No new live collection-counter advancement is
claimed yet; the current account job must finish before loading the helper
update and doing a bounded live test. Collection sourcing through farming or
shipment purchases when no owned-shard unlock is available is not added here.
