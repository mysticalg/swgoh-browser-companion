"""Native0.41.1 encounter-end routing and guarded callback sequencing.

This component does not load opponents, execute missing callbacks, serialize
battle results or submit an outcome. It provides actual transition and player
carryover operations for a combat driver's source-backed stage handlers.
"""
from copy import deepcopy
from dataclasses import dataclass,field
from enum import IntEnum
import re


class UnsupportedStage(ValueError):pass


class Stage(IntEnum):
 END_START=42
 ZERO_ALL_SPEEDS=43
 END_ROUND=44
 RESOLVE_CUTSCENES=45
 RESET_CAMERA=46
 END_ENCOUNTER=47
 DRAW=48
 DEFEAT=49
 VICTORY=50
 STILL_BATTLING=51
 END_CINEMATICS=52
 TRANSITION_VIEW=53
 UNLOAD_OPPONENTS=54
 UNLOAD_CINEMATICS=55
 REMOVE_CONTEXT_MESSAGES=56
 UNLOAD_ENVIRONMENT=57
 LOAD_BATTLE_LAYOUT=58
 BATTLE_END_START=134


def effective_status(status,override):
 """EndEncounter19B350B..19B3558: only override2..4 has precedence."""
 if any(type(value)!=int or value not in range(6) for value in (status,override)):raise UnsupportedStage('Native encounter status/override is absent')
 return override if override in (2,3,4) else status


def encounter_parts(identifier):
 # Restrict to canonical nonnegative native identifiers. The original helper
 # also has permissive malformed/default parsing; those are not battle inputs.
 if not isinstance(identifier,str) or not re.fullmatch(r'(?:[0-9]+:)?[1-9][0-9]*',identifier):raise UnsupportedStage('Canonical native encounter identifier is required')
 parts=identifier.split(':');bucket=int(parts[0]) if len(parts)==2 else None;index=int(parts[-1])
 if index>=2147483647 or bucket is not None and bucket>2147483647:raise UnsupportedStage('Native encounter identifier exceeds supported int32 range')
 return bucket,index


def next_encounter(identifier):
 """EncounterIdHelper.GetNextEncounterIdF9C190 for canonical identifiers."""
 bucket,index=encounter_parts(identifier)
 return str(index+1) if bucket is None else f'{bucket}:{index+1}'


def encounter_counts(identifiers):
 """Validate the catalogue's native1-based contiguous bucket metadata.

 CampaignDC1424450 counts rows per bucket, not maximum index. Gaps,
 duplicates and a zero-based packet-list index cannot be silently accepted.
 """
 buckets={}
 for id in identifiers:
  bucket,index=encounter_parts(id);buckets.setdefault(bucket,[]).append(index)
 for bucket,indices in buckets.items():
  if sorted(indices)!=list(range(1,len(indices)+1)):raise UnsupportedStage('Native encounter bucket is not contiguous and one-based: '+str(bucket))
 return {bucket:len(indices) for bucket,indices in buckets.items()}


@dataclass(frozen=True)
class EndDecision:
 status:int
 state:Stage
 encounter_id:str
 continuing:bool
 process_recovery:bool


def end_decision(status,override,identifier,number_of_encounters):
 """Route at EndEncounter19B355F..19B398A, without inventing a win.

 The caller must already have executed the native end-round and common
 encounter-end callbacks. Victory increments the module's current ID even
 when that next index exceeds the final encounter count.
 """
 outcome=effective_status(status,override)
 if outcome not in (2,3,4):raise UnsupportedStage('Encounter end requires an actual terminal encounter status')
 if type(number_of_encounters)!=int or not 1<=number_of_encounters<=2147483647:raise UnsupportedStage('Native encounter count is absent')
 encounter_parts(identifier)
 if outcome==3:return EndDecision(outcome,Stage.DEFEAT,identifier,False,False)
 if outcome==4:return EndDecision(outcome,Stage.DRAW,identifier,False,False)
 following=next_encounter(identifier);_,index=encounter_parts(following)
 continuing=index<=number_of_encounters
 return EndDecision(outcome,Stage.STILL_BATTLING if continuing else Stage.VICTORY,following,continuing,True)


@dataclass
class PlayerCarryover:
 id:str
 recently_summoned:bool
 actions:int
 maximum_actions:int
 move_state:int
 bonus_moves:dict=field(default_factory=dict)
 queued_moves:list=field(default_factory=list)
 health:int|None=None
 protection:int|None=None
 speed_fill:float|None=None
 speed_overflow:float|None=None
 cooldowns:dict=field(default_factory=dict)


def clean_player_carryover(players):
 """Continue branch19B3665..19B378E and ResetBonusMovesCounter1C49DC0.

 Health, protection, meters and cooldowns are preserved here; the separately
 required ProcessEncounterRecovery callback owns recovery semantics.
 """
 if len({unit.id for unit in players})!=len(players):raise UnsupportedStage('Duplicate native player controller')
 for unit in players:
  if type(unit.recently_summoned)!=bool:raise UnsupportedStage('Native recently-summoned flag is absent')
  if any(type(value)!=int for value in (unit.actions,unit.maximum_actions,unit.move_state)):raise UnsupportedStage('Native action state is absent')
 result=deepcopy(players)
 for unit in result:
  if not unit.recently_summoned:
   unit.actions=0;unit.maximum_actions=0;unit.move_state=0;unit.bonus_moves.clear()
  unit.queued_moves.clear()
 return result


@dataclass
class EncounterEndState:
 status:int
 override:int
 encounter_id:str
 number_of_encounters:int
 stage:Stage=Stage.END_START
 round_count:int=0
 current_unit:str|None=None
 move_started:bool=False
 encounter_over:bool=False
 core_status:int=0
 decision:EndDecision|None=None
 operation_index:int=0
 waiting:str|None=None
 trace:list=field(default_factory=list)


