# Actual combat-quest input capture

`quest_battle_inputs.capture` is an internal, nonce-protected helper action for
one explicitly budgeted campaign entry and a genuine retreat. It is excluded
from the product action menu and runs inside the common job/cancellation and
live-output machinery. It is not the automatic quest battle executor.

Admission requires a supported quest owner, cleared three-star character node,
fixed quoted normal-energy cost, no conditional/capped/cooldown entry, a legal
single-character squad, enough current energy, and an explicit energy limit.
The default energy limit is zero. There is no energy purchase or crystal-refill
path. The finish payload is RETREAT3; it contains no fabricated feat counters.

The returned input and squad remain only in the session's in-memory cache.
The public result reports input/stat-adapter readiness, concrete initialization
blockers, confirmed retreat and energy/crystal changes. Input readiness never
means battle execution readiness or a completed quest. Adapter/stat failures
retain a recoverable original input and report the confirmed retreat/cost.

## Live evidence

After the user explicitly authorized energy and crystals for testing, one
Dark Side Normal1-A inspection used6 normal energy and0 crystals. The server
accepted the Zam-only squad and confirmed retreat. The live input contains
one encounter and six controllers. Owned and enemy stat/pool derivation and
the input adapter succeeded; no ability or full battle was executed.

The actual opponent set includes elite Master Qui-Gon, Padawan Obi-Wan and
two Jedi Knight Guardians. Initialization exposes their unique/hidden graphs,
alongside Zam's leader, unique and contract contexts. Those real native graphs
must be resolved before that route can be declared supported; simplified
enemy fixtures or discarding their passives would not establish an account
battle implementation. The three Journey combat quests remain incomplete.

Five local tests cover exact one-entry/retreat behavior, single-character
squad construction, explicit energy authorization/no refill, retained input
and retreat after adapter failure, retained receipts after stat failure, and
the internal action's exclusion from the product menu. These tests mock the
server; the separate live entry above is the account evidence.
