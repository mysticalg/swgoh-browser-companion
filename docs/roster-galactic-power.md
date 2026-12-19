# Roster Galactic Power

Cards, unit details and roster sorting include per-unit Galactic Power calculated
locally from the retained native account snapshot. No additional account reads.

`galactic-power-catalogue.json.gz` contains the current native game tables/config,
unit/crew definitions and skill override tags, with its source version retained.
`galactic_power.py` follows native `PowerCalculator` (entry 0x1036AD0): levels,
rarity, completed gear tiers, individual gear slots, displayed ability ranks,
tagged abilities, equipped mods, relics, ultimate purchases, crew contribution,
crewless simulated crew and final integer truncation. Formula reference:
swgoh-utils/swgoh-stat-calc; existing MIT notice in helper/third_party.

Unknown data displays unavailable rather than a guessed zero. Tests exercise
native table baselines, displayed-rank offsets, gear-slot offsets, mod ownership,
relic level factors, crew size/rarity scaling, crewless ships and refreshed/cache
publication. A live comparison against the game's account totals remains pending
while the user's multi-account job is active.
