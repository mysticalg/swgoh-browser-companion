# Player-level quest progression

`questlevels.py` recognizes native “Reach Player Level N” tasks, selects the
nearest unfinished level target and runs one native mission SIM at a time.
Quest-first completion runs this before the other mission objectives, even
when optional material farming and upgrades are disabled. Reaching the level
also requires the saved native task counter to meet its target; XP alone is
not reported as quest completion. The normal claim stage collects ready rewards.

The campaign leveling primitive uses only already three-starred, repeatable
missions with a verified fixed energy cost. It checks SIM tickets (native
currency `GRINDTICKET = 15`) before every batch. Both owned energy and owned
tickets bound the request size. The larger background leveling loop can batch
up to 20 SIMs; the nearest-quest loop uses one SIM to preserve energy once the
level target is met.

If no eligible mission has enough energy, the loop compares current native
refill quotes for the eligible energy types and chooses the cheapest affordable
one. It uses only the remaining crystal allowance passed by Smart Complete or
Complete All Quests. Zero forbids purchases. Refills require an exact quoted
crystal debit and a confirmed usable energy increase. No tickets means no
refill purchase. Uncertain results stop without retrying.

Player-level energy grants are read from the native
`RedeemGrindTicketsResponse.inventory_delta` (field 2), credit segment (field 1),
`energy_bonus` (field 15). The implementation never assumes a fixed free-energy
amount. SIMs require actual player-XP advancement and reconcile energy use
against the received grant. Each action uses a compact snapshot; the completed
handler enriches the final profile once.

The December 10 retained Brill run reached level 7, XP 220, with 2,209 crystals,
10,320,795 credits and a configured multi-account crystal limit of **0**. Its
last leveling batch returned native `INSUFFICIENTRESOURCES = 40`. The then-current
regular-energy balance allowed more SIMs than its eight remaining tickets;
the old loop did not cap batches by tickets. The patch adds that cap and a
visible no-ticket pause. This is diagnosis from retained runtime state, not
live proof of the patched request or a refill purchase.

Constructed tests cover native nested counters, level targets and XP, receipted
energy grants, no-progress stopping, ticket-limited batches, zero/insufficient
crystal limits, verified refills, repeated refill caps, mismatches, and shared
remaining allowances through both quest completion and Smart Complete. Actual
post-patch Brill execution and paid refills require separate runtime evidence.

Credits train roster units, subject to player level and training materials.
They do not buy player XP. Existing objective upgrades remain controlled by the
separate Apply Upgrades option and its credit allowance.

Validation: 90 affected leveling, quest, Smart Complete, reload and multi-account
checks passed, including the disabled-upgrade diagnostic check.
The full Python suite ran 1,188 checks and had nine failures; loading the
pre-change source from Git reproduced the identical nine failures in 1,168
checks. They concern existing free-offer, Conquest fixture, and Journey runtime/
reporting cases, not a passing full-suite result for this release.

Live continuation on December 10: after the idle feature reload, the real
low-level account accepted a native Light Side 1-A batch bounded by its eight
owned SIM tickets, despite a requested maximum of 20. Eight SIMs consumed 48
regular energy and eight tickets, advanced player XP 220→268 and level 7→8,
and returned a native energy-bonus receipt of **25**. No crystals were spent,
no refill was bought, no code 40 occurred, and the loop paused with zero tickets.
This proves ticket bounding and receipted energy reconciliation through the
shared native SIM path. It does not establish a live paid refill or a new
quest-specific counter/reward claim.


## Alternate unlock wording

The handler now recognizes "Reach level 40 to unlock Galactic War" and plain
"Reach level N", alongside "Reach Player Level N". This fixes native task
Main_Galactic_War_Unlock_1 being missed by the previous Player-only parser.
Unit training, ability ranks and "Reach level N with [unit]" remain excluded.
Complete All already invokes this handler; Smart Complete reaches it through
its quest pass. The public quests.player-level action allows focused execution
with questId, maxSims and crystalLimit.

Validation: 21 player-level, five preparation-option, three receipt and thirteen
campaign-priority tests passed (42 total). The alternate-wording fixture checks
both actual player level and the saved native child counter.

Live Brill test, December 11: Main_Galactic_War_Unlock, maximum 20 SIMs, zero
crystal allowance. Seventeen SIMs consumed 84 regular, 16 Cantina and 10 mod
energy. Native receipts and two verification refreshes confirmed XP 8246 to
8356; player level and the quest counter remained 38/40. It paused after usable
owned energy ran out, with no refills or crystals spent. This proves XP progress
through the recognized quest, not level-40 completion or a live counter increase.
Receipt: work/validation/brill-galactic-war-level-quest-live-20261211.json.

A separate zero-cost claim batch confirmed The Light Within and A Night in the
Cantina claimed: three Vader shards, 160 ally points, 15,500 credits and 30
crystals. These earned campaign achievements are separate from the unfinished
Galactic War unlock. Receipt:
work/validation/brill-post-level-claims-live-20261211.json.
