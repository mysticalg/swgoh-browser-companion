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

Daily recovery also handles player-level progress. Before finishing, Smart
refreshes newly unlocked modes and runs outstanding daily work again, with its
remaining run limits. Its bounded account check is counted separately as
`dailyUnlockSnapshots`. A newly unlocked Galactic War daily with no map can
start the first native map through the verified free ResetWar route. Existing
maps, used/ambiguous caps and locked dailies never authorize that start.

A saved, closed Coliseum entry that produced no new progress remains blocked.
That pre-entry block sends no request and is no longer misreported as uncertain
spending. Lost or pending replies keep their original error and retry guards.
Daily completion uses the established client-reported participation route;
optional score combat waits until that accepted entry is saved and confirmed.

Six new regression cases cover plain effects without challenge pushes,
unchanged counters, successive story frontiers without campaign pushes, unsaved
stars, zero optional SIMs and checkpoint ownership. Existing scheduling and
snapshot fixtures now require the saved checks and preserve their spending
limits. Activation and live result evidence are recorded separately; offline
fixtures alone do not establish an account clear or quest increment. Additional
cases cover level unlock scheduling, account-bound unlock checkpoints, first
war admission, unknown map replies and settled versus uncertain Coliseum blocks.

Live verification on two saved level-40 accounts completed and claimed all ten
dailies with zero crystals spent. Two level-85 accounts also received saved
Coliseum daily credit and claimed all nine daily rewards using one free entry
each. One Smart run also saved Rebel Admiral wins
from 1/10 to 10/10, a Rebel defeat task from 0/5 to 5/5, and Armor Shred from
0/50 to 30/50. Its final native account snapshot confirmed the daily completion
and those counters. These are client-reported battle routes, as stated above.
