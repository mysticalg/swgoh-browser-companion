# Counted mission quest batches

Simple Light Side, Dark Side, Cantina, Fleet, Mod and Hard battle-count quests
first send one native SIM and check the exact quest counter. After that probe
advances by one, the same quest/node can use batches up to 20, capped to its
remaining target and the remaining total quest SIM allowance. Farming retains
its own energy, ticket, attempt, cooldown and crystal-limit checks.

Each batch reconciles the actual quest counter. A partial or unexpected counter
increase pauses repeats for that quest/node/current count, including subsequent
calls in the same helper session. Ability, buff, squad and first-clear objectives
are not admitted by this parser. Exact named-node lessons remain single SIMs.

Fixtures verify 40 SIMs using batches 1, 20, 19; a six-battle lesson using 1, 5;
five Mod battles using 1, 4; zero-progress and partial-progress pauses; exact
mode selection; total limits and named-node behavior. These demonstrate request
selection and verification logic, not live server batch-counter advancement.
No account energy or crystals were spent to test this release.
