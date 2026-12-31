# Bounty Hunter contract quests

Smart Complete's Quests selection recognizes “Complete N Bounty Hunter
Contracts”, including `ANNIVERSARY_QUEST_5J_1`. Each account uses its own held
roster, saved objective counter, cleared missions and spending limits.

The supported route uses owned Boba Fett in leader slot 0 with **Dead or Alive
at rank 5 or higher** and an entirely owned Bounty Hunter squad. The normal
campaign planner chooses an affordable, already three-star character mission;
neutral Cantina and cleared Mod Battle missions are eligible too. Mod Battles
use their native `Squad.type=31`, exact mission cost, and inventory/mail/private
overflow capacity checks. Supplied parties, allies, duplicate
identities and other leaders are rejected. Smart's automatic upgrades can
prepare this specific leader skill to rank 5 with an affordable complete chain
of owned materials and credits, within the run's existing upgrade limit. It
does not upgrade other leader skills or buy materials for this preparation.

## Native source and limits

The shipped `ability-catalogue.json.gz` supplies the unit, skill and effect
references. `leaderskill_BOBAFETT` first includes contract setup at raw tier 3
(display rank 5). Boba's contract requires defeating the first enemy to take
a turn, with only Bounty Hunter allies contributing.

The native setup/reward chain is:

- `contractability_bobafett_kill_setup_handler_BASE_CE`
- `contractability_bobafett_enemy_setup_handler_CE`
- `contractability_bobafett_kill_handler_team_reward`
- `contractability_bobafett_tenacity_team_reward`

His payout handler responds to `contract_reward` once. Its self-targeted speed
effect carries `contract_complete`, `quest_bobafett_contract`, `payout_active`
and `bobafett_bounty_speed`. The selected native payout tier, owned skill
gates and exact squad bytes are revalidated before reporting those tags.
`BattleCriteriaStats.effect_stat` is field 3, with descriptive tag/count in
fields 1/2. Each reported tag has count **one**, regardless of squad size or
the remaining objective amount. The team-wide `contract_reward` marker is
not counted as multiple completed contracts.

This uses Companion's existing **client-reported battle criteria** route;
it does not implement a native turn simulation. The server's anniversary
objective evaluator is absent from the shipped `ChallengeTask` schema, so
source metadata alone cannot establish that a report advances this quest.
The executor reads the saved task counter after every battle and repeats only
after confirmed progress. An unchanged counter pauses that route for the run.
A missing/changed target or ambiguous entry/finish retains the existing
reconciliation quarantine and prevents retries. Completed rewards are claimed
by Smart's normal objective/reward passes.

Native `SESSIONEXPIRED` (4) and `AUTHFAILED` (5) stop quest battles for the
account and expose a “Link running game” message. An authentication rejection
does not authorize a reset or repeat of the battle; a failed finish retains
its uncertainty guard.

When a quest is inactive, already complete, missing an eligible leader or
unaffordable with the remaining energy/material/credit limits, Smart leaves
it uncompleted and reports the relevant blocker. A later Smart run rechecks
current eligibility and saved progress.

Direct `quests.combat` calls accept the same explicit energy refill settings as
Smart. Nested calls inherit Smart's current policy when no override is supplied.
Owned energy is used first. Actual prices, per-energy daily counts, receipts and
the total crystal allowance are rechecked before any refill. Set both price
ceilings to 50 for the existing exactly-50 policy; a larger budget does not
authorize a more expensive refill or a fourth purchase in the same game day.
