# Native encounter-end and stage-transition primitives

`journey_stages.py` provides executable encounter-end decisions, validated
encounter-ID/count handling, player carryover cleanup and a guarded callback
sequencer for the original0.41.1 stage path. It does not claim the required
combat/loader/record callbacks are implemented. No account action or synthetic
battle result was submitted for this work.

## Actual state42 path

ChangeState19A9BA0's jump table19ACA10 maps state42 to19AB050. That entry queues
state44 directly through SetBattleState19A98B0. It deliberately skips state43
ZeroAllUnitSpeeds; zeroing every meter at this boundary would be incorrect.

State44 calls EndRound19B2700, then BattleTypeModule.OnEncounterFinish
(interface slot51), then callback1ADAFE0 queues capturedState+1. State45 resolves
pending effect cutscenes; its completion queues46. State46 resets camera pan;
completion queues47. State47 calls EndEncounter19B32D0. The helper invokes
actual supplied implementations for these operations. It waits when a callback
is pending rather than replaying it or assuming completion.

## EndEncounter common operations and routing

Before reading status, EndEncounter performs in order:

1. IBattleController.EncounterOver=true,19B3423.
2. ITimeScaleManager.ResetTimeScale,19B3451.
3. Player targeting TurnOffManualMode1C33320,19B347F.
4. IBattlePauseController.EncounterEndShutdown,19B34AA.
5. CombatTypeModule.HideCurrentUnitMessaging,19B34D8.
6. BattleTypeModule.OnEncounterFinish,19B3506.

The module finish callback therefore occurs at both state44 and state47; the
sequencer does not silently deduplicate those original calls. These hooks may
execute rules, so the effective status is selected after them.

Only an override2 VICTORY,3 DEFEAT or4 DRAW supersedes the normal encounter
status (19B350B..3558). Defeat routes49; draw routes48. The helper requires an
actual terminal encounter status; it does not turn IN_PROGRESS or RETREAT
into a victory merely because the native caller expects a terminal boundary.

The victory path calls ProcessEncounterRecovery1D84720 at19B3587, increments
the mode's CurrentEncounterId using EncounterIdHelper.GetNextEncounterIdF9C190,
then compares that NEXT native index to NumberOfEncounters. It routes51
STILL_BATTLING when nextIndex<=count, otherwise50 VICTORY. The mode's ID is
incremented even at the final boundary; it is not clamped back to the last ID.

PvE's NumberOfEncounters getter198F950 calls
CampaignDomainController.GetNumberOfEncountersForBucket1424450. That function
counts matching bucket rows with an increment at14246A5; it returns a row
count, not max index or count minus one. The retained catalogue's53 Journey
guides/287 tiers contain298 encounter buckets: every bucket has exactly native
indices1..rowCount, with no gaps, duplicates or zero indices. The helper
validates this contract. Packet `encounterIndex=0` is a separate list position,
not native CurrentEncounterId `1`.

## Carryover and terminal boundaries

On continuing victory, EndEncounter19B3665..19B378E resets the FSM round count,
move latch and current-unit pointer. It visits player controllers in their
native list order. For units not IsRecentlySummoned it zeroes actions performed,
maximum actions and move state, and calls ResetBonusMovesCounter1C49DC0, which
clears the bonus-move dictionary. Every player's queued-move queue is cleared,
including recently summoned units. `clean_player_carryover` implements this
transformation without resetting health, protection, meter or cooldown values.
Recovery is a separate required native operation, not guessed here.

The continuing route then plays encounter victory audio, invokes EncounterEnded,
records the encounter and dispatches the original encounter-end game event
before queuing51. State51 plays contextual messages;52 plays encounter-end
cinematics;53 shows the encounter transition, or skips its view in native
headless mode.54 unloads opponent units,55 unloads cinematics,56 removes
contextual messages,57 unloads environment/layout. Each required handler must
exist and report actual completion. State58's next layout/opening callback
sequence remains explicitly guarded pending its complete source-backed loader.

Terminal states48/49 set core DRAW3/DEFEAT2 and queue BattleEnd_Start134.
State50 sets core VICTORY1 at19AB29F BEFORE another ProcessEncounterRecovery
call at19AB2BE, then queues134. That second recovery is not deduplicated.
State134 result/record/finish handling remains guarded; this helper has no
network submission or reward-claim path.

## Validation and remaining integration

Twelve regressions cover actual42→44 routing, callback order/pending completion,
the repeated module finish calls, override precedence, final/continue boundary,
all retained Journey bucket metadata, carryover and explicit missing handlers.
`tools/verify_journey_stages_native.py` verifies the original jump-table binding
and executes original override/continue decision instruction ranges in isolated
buffers:36 override cases and5150 index/count boundary cases, zero mismatches.
This excludes native EndRound, recovery, view/module callbacks, carryover,
opponent loading, result serialization and server behavior.

The combat driver still needs to connect its actual end-round conditions,
death completion, recovery and player action/queue model to these hooks, then
load each next encounter and execute its original opening conditions. Missing
hooks raise rather than count as completed operations. These primitives are
progress toward all Journey encounters; they do not establish a complete
battle, a live Journey clear or the full53-guide/287-tier goal.
