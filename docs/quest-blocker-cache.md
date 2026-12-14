# Quest blocker reports and unchanged battle routes

Source/offline change only. No game calls, API access, helper reload, frontend
build, dist changes or deployment were performed by this task.

## Repeated checklist diagnosis

`questcombat.run` previously emitted every unavailable condition on every call.
Those final checklist rows do not enter `BattleStart`. Repeated copies of that
checklist therefore do not establish a battle retry. The frontend collector can
also reconstruct the same result under different pass ancestry.

Eligibility is still recomputed from the existing confirmed inputs on every
pass. The new `quest_blocker_cache.Reports` suppresses only unchanged reports;
all current blocked conditions and result rows remain in the returned result.
The cache is attached to the Session, scoped by exact profile allyCode and the
worker's attached job/progress-run IDs, and bounded to 512 quest signatures.
With no attached run, the bounded report baseline lasts for that Session.
Different accounts/Sessions/new runs report independently. Disappeared or ready
conditions invalidate their old baseline. Eviction can re-report a static row;
it cannot admit a battle.

Signatures include the exact quest/reason/rules/progress, relevant native roster
membership/level/stars/gear/relic/skills/mod counts, claim-shard collection totals,
and matching held native enemy-composition evidence. Wallets, energy amounts,
server time and snapshot timestamps are excluded. There is no cached planner,
no new polling and no fresh game call for invalidation.

## C3pee0 Hera/Chopper no-progress route

The exact native description appears in
`questline_intro_01_1754931962453_1754931965793_challenge` and two other intro
variants. Its parsed mandatory bases are `HERASYNDULLAS3` and `CHOPPERS3`.
The original source could repeat an unchanged no-progress route because:

- `_quest_paused` expires at the next 15-minute bucket;
- explicit `questId` bypasses that automatic pause;
- `shared_targets` previously admitted paused available rows as companions.

This is source evidence of possible retries, not proof of how many live
attempts produced the reported 0-to-0 message. No live logs were queried here.

The additional attempt quarantine is scoped to exact account, quest, attached
run, eligibility/evidence signature and hashed native mission/squad bytes.
Every failed route is retained, so switching A to B to A cannot forget A.
Unchanged no-progress targets cannot return as primary or shared companions.
Energy/wallet/time changes do not release them or authorize another refill.
A changed eligible route/roster/evidence can undergo normal admission; a new
run clears known no-progress history while the original pause rules still apply.
Other ready quests continue normally. Existing budgets, payloads, GAC handling
and `_quest_paused`/`failure_stamp` are preserved; companions now respect those
existing pause stamps too.

An unresolved entry/finish is provisionally quarantined **before dispatch**.
Timeout, empty native entry packet, failed verification read, missing/changed
saved quest counter, rejected finish,
and cooperative cancellation leave a Session-level reconciliation requirement.
Changing the mission/squad, elapsed time, explicit selection or run ID cannot
replay it. A known rejected entry is held for the same run. Confirmed saved
progress clears its corresponding attempt records. This in-memory protection
is not a durable cross-restart attempt ledger and adds no reconciliation RPC.
At the 512-record attempt limit, it fails closed rather than evict unresolved
attempts. Session reset/reconciliation remains an owner-controlled boundary.

## Native Moroff claim requirement audit

Original local source:
`C:/Users/drhoo/Documents/Codex/2026-12-04/pleas/work/analysis/challenge.json`

- Version: `0.41.1:e3_sd4ruRxmH3SwIiNsItA`
- SHA256: `9b3f88e585bd45f51451b042823569c904c3ab01f261380d896ee7a9b810e309`
- Current `helper/objective-catalogue.json.gz` SHA256:
  `25c0fbebff81074ed25d7f86a1b686563140b43715fb8d93ef8ab4cc7ce836e6`

Each full native record's `claimRequirement` was compared with the compact
catalogue and matches exactly:

| Native quest ID | Combat description | Claim requirement |
| --- | --- | --- |
| `questline_character_moroff_1792521348535_1792521349806_challenge` | Defeat 5 enemies with Baze Malbus | MOROFF, type 115, value 100 |
| `questline_character_moroff_1792521352727_1792521353711_challenge` | Defeat 5 enemies with Chirrut Imwe | MOROFF, type 115, value 160 |
| `questline_character_moroff_1792521356032_1792521356941_challenge` | Defeat 5 enemies with Saw Gerrera | MOROFF, type 115, value 210 |

