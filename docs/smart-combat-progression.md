# Saved combat progression inside Smart Complete

Smart Complete uses the companion's existing account battle routes and does
not launch the official game. These routes submit client-reported outcomes;
this change does not claim a complete native turn-by-turn simulator.

Three scheduling and verification problems were reproduced with independent
native-shaped account fixtures:

* A plain effect quest could save progress remotely but stop after one battle
  because Smart read its unchanged local counter. All mapped quest battles now
  use a saved-counter checkpoint before deciding whether to repeat.
* Story first clears could label locally projected stars as verified and miss
  the next unlocked mission. Smart now checks actual saved stars and refreshes
  the frontier after each first-clear attempt. An unsaved result stops repeats.
* The campaign stage could spend the low-level account's energy on optional XP
  SIMs before reaching combat quests. When Quests is selected, that first pass
  performs first clears only; optional XP farming follows quest combat.

Each checkpoint must belong to the exact just-finished PvE battle, its account,
and its known objective or story mission. Unknown counters, mismatched targets,
locked entries, unexpected resource changes and uncertain writes retain their
existing stop/reconciliation rules. No first-clear or quest success is inferred
from a local prediction. Final daily and Coliseum verification explicitly count
the additional `questCounterSnapshots` and `campaignFrontierSnapshots`.

Six new regression cases cover plain effects without challenge pushes,
unchanged counters, successive story frontiers without campaign pushes, unsaved
stars, zero optional SIMs and checkpoint ownership. Existing scheduling and
snapshot fixtures now require the saved checks and preserve their spending
limits. Activation and live result evidence are recorded separately; offline
fixtures alone do not establish an account clear or quest increment.
