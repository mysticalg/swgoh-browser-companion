# Connected native turn evaluation

Full Journey completion is still unfinished. `replay_turn_evaluation` connects
the non-quit evaluator to committed unit health, action budgets, queues,
counters, END_OF_TURN handlers and cooldowns. View/module observations and
settings are explicit inputs. Automatic death scheduling and encounter-end
handlers are not silently replaced with successful outcomes.

## Source and order

Source: build0.41.1 `GameAssembly.dll`, SHA256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.
`BattleFsmController.EvaluateTurnConditions` is RVA19B8340, length7E8.

| Native step | Connected behavior |
| --- | --- |
| EncounterMayProceed19B82A0 | Check observed main-controller readiness before updating status. Zero HP with an unfinished death view can still block this gate. |
| UpdateEncounterStatus19B8B80 | Use the existing native progress/module-status component. Preserve whether status was already terminal before the update. |
| Newly terminal status/override | For status2/3/4 or override2/3/4, when the old status was not terminal, core status is INPROGRESS and EncounterOver is false, process cooldowns for non-PvP and request immediate state42, EncounterEnd_Start. Its handler remains pending and another evaluator replay is blocked. No account win or stage execution is asserted. |
| Already terminal, core finished, encounter over, or retreat | Preserve native distinctions; do not invent another end request or cooldown decrement. The terminal branch clears last-moving-unit and unit-turn timer tracking. RETREAT5 is distinct from victory/defeat/draw. |
| Normal branch | Respect PreventTurnEvaluationBeforeStartMove. Examine ALL registered controllers for additional actions, performing moves and configured queued moves; readiness uses main controllers, a different collection. Multi-action budgets can defer evaluation without being forced to one action. |
| CounterAttacksPending | Request state35 before checking the end latch or firing its condition. |
| End latch unset | If RemoveOnTurnEnd is true, address TransformedUnit. Dispatch internal33/protocol32, then set the latch, then request state38. Do not decrement cooldowns yet on this normal branch. Duplicate evaluations do not repeat the condition. |

Mutations commit transactionally. Unsupported end-condition death, revive or
scripted status adaptation rejects and rolls back this component. Quit-state
filtering remains unsupported. Existing lethal attack-phase guards remain.

`TurnMachine` stores explicit current-unit/status/override/core-status, stall
tracking and state requests. `configure_native_turn_state` copies that input.
The account adapter does not yet capture all these fields and the complete
callback/state scheduler remains unfinished.

## Unique cooldown correction

`ProcessCooldowns`19B2430 processes current-owner special contexts, followed by
unique contexts tagged **uniqueability_cooldown**. Only turn-based counters
decrement; there is no extra HP predicate. Other actors, untagged uniques,
basics, leader/granted/ultimate collections and speed counters are not
decremented by this routine. The shared implementation is used by both the
existing normal turn tail and the new terminal evaluator branch.

Forty-three retained definitions carry the tag; this does not establish their
full graph/encounter support. Tests use the original raidboss unique for
cooldown behavior only. The literal at58EA720 decodes to the exact tag.
Native get_IsIdle1046DC0 references Idle-Battle, Dead Idle and Flee Idle at
5887368/5887388/5887350, with the playing-hit guard first. The verifier checks
these literals through the version39 metadata offset table. It does not treat
uninitialized runtime pointers as Strings. Driving those states is later work.

## Validation and limits

Fifteen regressions cover status/override/old-terminal/core/PvP distinctions,
readiness before status, counters, duplicate end conditions, queue settings,
multi-action budgets, reserve/main lists, transformed recipients, rollback and
connected unique cooldowns. The complete Python suite passed439 tests.

`tools/verify_journey_turn_evaluation_native.py` copies the original evaluator,
relocates metadata slots into dummy buffers and provides controlled readiness,
status/getter/stun and callback/state hooks. Original branch/loop order matched
Python in4,000 cases:1,978 waits,1,049 terminal requests,460 end conditions and
513 counter requests. Hooks replace IL2CPP/Unity callees: this validates
evaluator control flow and callback requests, not complete death, cooldown
callback execution, encounter handlers, seeded combat or account completion.
Separate original-code predicate/cooldown arithmetic verifiers remain.

No game process was accessed by the verifier; no account resources were spent.
No new live quest, keycard, Journey tier or reward is claimed. Next work remains
complete death-start/finish subscriber order and original CharacterFsm
execution, including suppressed sequences, then immediate/deferred battle
state handlers and stage carryover.