All three native requirements have `evalType=1`, `negate=false` and
`rosterUnitType=99`. The combat actor and reward-claim character are genuinely
different. Existing type-115 evaluation counts collected shards, including the
native rarity contribution from an already activated unit; it is not just the
unspent shard wallet. That evaluation is unchanged.

`conditions` now retains separate `combatReason` and `claimReason`, combines
both into the compatible `reason` field, and clearly prefixes the latter with
`Reward claim:`. Missing Moroff collection no longer overwrites an actual
missing Baze/Saw/Chirrut or missing-enemy-evidence explanation. Genuine claim
locks and unknown/unverified claim requirements still prevent admission.
`ANNIVERSARY_QUEST_6E` (KX droid) and `ANNIVERSARY_QUEST_4G` (Mon Mothma versus
Imperial Troopers) have no native parent claim requirement; those separate
squad/composition conditions are not Moroff gates.

## Frontend owner handoff

No final edit to `operation-log.js` is owned by this task. Its earlier small
collector change was removed when the parent reserved that file; subsequent
parent changes were left intact.

Backend diagnostic rows now carry:

```js
{
  questId, status, reason, combatReason, claimReason,
  before, current, battleAttempted: false,
  logSource: 'questcombat.blocker', reportChanged: true // or false
}
```

The authoritative report is emitted by the backend only on a changed
signature, with `eligibility check; no battle attempted`. Quarantine waiting
rows use the same marker; statuses can additionally be `paused after no
progress`, `paused after server rejection`, or `battle reconciliation required`.
On an invocation that just attempted the battle, the actual attempt/counter
warning supplies the log, avoiding an extra waiting-message emission.

The frontend owner should skip reconstructing these marked diagnostic rows
under new pass ancestry, regardless of `reportChanged`, while continuing to
process their independent reward deltas and genuine other warnings. Do not
drop the result rows themselves. Actual verified/no-progress counter rows carry
`logSource: 'questcombat.counter'`, `battleAttempted: true`, `questId` and
`mission`; their counter message is also already emitted. Rejection and
unconfirmed-attempt result rows remain reconstructable and are explicitly
marked `battleAttempted: true`. No native RPC log lines are suppressed.

## Offline validation

`python -m unittest discover -s tests -p test_quest_blocker_cache.py -v`

24 focused tests cover nine unchanged blockers scanned twice with zero battle
RPCs, meaningful reason/roster/star/level/shard/evidence changes, energy/time
exclusion, account/Session/run isolation, bounded caches, native Moroff data,
unchanged claim locks, native Hera/Chopper ready admission, no-progress primary
and companion quarantine, all failed route history, no repeat refill, verified
evidence wakeup, rejection, timeout/missing packet/failed read/cancellation and
no replay across later calls/runs. All transport behavior is supplied by test
fakes; none reaches the game.

Final combined run of the new suite and the eight related suites below:
**117 tests passed, zero failures/errors**. Python AST checks and scoped
`git diff --check` also passed. No existing tests were edited.

Related unchanged suites also passed individually: `test_quest_automation`
(16), `test_enemy_defeat_conditions` (6), `test_quest_effect_aliases` (2),
`test_quest_task_progress` (29), `test_journey_conditions` (8),
`test_quest_transport_context` (1), `test_quest_battle_inputs` (7), and
`test_smart_quest_read_counts` (24).

`test_quest_speed` passes four tests and has one **pre-existing** fixture
failure: `test_shared_battle_verifies_each_objective_independently` supplies
only two mocked `conditions` results, but the existing GAC `pending()` path
already consumes an additional call. The identical failure was reproduced
against `git show HEAD:helper/questcombat.py`, loaded only inside an offline
Python process (no shared source overwrite). That specific shared-battle test
passes against the changed source when its unrelated GAC-pending path is
isolated with `patch.object(grand_arena_quests, 'pending', return_value=False)`.
The existing fixture/GAC code was left with its owner.
