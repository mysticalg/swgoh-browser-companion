"""Native State37 dead-opening turn continuation, without account operations.

ProcessState19AAF68 -> ResetSpeedForCurrentUnit19BAB10 ->
StartPlayerUnitMove19B1B60 dead branch19B1E6A -> EvaluateTurnConditions.
The caller owns death completion, pending-state consumption and transaction.
"""
from dataclasses import replace

class UnsupportedDeathTurn(ValueError):pass

def round_cleanup_operations(combat_type,main_units,current_unit):
 """Native EndRound19B29F0..19B2B9A cleanup candidates, not removal itself.

 Main units are the captured native all-controller list. Health/death latches
 are deliberately not predicates. Ship-only asset unloading precedes optional
 current-unit removal; callers must implement those operations or guard them.
 """
 if type(combat_type)!=int or combat_type not in (1,2):raise UnsupportedDeathTurn('Native protocol combat type is unknown')
 units=list(main_units);unload=[]
 if combat_type==2:
  for unit in units:
   if type(unit.unload_on_turn_end)!=bool:raise UnsupportedDeathTurn('Native turn-end asset-unload flag is unknown')
   if unit.unload_on_turn_end:unload.append(unit.id)
 remove=None
 if current_unit is not None:
  if type(current_unit.remove_on_turn_end)!=bool:raise UnsupportedDeathTurn('Native current-unit removal flag is unknown')
  if current_unit.remove_on_turn_end:remove=current_unit.id
 return dict(unload=unload,remove=remove)

def continue_dead_opening(machine,unit,round_state,actions,*,notify_speed,hide_messaging,start_ability_view,evaluate):
 """Execute the admitted dead-current-unit handler through turn evaluation.

 UI notifications are explicit synchronous callbacks, not invented condition
 events. ``evaluate`` runs only after all native state writes. It should call
 the connected native turn evaluator, which chooses the real continuation;
 this handler never assumes that next state is38 or fabricates a turn end.
 """
 if machine is None or unit is None or machine.current_unit!=unit.id:raise UnsupportedDeathTurn('Native dead current unit is absent')
 if type(unit.health)!=int or unit.health>0:raise UnsupportedDeathTurn('State37 dead-opening continuation requires nonpositive native health')
 action=actions.get(unit.id)
 if action is None or not action.awaiting_opening:raise UnsupportedDeathTurn('Native opening-move death was already consumed or is absent')
 if not all(callable(fn) for fn in (notify_speed,hide_messaging,start_ability_view,evaluate)):raise UnsupportedDeathTurn('Native continuation callbacks are required')
 #19BAB34 sets fill/notifies view;19BAB50 resets overflow afterward.
 unit.speed_fill=0.0;notify_speed(unit)
 unit.speed_overflow=0.0
 #19B1C1E precedes messaging/view callbacks, then19B1D1F stores last unit.
 round_state.move_started=True
 hide_messaging();start_ability_view()
 machine.last_unit=unit.id
 #19B1E75 clears AwaitingOpeningMove before evaluator19B1E7F.
 actions[unit.id]=replace(action,awaiting_opening=False)
 return evaluate()
