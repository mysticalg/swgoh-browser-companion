# Ship quest progression

`fleet.quest_upgrades` feeds native quest requirements into the existing Fleet
upgrader. It only selects ships named by an active star requirement or selected
by an active group-level requirement. Ship training is bounded by the requested
level, player level, owned droids, and the ship-building-material allowance.
It never purchases shipments or energy. A level requirement does not promote
the ship's stars; a star requirement does not train it to level 85.

The native request remains `UnitRpc.TrainUnit` with the ship's owned unit ID
in field 1 and material/quantity entries in field 3. Verification checks stored
XP, resulting level, every selected droid deduction, the exact deduction of
currency 19, and unchanged other currency balances. Partial-budget training
uses the actual affordable level and native maximum-XP cap. No result is
retried after a mismatch.

Complete all quests and Smart Complete call this path when upgrades are
enabled. Farming is independent. The standalone `fleet.quests` action accepts
`shipCreditLimit`; otherwise it uses the current owned ship building materials.
Its `questProgress` contains only increases read from fresh native quest state.
Unmet requirements remain visible as blocked and are never marked complete
from the upgrade receipt alone.

Tests exercise target isolation, ship currency rather than character credits,
exact material deductions, insufficient and partial budgets, unexpected costs,
and quest counter reporting. These offline fixtures are not proof of live
ship-training counter advancement on an account without an eligible quest.
