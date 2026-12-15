"""Actual character-PvE State44 binding; no account transport or win setup."""
from dataclasses import dataclass
import journey_round_end_stage as end
from journey_lifecycle import pending_state,consume_state
import coliseum_records as native_records

if 'UnsupportedEncounterEnd' not in globals():
 class UnsupportedEncounterEnd(ValueError):pass

_previous_pve_finish_profile=globals().get('PveFinishProfile')

@dataclass(frozen=True)
class PveFinishProfile:
 module_type:str
 view_type:str
 timer_source:int # Original BattleTimerSourceEnum:0 undefined,1 mission,2 encounter.
 time_ran_out:bool

 def validate(self):
  if self.module_type!='BattleControllerPveModule' or self.view_type!='NoOpBattleView':
   raise UnsupportedEncounterEnd('Actual ordinary PvE module and no-op view are required')
  if type(self.timer_source)!=int or self.timer_source not in (0,1,2) or type(self.time_ran_out)!=bool:
   raise UnsupportedEncounterEnd('Native timer-source and timeout fields are required')

if _previous_pve_finish_profile is not None:
 _previous_pve_finish_profile.validate=PveFinishProfile.validate
 PveFinishProfile=_previous_pve_finish_profile
del _previous_pve_finish_profile

def pve_encounter_finish(runtime,profile,*,stop_timer=None):
 """OnEncounterFinish1991E30: do not invent a generic empty callback."""
 profile.validate()
 if not profile.time_ran_out and profile.timer_source==2:
  if not callable(stop_timer):raise UnsupportedEncounterEnd('Actual encounter-timer StopTimer operation is required')
  stop_timer(runtime)
  runtime.trace.append(dict(action='native no-op HideTimerLabel'))
 runtime.trace.append(dict(action='native PvE OnEncounterFinish executed',timerSource=profile.timer_source,timeRanOut=profile.time_ran_out))

