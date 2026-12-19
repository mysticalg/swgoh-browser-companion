"""Native encounter predicates, separate from unimplemented FSM scheduling.

Build0.41.1: UpdateEncounterStatus19B8B80, predicate1AD8CA0,
AllUnitsIdleOrDestroyed1D80750, PvE timeout1991ED0/Conquest185A570.
These leaves neither finish death animations nor advance/submit an encounter.
"""
from dataclasses import dataclass
from enum import IntEnum
from journey_damage import f32

class UnsupportedLifecycle(ValueError):pass

@dataclass
class MaterializeCompletion:
 """MaterializeTweenAction.OnFinished1394100 renderer callback reducer."""
 remaining:int

 def begin(self,restore_vfx):
  # OnEnter1392DA7 restores previous VFX first, then resets the counter.
  restore_vfx();self.remaining=0

 def registered(self,started):
  # Materialize launch1209040 returns bool; failed launches do not count.
  boolean(started,'renderer launch result')
  if started:self.remaining=(self.remaining+1+(1<<31))%(1<<32)-(1<<31)

 def renderer_finished(self,restore_vfx,emit_event=None):
  if type(self.remaining)!=int or not -(1<<31)<=self.remaining<(1<<31):raise UnsupportedLifecycle('Native renderer count is absent')
  self.remaining=(self.remaining-1+(1<<31))%(1<<32)-(1<<31)
  if self.remaining<=0:
   restore_vfx()
   if emit_event is not None:emit_event()

 def renderer_stopped(self,restore_vfx):
  # OnStopped13940E0 decrements/restores but never emits OnFinishedEvent.
  if type(self.remaining)!=int or not -(1<<31)<=self.remaining<(1<<31):raise UnsupportedLifecycle('Native renderer count is absent')
  self.remaining=(self.remaining-1+(1<<31))%(1<<32)-(1<<31)
  if self.remaining<=0:restore_vfx()

@dataclass
class NativeWait:
 """PlayMaker Wait E33790/E33850; supplied clock values, no wall-clock guess."""
 real_time:bool=False
 start:float=0
 timer:float=0
 finished:bool=False

 def enter(self,duration,now,on_finish,on_event):
  duration=f32(duration)
  if duration<=0:
   # OnEnter sends its configured event BEFORE Finish; OnUpdate reverses it.
   if on_event is not None:on_event()
   on_finish();self.finished=True
  else:self.start=f32(now);self.timer=0.0;self.finished=False

 def update(self,duration,now,delta,on_finish,on_event):
  if self.finished:raise UnsupportedLifecycle('Native wait already finished')
  boolean(self.real_time,'real-time wait flag')
  self.timer=f32(f32(now)-self.start) if self.real_time else f32(self.timer+f32(delta))
  if self.timer>=f32(duration):
   on_finish();self.finished=True
   if on_event is not None:on_event()

class EncounterStatus(IntEnum):
 NOT_STARTED=0
 IN_PROGRESS=1
 VICTORY=2
 DEFEAT=3
 DRAW=4
 RETREAT=5

@dataclass
class TurnMachine:
 # Fresh native fields unless explicitly supplied from an observed fixture.
 # immediate_state records a requested ChangeState, whose handler is not yet
 # implemented. It blocks another evaluation instead of claiming a stage ran.
 current_unit:str|None
 status:int=0
 override:int=0
 core_status:int=0
 last_unit:str|None=None
 unit_timer:float=0
 next_state:int=0
 immediate_state:int|None=None
 has_quit:bool=False
 skip_frame_on_next_update:bool=False
 current_state:int=0
 processing_state:int|None=None # Python callback scope, not an extra native field.
 loop_suspended:bool=False
 victory_star_override:int=0 # BattleFsmController._encounterVictoryStarOverride+8C.

def pending_state(machine):
 if machine.processing_state is not None:
  if machine.current_state!=machine.processing_state:raise UnsupportedLifecycle('Native dispatch scope does not match the current state')
  return machine.processing_state
 return machine.next_state

