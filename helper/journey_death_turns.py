"""Native State37 dead-opening turn continuation, without account operations.

ProcessState19AAF68 -> ResetSpeedForCurrentUnit19BAB10 ->
StartPlayerUnitMove19B1B60 dead branch19B1E6A -> EvaluateTurnConditions.
The caller owns death completion, pending-state consumption and transaction.
"""
from dataclasses import dataclass,replace
from journey_lifecycle import pending_state

class UnsupportedDeathTurn(ValueError):pass

@dataclass(frozen=True)
class TurnBoundaryProfile:
 """Explicit actual controller/layout state for synchronous State40/41.

 NoOpBattleView alone proves neither the cinematic controller identity nor
 the layout camera state. An actual panned camera needs its async callback.
 """
 cinematic_controller:str
 layout_type:str
 pivot_assigned:bool
 pivot_native_alive:bool
 camera_panned:bool
 headless_mode:bool

 def validate(self):
  if self.cinematic_controller!='BattleCinematicNoOpController' or self.layout_type!='BattleLayout':raise UnsupportedDeathTurn('Explicit native cinematic/layout implementation is required')
  if any(type(value)!=bool for value in (self.pivot_assigned,self.pivot_native_alive,self.camera_panned,self.headless_mode)):raise UnsupportedDeathTurn('Actual native camera/headless observations are required')

def finish_turn_boundary(machine,profile):
 """Actual synchronous State40/41 branches, not a guessed frame shortcut."""
 if not isinstance(profile,TurnBoundaryProfile):raise UnsupportedDeathTurn('Native turn-boundary profile is absent')
 profile.validate()
 if pending_state(machine)==40:
  #19B2C80 queries BattleCinematicNoOpController.slot8 -> C4F200=false;
  #19B2E23 invokes1ADAFE0, which requests currentState+1 (41).
  machine.next_state=41;return
 if pending_state(machine)!=41:raise UnsupportedDeathTurn('Native cutscene/camera boundary is not pending')
 #BattleLayout.ResetCameraPan1235B90 synchronously invokes its callback only
 #for null pivot, null Unity native pointer or cameraPanned=false.
 if profile.pivot_assigned and profile.pivot_native_alive and profile.camera_panned:raise UnsupportedDeathTurn('Native panned-camera asynchronous completion is required')
 if type(machine.core_status)!=int or machine.core_status not in (0,1,2,3):raise UnsupportedDeathTurn('Native core battle status is absent')
 if machine.core_status:machine.next_state=14 #1ADB610.
 else:
  if profile.headless_mode:machine.skip_frame_on_next_update=True
  machine.next_state=29 #1ADB580; not a RoundStarted callback.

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
