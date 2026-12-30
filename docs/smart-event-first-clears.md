# Saved-account first clears through Smart Complete

Every standard Smart Complete includes **Events** for each selected alt and
attempts eligible free first clears before ordinary event SIMs. This covers character Challenges, Fleet Challenges,
commander training, Basic Training and supported Marquees. Each entry requires
an active native event instance, unlocked saved mission state, an eligible
native squad and no entry cost. Additional solo-event and catalogued legacy
Journey coverage is described in [solo-event-first-clears.md](solo-event-first-clears.md).

The planner checks the next tier after every saved clear and refreshes the event
list to discover newly unlocked events. A lower tier that can already be SIMmed
does not hide the next first clear. Smart also checks again after roster changes
within the same run. These additional saved-account reads are counted explicitly
and preserve the final daily reward confirmation.

The battle route is the companion's established client-reported PvE result
interface. It does not load the official game and is not a complete native
turn-by-turn combat engine. Completion requires freshly saved native mission
progress on the same account; a reward response alone is insufficient. Repeatable
tiers require saved rating 7 (three stars). Native nonrepeatable training can use
its saved completion state without claiming three stars that were not recorded.

A durable per-account attempt journal is written before entry. Lost replies,
unchanged progress and ambiguous results stop further first-clear entries across
jobs and helper reloads. A fresh saved completion can reconcile that attempt.
Corrupt histories are preserved and block further entries. Free-clear reports
carry actual reward receipts and reject an unexpected crystal reduction.

Compatible native party and bounded enemy-defeat criteria can contribute to
pending faction quests during a first clear. The report lists quest progress
only after a fresh saved counter increased. It does not infer successful effects,
critical hits or damage from a win. Family matching uses native character
categories; an unrelated unit or a ship cannot satisfy a Rebel trooper quest.

For already-cleared repeatable Marquees, ordinary squad-win and faction-defeat
quest planning can use a free native party when it meets every required actor
or category. Only the pinned repeatability metadata, a current active instance,
saved three stars and remaining native attempts admit this route. The native
one-attempt-per-tier daily limit is retained. Missing enemy lineup evidence
causes a retreat without submitting defeat statistics. The existing quest
counter checks and uncertain-attempt quarantine still apply.

Locked actors, unavailable event instances, exhausted free attempts, guild or
Grand Arena prerequisites and unsupported Epic/Galactic combat remain visible blockers.
Those are not reported as completed quests. No official-client driver is used.

Focused regression coverage is in `test_event_first_clears.py`,
`test_marquee_quest_routes.py`, `test_quest_group_admission.py` and
`test_smart_event_frontiers.py`, alongside the existing daily, combat checkpoint
and final-snapshot suites. Live results are separate from fixture test results.

## Live saved-account verification

The final zero-crystal check processed all eleven saved accounts with no run
errors and verified 61 additional first clears. Across the earlier checks and
that final run, 112 distinct account/mission first clears were confirmed on
seven accounts. The final run also saved one Rebel Fighter defeat quest from
0/20 through 10/20 to 20/20. Seven accounts had every daily reward claimed;
four retained only the Coliseum daily and its all-dailies reward because all
free Coliseum attempts were already used. No official game was launched.

Two accounts exercised the new in-Smart event eligibility checkpoints on live
saved state, with two extra event-frontier reads each and no snapshot fallback.
The focused checks passed in both the author copy (93) and installed copy (99).
This does not assert that the entire legacy test suite passes or that every
advanced quest or Journey encounter has a supported headless route.
