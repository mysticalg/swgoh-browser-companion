"""Native queued-state pump19A9B30, with explicit functional state handlers.

Byte80 is an observed loop-suspension gate, not inferred from renderer state.
The diagnostic tail19B7440 is admitted only with config byte1CD disabled.
No real game/account transport or fabricated callback completion lives here.
An explicit inspection boundary stops before dispatch without changing the
native queued state, suspension flag or frame-yield flag.
"""
class UnsupportedUpdate(ValueError):pass

def enter_encounter_end(runtime):
 """Execute the real pending immediate State42 handler19AB050 -> queue44.

 Direct ChangeState does not perform the queued loop's current-state104
 write. Do not zero meters, bypass death callbacks or run State44 here.
 """
 machine=runtime.turn_machine
 if machine is None or machine.immediate_state!=42 or machine.processing_state is not None or machine.has_quit:
  raise UnsupportedUpdate('Actual pending ordinary encounter-end State42 is required')
 if machine.status not in (2,3,4) and machine.override not in (2,3,4):
  raise UnsupportedUpdate('Encounter end requires a real terminal status')
 if runtime._pending_death_lifecycle():raise UnsupportedUpdate('Finish actual native death callbacks before encounter end')
 shadow=runtime._copy();shadow.turn_machine.immediate_state=None;shadow.turn_machine.next_state=44
 shadow.trace.append(dict(action='native immediate encounter-end State42 executed',nextState=44,wholeBattleComplete=False))
 runtime.__dict__.update(shadow.__dict__)
 return dict(state=42,nextState=44)

def advance_update(runtime,*,loop_suspended,diagnostics_enabled,process_state,max_states=1024,stop_before_states=()):
 if type(stop_before_states) is not tuple or any(type(state) is not int or not 2<=state<(1<<31) for state in stop_before_states) or len(stop_before_states)!=len(set(stop_before_states)):
  raise UnsupportedUpdate('Explicit unique native inspection-boundary states are required')
 if type(loop_suspended)!=bool or type(diagnostics_enabled)!=bool:
  raise UnsupportedUpdate('Actual native loop gate and diagnostic configuration are required')
 if diagnostics_enabled:raise UnsupportedUpdate('Native enabled diagnostic tail is not implemented')
 if not callable(process_state):raise UnsupportedUpdate('Functional native state dispatcher is required')
 if type(max_states)!=int or not 1<=max_states<=100000:
  raise UnsupportedUpdate('A bounded native state-dispatch limit is required')
 machine=runtime.turn_machine
 if machine is None or machine.immediate_state is not None or machine.processing_state is not None:
  raise UnsupportedUpdate('An ordinary nonrecursive native queued update is required')
 shadow=runtime._copy();shadow.turn_machine.loop_suspended=loop_suspended;executed=[];yielded=False;boundary=None
 while True:
  machine=shadow.turn_machine
  if type(machine.next_state)!=int or not -(1<<31)<=machine.next_state<1<<31:
   raise UnsupportedUpdate('Native queued state is not signed int32')
  if type(machine.loop_suspended)!=bool:raise UnsupportedUpdate('Native live loop-suspension flag is absent')
  if machine.loop_suspended or machine.next_state in (0,1):break
  if machine.next_state in stop_before_states:
   boundary=machine.next_state;break
  if len(executed)>=max_states:raise UnsupportedUpdate('Native state update did not settle within the dispatch limit')
  state=machine.next_state;machine.current_state=state;machine.next_state=1;machine.processing_state=state
  process_state(shadow,state)
  machine=shadow.turn_machine
  if machine.current_state!=state or machine.processing_state!=state:
   raise UnsupportedUpdate('State handler replaced the current native dispatch scope')
  machine.processing_state=None;executed.append(state)
  if machine.immediate_state is not None:
   # Leave genuine immediate ChangeState work visible for its own executor.
   break
  if machine.skip_frame_on_next_update:
   machine.skip_frame_on_next_update=False;yielded=True;break
 shadow.trace.append(dict(action='native queued update completed',states=executed,yieldedFrame=yielded,nextState=shadow.turn_machine.next_state,wholeBattleComplete=False))
 result=dict(states=executed,yieldedFrame=yielded,nextState=shadow.turn_machine.next_state)
 if boundary is not None:
  result['inspectionBoundary']=boundary
  shadow.trace.append(dict(action='native queued update inspection boundary',pendingState=boundary,nativeFrameYield=False,wholeBattleComplete=False))
 runtime.__dict__.update(shadow.__dict__)
 return result
