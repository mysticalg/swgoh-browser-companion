"""Transactional native State30 binding to real clock/evaluator state.

The verified normal selector does not yet construct the optional displayed
turn-order forecast. This admission requires that native feature to be locked.
Priority queues, asynchronous views and resumed state keep their own guards.
"""
from copy import deepcopy
import journey_speed_stage as stage
from journey_lifecycle import pending_state,consume_state

class UnsupportedSpeedRuntime(ValueError):pass

def configure_speed_runtime(runtime,*,turn_order,version):
 if type(turn_order)!=list or turn_order or type(version)!=int or not -(1<<31)<=version<1<<31:
  raise UnsupportedSpeedRuntime('Actual fresh native turn-order list and version are required')
 runtime.native_speed_turn_order=stage.NativeTurnOrder(deepcopy(turn_order),version)

def advance_round_start_state(runtime,profile,*,subscribers):
 """State29: actual priority-only RoundStarted, then request State30."""
 profile.validate()
 if subscribers!=('BattleConditionPriorityController.OnRoundStarted',):
  raise UnsupportedSpeedRuntime('The actual RoundStarted subscriber set is not supported')
 machine=runtime.turn_machine
 if machine is None or pending_state(machine)!=29 or machine.immediate_state is not None or machine.has_quit:
  raise UnsupportedSpeedRuntime('Actual pending native round-start State29 is required')
 if machine.skip_frame_on_next_update:
  raise UnsupportedSpeedRuntime('Native next-update frame skip must finish before State29')
 if runtime.round_state.started or runtime.round_state.move_started or runtime._pending_death_lifecycle():
  raise UnsupportedSpeedRuntime('Previous native turn/death work must finish before State29')
 shadow=runtime._copy();shadow._event_budget=4096
 from journey_combat import SeededAbilityDecisions,UnsupportedCombat
 if shadow.native_rng is None:raise UnsupportedSpeedRuntime('Native battle RNG is required')
 shadow._active_tape=SeededAbilityDecisions(shadow.native_rng,shadow.trace)
 consume_state(shadow.turn_machine)
 shadow._emit(3)
 if shadow._pending_death_lifecycle():raise UnsupportedCombat('Round-start death ordering is not implemented')
 shadow.round_state.started=True;shadow.turn_machine.next_state=30;shadow._active_tape=None
 shadow.trace.append(dict(action='native round-start State29 executed',nextState=30,timerExecuted=False,wholeBattleComplete=False))
 runtime.__dict__.update(shadow.__dict__)
 return dict(state=29,nextState=30)

def advance_speed_state(runtime,profile,*,evaluation):
 """Consume pending State30 using current native units, RNG and cooldowns.

 No actor, effect outcome or victory is supplied. Terminal status is left at
 the requested real encounter-end boundary; this does not send a result.
 """
 profile.validate()
 if not profile.turn_order_feature_locked:
  raise UnsupportedSpeedRuntime('Native displayed turn-order forecast is not implemented')
 machine=runtime.turn_machine
 if machine is None or pending_state(machine)!=30 or machine.immediate_state is not None or machine.has_quit:
  raise UnsupportedSpeedRuntime('Actual pending native speed State30 is required')
 if not isinstance(getattr(runtime,'native_speed_turn_order',None),stage.NativeTurnOrder):
  raise UnsupportedSpeedRuntime('Configure actual fresh speed-stage fields first')
 if runtime.native_targeting is None or runtime.native_rng is None:
  raise UnsupportedSpeedRuntime('Native main-unit membership and RNG are required')
 if not runtime.round_state.started:
  raise UnsupportedSpeedRuntime('Native round-start conditions must run before State30')
 shadow=runtime._copy();machine=shadow.turn_machine;consume_state(machine)
 order=shadow.native_speed_turn_order
 shadow._event_budget=4096
 from journey_combat import SeededAbilityDecisions
 shadow._active_tape=SeededAbilityDecisions(shadow.native_rng,shadow.trace)
 def unit(id):
  u=shadow.units[id]
  return stage.SpeedStageUnit(id,u.health,u.fled,0 if u.side=='player' else 1)
 def evaluate(actual):
  inputs=evaluation(shadow) if callable(evaluation) else evaluation
  if type(inputs)!=dict:raise UnsupportedSpeedRuntime('Actual native evaluator inputs are required')
  shadow._evaluate_turn_conditions(**inputs)
 def select(items):
  chosen=shadow.select_turn(native_rolls=True)
  # select_turn is itself transactional. Rebind the wrapper's references to
  # its committed copies before native callbacks continue.
  machine.__dict__.update(shadow.turn_machine.__dict__);shadow.turn_machine=machine
  shadow.native_speed_turn_order=order
  return unit(chosen['unit'])
 def request(actual,next_state):
  actual.next_state=next_state
  shadow.trace.append(dict(action='native speed state requested',state=next_state))
 def event(number):shadow.trace.append(dict(action='native no-op game event',eventId=number))
 receipt=stage.process_unit_speed(profile,machine,
  [unit(id) for id in shadow.native_targeting.members['player']],order,
  evaluate=evaluate,process_speed=select,
  set_turn_order=lambda items:None, # Unreachable with validated locked feature.
  send_game_event=event,
  show_current_messaging=lambda u:shadow.trace.append(dict(action='native no-op show current messaging',unit=u.id)),
  notify_speed_processed=lambda:shadow.trace.append(dict(action='native simulation speed-processed boundary')),
  request_state=request)
 shadow._active_tape=None
 shadow.trace.append(dict(action='native speed State30 executed',**receipt,wholeBattleComplete=False))
 runtime.__dict__.update(shadow.__dict__)
 return receipt