# Callback completion advances state, matching callback1ADAFE0's captured
# currentState+1. A false completion result explicitly waits for finish().
OPERATIONS={
 Stage.END_ROUND:('end_round','battle_type_on_encounter_finish'),
 Stage.RESOLVE_CUTSCENES:('resolve_pending_effect_cutscenes',),
 Stage.RESET_CAMERA:('reset_camera_pan',),
 Stage.STILL_BATTLING:('play_contextual_messages',),
 Stage.END_CINEMATICS:('play_encounter_end_cinematics',),
 Stage.TRANSITION_VIEW:('show_encounter_transition',),
 Stage.UNLOAD_OPPONENTS:('unload_opponent_units',),
 Stage.UNLOAD_CINEMATICS:('unload_cinematics',),
 Stage.REMOVE_CONTEXT_MESSAGES:('remove_contextual_messages',),
 Stage.UNLOAD_ENVIRONMENT:('unload_environment','shutdown_battle_layout'),
}
COMMON_END=('set_encounter_over','reset_time_scale','turn_off_manual_targeting','pause_controller_encounter_end_shutdown','hide_current_unit_messaging','battle_type_on_encounter_finish')


def finish_callback(state,operation):
 if state.waiting!=operation:raise UnsupportedStage('Unexpected native stage callback completion')
 state.trace.append(dict(action='stage callback completed',stage=int(state.stage),operation=operation))
 _completed_operation(state,operation)
 state.waiting=None;state.operation_index+=1


def _completed_operation(state,name):
 if name=='set_encounter_over':state.encounter_over=True
 if name=='set_next_encounter_id':state.encounter_id=state.decision.encounter_id


def _invoke(state,operations,handlers):
 if state.waiting is not None:return False
 # Validate remaining hooks before invoking any, so missing implementation
 # never silently becomes successful stage progression.
 for name in operations[state.operation_index:]:
  if not callable(handlers.get(name)):raise UnsupportedStage('Native stage operation is not implemented: '+name)
 while state.operation_index<len(operations):
  name=operations[state.operation_index]
  if name=='clean_player_turn_state':state.round_count=0;state.current_unit=None;state.move_started=False
  done=handlers[name](state)
  if type(done)!=bool:raise UnsupportedStage('Native stage operation must report synchronous completion or pending callback: '+name)
  state.trace.append(dict(action='stage operation executed',stage=int(state.stage),operation=name,pending=not done))
  if not done:state.waiting=name;return False
  _completed_operation(state,name)
  state.operation_index+=1
 return True


def _transition(state,target):
 state.trace.append(dict(action='native stage transition',before=int(state.stage),after=int(target)))
 state.stage=target;state.operation_index=0;state.waiting=None


def advance(state,handlers,*,headless):
 """Execute one admitted native stage using actual implementation hooks.

 Missing hooks raise. Pending asynchronous hooks are never rerun or assumed
 done. No stage operation here treats a server battle result as submitted.
 """
 if type(headless)!=bool:raise UnsupportedStage('Native headless flag is absent')
 if state.stage==Stage.END_START:
  # Jump-table state42 entry19AB050 requests44, deliberately skipping43.
  _transition(state,Stage.END_ROUND);return state.stage
 if state.stage==Stage.ZERO_ALL_SPEEDS:raise UnsupportedStage('State43 is not the normal state42 path; speed-reset entry needs separate native input')
 if state.stage==Stage.END_ENCOUNTER:
  if state.operation_index<len(COMMON_END):
   if not _invoke(state,COMMON_END,handlers):return state.stage
  # These callbacks precede the native status/override read and may execute
  # battle rules. Cache the decision across later asynchronous completion.
  if state.decision is None:state.decision=end_decision(state.status,state.override,state.encounter_id,state.number_of_encounters)
  decision=state.decision
  operations=list(COMMON_END)
  if decision.process_recovery:operations+=['process_encounter_recovery','set_next_encounter_id']
  if decision.continuing:operations+=['clean_player_turn_state','play_encounter_victory_audio','encounter_ended']
  elif decision.status==3:operations+=['play_defeat_audio']
  elif decision.status==4:operations+=['play_draw_audio']
  operations+=['record_encounter_result']
  if decision.process_recovery:operations+=['dispatch_encounter_end_event']
  if not _invoke(state,operations,handlers):return state.stage
  state.encounter_over=True;state.encounter_id=decision.encounter_id
  if decision.continuing:state.round_count=0;state.current_unit=None;state.move_started=False
  _transition(state,decision.state);return state.stage
 if state.stage in (Stage.DRAW,Stage.DEFEAT,Stage.VICTORY):
  state.core_status={Stage.DRAW:3,Stage.DEFEAT:2,Stage.VICTORY:1}[state.stage]
  if state.stage==Stage.VICTORY and not _invoke(state,('process_encounter_recovery',),handlers):return state.stage
  _transition(state,Stage.BATTLE_END_START);return state.stage
 if state.stage==Stage.TRANSITION_VIEW and headless:
  _transition(state,Stage.UNLOAD_OPPONENTS);return state.stage
 if state.stage in OPERATIONS:
  if not _invoke(state,OPERATIONS[state.stage],handlers):return state.stage
  _transition(state,Stage(int(state.stage)+1));return state.stage
 if state.stage==Stage.LOAD_BATTLE_LAYOUT:raise UnsupportedStage('Next-encounter layout/load callback and opening-rule sequence are not implemented')
 if state.stage==Stage.BATTLE_END_START:raise UnsupportedStage('Battle-end result/record lifecycle is not implemented; no outcome is submitted')
 raise UnsupportedStage('Native stage handler is not implemented: '+str(state.stage))
