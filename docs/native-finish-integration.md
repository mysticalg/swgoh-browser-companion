# Native finish integration checkpoint

The retreat runtime is not yet connected to an account transport. The next
implementation must assemble the original request from actual runtime state,
not from a desired quest result.

Recovered `ProtoOutput/Protos/BattleFinishRequest.cs` establishes these fields:

| Field | Native member |
| --- | --- |
| 1 | ordered battle rounds |
| 2 | BattleState |
| 3 | BattleOutcome (default LOSS = 2) |
| 5 | is_editor |
| 6 | battle_timed_out |
| 7 | BattleType (default PVEBATTLE = 1) |
| 8 | battle records |
| 9 | app_crash_recovery |
| 10 | BattleCriteriaStats |
| 11 | CampaignElementProgress (default HIDDEN = 1) |
| 12 | raid scores |
| 13 | submit_results (default true) |

`NativeBattleState.proto` already produces nested BattleState wire bytes.
`serialize_statistics` produces structured values, now accepted by the strict
`journey_wire.encode('BattleCriteriaStats', values)` encoder. An integration test
checks actual builder output, literal native effect/scalar field numbers and
signed counter overflow without substituting desired quest counts.
These are not a complete wire request. They are separate from the genuine retreat
outcome/callback controller. A valid next adapter therefore needs the native
composition of the two nested messages and actual round,
record, progress, timeout and battle-type inputs. No empty list or default may
be substituted merely because a request field is optional.

Statistics serialization already rejects missing checkpoints and unsupported
ultimate-charge state. Final state capture rejects pending work and unsupported
summon, transformation, replacement and fleet factories. Preserve those guards
when wiring the request; a matching protobuf shape does not establish complete
combat execution.

Validation at this checkpoint: 36 final-state/result/retreat tests passed
offline. No finish request was sent, and no live quest progress was verified.


## Full runtime-statistics consistency

The ordinary retreat builder now requires the exact CaptureInputs used for its
statistics snapshot. Before encoding, prepare_retreat rebuilds the complete
BattleCriteriaStats from runtime observers and compares every field with the
outgoing capture. The prior guard compared only effect and ability tags; kill,
death, damage, healing, critical, squad-size, turn and streak statistics now have
the same consistency check. Incomplete callbacks and stale captures are rejected.
The callback builder retains one capture-input object for both checks.

Regression tests use an executed seeded Zam graph and real quit-controller
transition. They reject altered category/scalar counts and verify that later
native kill/death bookkeeping invalidates an older capture. An opponent without
category tags does not acquire a fabricated faction death credit. Callback-only
bookkeeping tests do not establish a fully simulated death lifecycle or a live
quest-counter increase. Final-unit factory provenance, automatic battle phases,
NPC behavior and actual account transport remain separate required work.

Enemy-defeat task reporting now recognizes the native Dark/Light enemy labels,
Jedi profession and Droid species, preserving each child task's navigation.
These are victim-category requirements, distinct from kills credited to a
specified attacker. They remain unavailable for automatic execution until a
verified combat executor can play the battle; no kill criteria or win packet
was submitted for this change.


Validation for this increment: 40 focused finish, capture, quit, native-statistics,
enemy-condition, effect-alias, speed and reload checks passed. The separate ten
older Journey-reporting checks still have three failures and one error. Loading
the pre-change e0ba1c2 questcombat source reproduced the identical four cases
(thermal availability/word order, screenshot ordering and a missing blocked
mod-slicing target field). They remain outstanding; this is not a passing full
Python suite. Baseline receipt:
work/validation/quest-reporting-prechange-baseline-20261211.json.

A live zero-crystal Brill inspection through quests.combat recognized
Combat_Elites_Bosses_1_1 as victim alignment_dark and preserved its native Light
Side navigation. It reported the real 16/25 counter and the missing verified
executor, with no battle submitted or progress claimed. Other active victim
requirements now appear as well, including gated Moroff Empire/Trooper tasks.
Receipt: work/validation/brill-enemy-defeat-reporting-live-20261211.json.