def consume_state(machine):
 # The source update loop writes WAIT1 before ChangeState; direct component
 # calls have no surrounding loop and retain their previous idle sentinel.
 if machine.processing_state is None:machine.next_state=0

@dataclass
class CharacterDeathState:
 """Recovered CharacterFsm event path; timing/completions remain external.

 Calls are made at state entry. Suppressed sequences enter Dead Idle in the
 same event dispatch; animated sequences require their actual finish events.
 This does not implement the complete UnitDeathStarted/Finished callbacks.
 """
 state:str='Idle-Battle'
 started:bool=False
 finished:bool=False

 def play_death(self,play_sequence,on_started,on_finished):
  boolean(play_sequence,'death-sequence flag')
  if self.started:raise UnsupportedLifecycle('Character death sequence already started')
  self.state='Start Death';self.started=True;on_started()
  self.state='Check Play Death'
  if play_sequence:self.state='Play Death'
  else:self._dead_idle(on_finished)

 def _dead_idle(self,on_finished):
  # Active state changes before UnitFsmAction(actionType1) calls back.
  self.state='Dead Idle';on_finished();self.finished=True

 def event(self,event,on_finished):
  if self.state=='Play Death' and event=='FINISHED':self.state='Play Death Fade'
  elif self.state=='Play Death Fade' and event=='MaterializeFinished':self._dead_idle(on_finished)
  else:raise UnsupportedLifecycle('Unexpected character death event/state')

@dataclass
class CharacterDeathWaits:
 """Connect the template's two scaled Wait actions to character events.

 Durations are explicit per-unit inputs. One active action updates per call;
 newly entered waits do not inherit an earlier state's accumulated delta.
 Renderer/tween completion and full callback scheduling remain separate.
 """
 character:CharacterDeathState
 wait_duration:float
 fade_duration:float
 wait:NativeWait|None=None

 def enter(self,now,on_finished):
  if self.wait is not None:raise UnsupportedLifecycle('Character wait already entered')
  self._enter(now,on_finished)

 def _enter(self,now,on_finished):
  state=self.character.state
  if state not in ('Play Death','Play Death Fade'):raise UnsupportedLifecycle('Character state has no death wait')
  self.wait=NativeWait()
  duration=self.wait_duration if state=='Play Death' else self.fade_duration
  self.wait.enter(duration,now,lambda:None,lambda:self._completed(state,now,on_finished))

 def _completed(self,state,now,on_finished):
  self.character.event('FINISHED' if state=='Play Death' else 'MaterializeFinished',on_finished)
  self.wait=None
  if self.character.state=='Play Death Fade':self._enter(now,on_finished)

 def update(self,now,delta,on_finished):
  if self.wait is None:raise UnsupportedLifecycle('No active character death wait')
  state=self.character.state
  duration=self.wait_duration if state=='Play Death' else self.fade_duration
  self.wait.update(duration,now,delta,lambda:None,lambda:self._completed(state,now,on_finished))

def status(value):
 if not isinstance(value,EncounterStatus) and type(value)!=int:raise UnsupportedLifecycle('Native encounter status is absent')
 try:return EncounterStatus(value)
 except ValueError as error:raise UnsupportedLifecycle('Unknown native encounter status') from error

def death_finished_turn_decision(machine,unit,unit_health,awaiting_opening):
 """BattleFsmController.UnitDeathFinished19BAB80 before idle evaluation."""
 if unit is None or machine is None or unit!=machine.current_unit:return None
 if status(machine.status) in (2,3,4) or status(machine.override) in (2,3,4):return None
 if not boolean(awaiting_opening,'awaiting-opening flag'):return None
 if type(unit_health)!=int:raise UnsupportedLifecycle('Native unit health is absent')
 return 'trigger_turn_started' if unit_health>0 else 37

def boolean(value,name):
 if type(value)!=bool:raise UnsupportedLifecycle('Native '+name+' is absent')
 return value

def health(unit):
 if unit is None or type(unit.health)!=int:raise UnsupportedLifecycle('Native unit health is absent')
 return unit.health

