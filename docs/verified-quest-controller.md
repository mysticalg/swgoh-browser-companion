# Verified combat-quest repeat and claim controller

`verified_quest_battles.py` owns repetition, server-counter verification and
reward pickup for Thermal Detonators, Offense Up and Defense Down. It accepts
a functional `play_battle(quest_id, crystal_limit)` executor and checks account
state after every execution, including failures. It does not implement or
attach that executor, send battle results, or set desired criteria itself.

The native account shape has a parent challenge such as
`ANNIVERSARY_QUEST_4B` with target1 and a nested task
`ANNIVERSARY_QUEST_4B_1` with target100. Reading only the overview's top-level
IDs silently omits the actual combat counter. The controller now resolves
nested task counters and uses the parent's claimed flag for reward completion.
A task's completed/claimed flag does not skip an unclaimed parent reward.

Smart Complete passes only its remaining shared crystal allowance to this
controller, which passes the remaining amount to each battle. Successful
executors must return a receipt with gross `crystalsSpent`: crystal rewards
must not hide purchases behind a smaller net balance change. A missing or
inconsistent receipt stops after account reconciliation, marks spending
unverified and permits no retry. Failed execution also reconciles the account
and stops; its observed debit is only a lower bound if gross costs are unknown.

The native client is not a requirement of this controller. Smart Complete
looks for `session.battle_executor`; the old optional desktop attribute is a
compatibility fallback. No production native executor is attached yet. The
remaining combat-engine work is documented in
[the queued-update implementation](journey-update-runtime.md). Without an
admitted executor the special quests retain their incomplete/unsupported state.

Nine constructed controller tests cover native nested counters, three battles
from94 to100, parent pickup after task completion, no-progress stopping,
failure reconciliation, remaining caps, reward-masked gross costs, missing
receipts and shared Smart Complete limits. These tests mock account responses
and battles. They do not establish live counter advancement or account claims.
