# First Challenge clears for daily completion

Smart Complete's daily stage can SIM an already three-starred Challenge.
For a newer account with no active cleared character Challenge, the pre-action
step now clears one available free tier through the existing client-reported
PVE outcome interface, then verifies both the saved three stars and the actual
Challenge daily counter. Smart begins with that confirmed account state and
can finish the remaining Challenge daily through the normal SIM route.

This applies to daily-enabled Smart runs for every account. It does not buy
entries, energy, crystals, tickets or materials. Fleet Challenges and other
events are excluded from this bootstrap. Existing fleet campaign first-clear
support is unchanged. Locked events and ineligible squads stay blocked.

The pre-action check uses no additional full account snapshot when a usable
cleared Challenge already exists. A first clear uses independent account reads
outside the Smart snapshot owner; its result is reported as `challengeFirstClear`.
This is a client-reported result, not turn-by-turn combat simulation.

An entry is recorded before BattleStart. A lost or unchanged result stops the
job and cannot be repeated by another job or after a helper reload. Native saved
three stars can settle that record. Corrupt history is preserved and blocks
further first-clear submissions. A definitive BattleStart decline sends no
second attempt within the job.

Proper Coliseum planning also treats an absent released Moroff or an owned
Moroff at Era level zero as an eligibility block before any entry or upgrade.
Unknown definitions, malformed metadata, unsupported tiers and failures after
an entered battle remain errors. Eligibility does not grant any unit or level.
