# Training lessons in one run

Smart Complete and Complete all quests now use an owned-resource training lesson
loop when Apply upgrades is enabled. It handles affordable single-task character
or group training lessons, using exact native quest/unit targets and existing
training cost verification. Each completed lesson is claimed before choosing a
later target, including later lessons for the same character. This preserves the
earlier short-lesson priority without requiring another whole Smart Complete run.

The loop uses one shared remaining credit allowance, owned training droids and
the player-level ceiling. It cannot farm, buy energy or spend crystals. A missing
or unchanged server counter, cost mismatch or unknown outcome stops further work.
Paid/shard-gated quests and multi-task parent plans are not admitted here. Other
upgrade handlers remain available for non-training requirements. A late training
stage also handles characters freshly unlocked during Smart Complete.

The upgrade target parser additionally recognises alignment-specific training
such as "Train 3 Dark Side Characters to level 32". Only matching native character
categories count; qualified units reduce the required new upgrades and ships
are excluded. "Get 5 Characters to Gear tier III" now uses the generic character
gear investment planner instead of being mistaken for a named faction.

The standalone action is quests.training with creditLimit and maxLessons (default
20). Smart Complete and quest completion inherit their existing account-specific
remaining upgrade credit caps; the standalone action defaults to zero credits.

Constructed checks cover claiming between short/long targets, credit exhaustion,
unchanged-counter stopping, player-level and entitlement gates, reward receipt
aggregation, alignment filtering and owned qualified-unit counting. Existing
training cost, ship training, quest priority and Smart Complete checks pass too.

## Live Brill verification

A standalone run capped at 500,000 credits and ten lessons completed eight
lessons for 139,236 credits, zero crystals and no energy. Native quest counters
advanced for five characters at levels 14, 18 and 32; Rey to 17; Dark Trooper to
28; three Dark Side characters at 25 and 32; and three Light Side characters at
33. Each resulting Journey parent was claimed before the next lesson.

The native actor was UnitRpc.TrainUnit using owned XP materials. This is genuine
training/counter/claim evidence, not submitted combat criteria. Local receipts:
work/validation/brill-training-lessons-live-20261211.json and
work/validation/brill-training-claims-live-20261211.json. Named higher-level,
unowned, paid and unsupported multi-task plans remain outside this proof.