def progress_complete(unit):
 # Native TrueForAll predicate does not test deployed, selectable, alive,
 # summon status or view animation. Preserve its short-circuit order.
 if unit is None:raise UnsupportedLifecycle('Native unit controller is absent')
 if boolean(unit.fled,'fled flag') or health(unit)<=0:return True
 return not boolean(unit.death_required_for_encounter,'required-for-progress flag')

def update_status(current,module,player,opponent):
 """UpdateEncounterStatus after its battle-type module hook has returned.

 Both lists must be native *main* lists, not every registered controller.
 The module is not called by the native method for a non-progress current
 status. Its returned VICTORY/DEFEAT overrides precede all unit predicates.
 """
 current=status(current)
 if current!=EncounterStatus.IN_PROGRESS:return current
 module=status(module)
 if module in (EncounterStatus.VICTORY,EncounterStatus.DEFEAT):return module
 player_done=all(progress_complete(u) for u in player)
 opponent_done=all(progress_complete(u) for u in opponent)
 if opponent_done:return EncounterStatus.VICTORY
 if player_done:return EncounterStatus.DEFEAT
 return EncounterStatus.DRAW if module==EncounterStatus.DRAW else EncounterStatus.IN_PROGRESS

def pve_timeout_status(current,opponent,*,time_ran_out):
 """Shared verified PvE/Conquest timer rule, not a rule for every game mode.

 Summon/transformation and UnitClass are explicit native fields. In
 particular, UnitClass is not guessed from a protocol squad role.
 """
 current=status(current)
 if not boolean(time_ran_out,'timer state'):return current
 for unit in opponent:
  if health(unit)<=0:continue
  if boolean(unit.summoned,'summoned flag') and not boolean(unit.transformed,'transformed flag'):continue
  if type(unit.unit_class)!=int or unit.unit_class not in (0,1):raise UnsupportedLifecycle('Native UnitClass is absent')
  if unit.unit_class!=1:return EncounterStatus.DEFEAT
 return EncounterStatus.VICTORY

@dataclass(frozen=True)
class ViewState:
 # Nullable controller's underlying FSM may be absent. Otherwise IsIdle
 # precedes IsDestroyed. Neither observation is inferred from zero HP.
 fsm_present:bool
 idle:bool|None=None
 destroyed:bool|None=None

def view_from_fsm_state(*,fsm_present,state_name,destroyed,playing_hit):
 """Original IsIdle1046DC0 uses state names, not callback-completion flags."""
 if type(fsm_present)!=bool:raise UnsupportedLifecycle('Actual underlying FSM presence is required')
 if not fsm_present:return ViewState(False)
 if not isinstance(state_name,str) or not state_name:raise UnsupportedLifecycle('Actual current underlying FSM state name is required')
 if type(destroyed)!=bool:raise UnsupportedLifecycle('Actual native destroyed state is required')
 if type(playing_hit)!=bool:raise UnsupportedLifecycle('Actual native playing-hit latch is required')
 return ViewState(True,not playing_hit and state_name in ('Idle-Battle','Dead Idle','Flee Idle'),destroyed)

def all_idle_or_destroyed(player,opponent,views):
 for unit in (*player,*opponent):
  view=views.get(unit.id)
  if not isinstance(view,ViewState):raise UnsupportedLifecycle('Observed native view state is absent: '+unit.id)
  if not boolean(view.fsm_present,'FSM presence'):continue
  if boolean(view.idle,'idle state'):continue
  if not boolean(view.destroyed,'destroyed state'):return False
 return True

def encounter_may_proceed(player,opponent,views,*,shutdown,current_status,current_unit,portrait_animating):
 """Source-backed readiness gate with supplied observed view state."""
 if boolean(shutdown,'shutdown state') or status(current_status)==EncounterStatus.NOT_STARTED:return False
 if not all_idle_or_destroyed(player,opponent,views):return False
 if current_unit is None:return False
 return not boolean(portrait_animating,'portrait animation state')