def advance_character_round_end(runtime,round_profile,finish_profile=None,*,record_index,recording,
                                battle_start_time=None,read_timestamp=None,add_round_record=None,stop_timer=None):
 """Real EndRound at State39 or44; only44 calls PvE encounter finish.

 Record fields/filter are explicit actual inputs. A true filter requires real
 timestamps and record storage. Unsupported callbacks roll back this stage.
 """
 round_profile.validate()
 if round_profile.combat_type!=1:raise UnsupportedEncounterEnd('This binding covers character encounter cleanup')
 if type(recording)!=bool:raise UnsupportedEncounterEnd('Actual round-record filter is required')
 if recording and (not callable(read_timestamp) or not callable(add_round_record)):
  raise UnsupportedEncounterEnd('Actual timestamp and round-record callbacks are required')
 machine=runtime.turn_machine
 if machine is None or pending_state(machine) not in (39,44) or machine.immediate_state is not None or machine.has_quit:
  raise UnsupportedEncounterEnd('Actual pending ordinary round-end State39/44 is required')
 phase=pending_state(machine)
 if phase==44:
  if not isinstance(finish_profile,PveFinishProfile):raise UnsupportedEncounterEnd('Actual PvE encounter-finish profile is required')
  finish_profile.validate()
  if not finish_profile.time_ran_out and finish_profile.timer_source==2 and not callable(stop_timer):
   raise UnsupportedEncounterEnd('Actual encounter-timer StopTimer operation is required')
 elif runtime.round_state.pending_owner!=machine.current_unit:
  raise UnsupportedEncounterEnd('Native completed turn tail must precede normal State39')
 if runtime._pending_death_lifecycle():raise UnsupportedEncounterEnd('Complete actual native death callbacks before State44')
 if runtime.native_targeting is None or runtime.native_rng is None:
  raise UnsupportedEncounterEnd('Native main-controller membership and RNG are required')
 shadow=runtime._copy();shadow._event_budget=4096;consume_state(shadow.turn_machine)
 from journey_combat import SeededAbilityDecisions
 shadow._active_tape=SeededAbilityDecisions(shadow.native_rng,shadow.trace)
 rs=shadow.round_state
 recorder=getattr(shadow,'native_recording',None)
 if recorder is not None:
  if not isinstance(recorder,native_records.NativeRecorder):raise UnsupportedEncounterEnd('Actual native shared record controller is unavailable')
  recorder.validate()
  if recording or recorder.logging_flags['LogRoundIncrementedRecordsToServer']:
   raise UnsupportedEncounterEnd('Enabled round-record capture requires its native callback owner')
  record_index=recorder.record_index
 state=end.RoundEndState(rs.turn_count,rs.player_turn_count,rs.opponent_turn_count,rs.move_started,record_index,battle_start_time)
 def unit(id):
  u=shadow.units[id]
  return end.RoundEndUnit(shadow._statistics_unit(id).unit_id,0 if u.side=='player' else 1,u.unload_on_turn_end,u.remove_on_turn_end)
 members=[unit(id) for side in ('player','opponent') for id in shadow.native_targeting.members[side]]
 current=None if machine.current_unit is None else unit(machine.current_unit)
 def sync():
  rs.turn_count=state.turn_count;rs.player_turn_count=state.player_turn_count;rs.opponent_turn_count=state.opponent_turn_count
  rs.move_started=state.move_started;shadow.native_round_record_index=state.record_index
 def dispatch(event,associated):
  sync();shadow._emit(event,associated)
  if shadow._pending_death_lifecycle():raise UnsupportedEncounterEnd('Round-end death continuation is not implemented')
 def unsupported_cleanup(unit):raise UnsupportedEncounterEnd('Actual round-end controller removal/unload is not implemented')
 def should_log_round():
  sync()
  if recorder is not None:
   #EndRound19B29B3 increments the shared record index even when the native
   #headless domain/server filter suppresses RoundIncremented. The leaf's
   #separate captured state sees the same one increment before conditions.
   recorder.invoke('BattleRoundIncrementedRecordDO')
   return False
  return recording
 result=end.end_round(round_profile,state,end.RoundEndContext(current,members),
  should_log_round=should_log_round,
  read_timestamp=read_timestamp or (lambda:None),add_round_record=(lambda record:add_round_record(shadow,record)) if recording else (lambda record:None),
  dispatch_condition=dispatch,unload_unit=unsupported_cleanup,remove_unit=unsupported_cleanup)
 sync();rs.started=False;rs.pending_owner=None;rs.turn_owner=None;rs.selected_owner=None;rs.clock_advanced=False
 if recorder is not None:shadow.native_round_record_index=recorder.record_index
 if phase==44:pve_encounter_finish(shadow,finish_profile,stop_timer=stop_timer)
 next_state=45 if phase==44 else 40
 shadow.turn_machine.next_state=next_state;shadow._active_tape=None
 shadow.trace.append(dict(action=f'native encounter State{phase} executed',nextState=next_state,wholeBattleComplete=False,**result))
 runtime.__dict__.update(shadow.__dict__)
 return result

def advance_encounter_round_end(runtime,round_profile,finish_profile,**options):
 if runtime.turn_machine is None or pending_state(runtime.turn_machine)!=44:
  raise UnsupportedEncounterEnd('Actual pending ordinary State44 is required')
 return advance_character_round_end(runtime,round_profile,finish_profile,**options)

def advance_encounter_presentation(runtime,boundary):
 """States45/46: actual no-op cutscene and synchronous camera branches.

 ResolvePendingEffectCutscenes19B2C80 is shared with State40. State46 uses
 a plain captured+1 callback, unlike State41's special headless frame yield.
 """
 from journey_death_turns import TurnBoundaryProfile
 if not isinstance(boundary,TurnBoundaryProfile):raise UnsupportedEncounterEnd('Actual native cinematic/layout profile is required')
 boundary.validate()
 machine=runtime.turn_machine
 if machine is None or pending_state(machine) not in (45,46) or machine.immediate_state is not None or machine.has_quit:
  raise UnsupportedEncounterEnd('Actual pending encounter presentation State45/46 is required')
 phase=pending_state(machine)
 if phase==46 and boundary.pivot_assigned and boundary.pivot_native_alive and boundary.camera_panned:
  raise UnsupportedEncounterEnd('Native panned-camera asynchronous completion is required')
 shadow=runtime._copy();shadow.turn_machine.next_state=phase+1
 shadow.trace.append(dict(action=f'native encounter State{phase} executed',nextState=phase+1,wholeBattleComplete=False))
 runtime.__dict__.update(shadow.__dict__)
 return dict(state=phase,nextState=phase+1)
