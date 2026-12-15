"""Runtime-bound PvE retreat preparation and non-submittable terminal previews."""
from dataclasses import dataclass,field as dataclass_field
from journey_final_state import NativeBattleState
from journey_runtime_state import CAPTURE_FIELDS,capture_runtime_state
from journey_results import UnsupportedResult,native_outcome
from journey_wire import encode
from protocol import field
from journey_quit_runtime import PveQuitProfile
from journey_statistics_capture import CaptureInputs,capture_statistics

_retained_finish_types={name:globals().get(name) for name in
 ('RetreatInputs','TerminalFinishInputs','TerminalFinishPreview')}

def _retain_finish_type(current):
 previous=_retained_finish_types[current.__name__]
 if previous is None:return current
 if tuple(previous.__dataclass_fields__)!=tuple(current.__dataclass_fields__):
  raise RuntimeError('Retained native finish schema changed: '+current.__name__)
 for name,descriptor in vars(current).items():
  if name not in ('__dict__','__weakref__','__setattr__','__delattr__'):setattr(previous,name,descriptor)
 return previous

@_retain_finish_type
@dataclass(frozen=True)
class RetreatInputs:
 state: NativeBattleState
 statistics: dict
 rounds: tuple
 records: tuple
 raid_scores: tuple
 progress: int
 timed_out: bool
 is_editor: bool
 crash_recovery: bool
 pending_operations: tuple
 statistics_inputs: CaptureInputs
 state_inputs: dict

def _validate_finish_capture(runtime,inputs):
 if not isinstance(inputs,RetreatInputs) or not isinstance(inputs.state,NativeBattleState):raise UnsupportedResult('Explicit captured native finish inputs are required')
 if type(inputs.pending_operations) is not tuple or inputs.pending_operations:raise UnsupportedResult('Finish capture still has pending operations')
 if type(inputs.rounds) is not tuple or type(inputs.records) is not tuple:raise UnsupportedResult('Explicit ordered round/record captures are required')
 if type(inputs.raid_scores) is not tuple or inputs.raid_scores:raise UnsupportedResult('Ordinary PvE requires an explicitly captured empty raid-score list')
 if any(type(value) is not bool for value in (inputs.timed_out,inputs.is_editor,inputs.crash_recovery)):raise UnsupportedResult('Explicit native finish flags are required')
 if inputs.timed_out or inputs.is_editor or inputs.crash_recovery:raise UnsupportedResult('Only ordinary non-timeout non-recovery finish is admitted')
 if type(inputs.progress) is not int or not -(1<<31)<=inputs.progress<(1<<31):raise UnsupportedResult('Actual native signed progress value is required')
 if type(inputs.statistics) is not dict:raise UnsupportedResult('Complete captured statistics are required')
 if not isinstance(inputs.statistics_inputs,CaptureInputs):raise UnsupportedResult('Actual native statistics capture inputs are required')
 # Rebuild every count from the runtime observers, not only ability/effect tags.
 # Category deaths/kills, damage, healing, turns and squad/streak counts must
 # all describe the same completed callbacks as the outgoing statistics.
 expected=capture_statistics(runtime,inputs.statistics_inputs)
 if inputs.statistics!=expected:raise UnsupportedResult('Finish statistics differ from executed native combat checkpoints')
 if type(inputs.state_inputs) is not dict or set(inputs.state_inputs)!=CAPTURE_FIELDS:raise UnsupportedResult('Complete runtime-bound native factory inputs are required')
 expected_state=capture_runtime_state(runtime,**inputs.state_inputs)
 if inputs.state!=expected_state:raise UnsupportedResult('Finish unit state differs from actual runtime controller capture')


def prepare_retreat(runtime,inputs,*,profile):
 """Wire composition is not independent admission of a complete battle engine."""
 if not isinstance(profile,PveQuitProfile):raise UnsupportedResult('Captured ordinary PvE quit profile is required')
 profile.validate()
 machine=runtime.turn_machine
 if machine is None or not machine.has_quit or machine.next_state!=121 or machine.status!=1 or machine.override not in (0,1) or native_outcome(machine.status,machine.override)!=2:
  raise UnsupportedResult('Actual pending ordinary PvE retreat is required')
 _validate_finish_capture(runtime,inputs)
 # Native proto outcomes differ from internal outcomes: RETREAT is 3 here.
 envelope=encode('BattleFinishRequest',dict(battleOutcome=3,isEditor=inputs.is_editor,battleTimedOut=inputs.timed_out,type=1,appCrashRecovery=inputs.crash_recovery,progress=inputs.progress,submitResults=True,battleRound=inputs.rounds,battleRecord=inputs.records,raidScore=inputs.raid_scores))
 return envelope+field(2,inputs.state.proto(battle_type=1,won=False,pending_operations=inputs.pending_operations))+field(10,encode('BattleCriteriaStats',inputs.statistics))

def captured_retreat_builder(*,profile,capture_state_inputs,capture_statistics_inputs,capture_metadata):
 """Adapter for advance_pve_quit; capture providers must use actual inputs.

 No transport is installed and callback existence is not proof of native
 capture fidelity. Full battle admission remains the caller's responsibility.
 """
 if not isinstance(profile,PveQuitProfile):raise UnsupportedResult('Explicit native quit profile required')
 profile.validate()
 if any(not callable(callback) for callback in (capture_state_inputs,capture_statistics_inputs,capture_metadata)):raise UnsupportedResult('Functional native capture providers are required')
 required=set(RetreatInputs.__dataclass_fields__)-{'state','statistics','statistics_inputs','state_inputs'}
 def build(runtime,**flags):
  if flags!=dict(native_outcome=2,protocol_outcome=3,submit_results=True,practice_mode=False):raise UnsupportedResult('Native ordinary retreat finish flags are required')
  metadata=capture_metadata(runtime)
  if type(metadata) is not dict or set(metadata)!=required:raise UnsupportedResult('Every native finish metadata field must be captured explicitly')
  statistics_inputs=capture_statistics_inputs(runtime)
  statistics=capture_statistics(runtime,statistics_inputs)
  state_inputs=capture_state_inputs(runtime)
  if type(state_inputs) is not dict or set(state_inputs)!=CAPTURE_FIELDS:raise UnsupportedResult('Complete runtime-bound native factory inputs are required')
  state=capture_runtime_state(runtime,**state_inputs)
  inputs=RetreatInputs(state=state,state_inputs=state_inputs,statistics=statistics,statistics_inputs=statistics_inputs,**metadata)
  return prepare_retreat(runtime,inputs,profile=profile)
 return build


@_retain_finish_type
@dataclass(frozen=True)
class TerminalFinishInputs(RetreatInputs):
 """Actual ordinary terminal capture, independently rebuilt before encoding."""
 pass

@_retain_finish_type
@dataclass(frozen=True)
class TerminalFinishPreview:
 payload: bytes=dataclass_field(repr=False)
 native_outcome: int
 protocol_outcome: int
 send_state: int
 blockers: tuple
 can_submit: bool=dataclass_field(default=False,init=False)


def preview_terminal_finish(runtime,*,profile,capture_state_inputs,capture_statistics_inputs,capture_metadata,capture_record_logging_flags=None):
 """Build an offline candidate from actual terminal observers; never send it.

 This preview is deliberately not a transport-admission token. Incomplete
 encounter initialization/engine checks are reported, never silently cleared.
 """
 from journey_battle_end_runtime import PveOutcomeProfile
 from journey_lifecycle import pending_state
 if not isinstance(profile,PveOutcomeProfile):raise UnsupportedResult('Actual ordinary PvE outcome profile is required')
 profile.validate()
 if runtime.data.get('version')!='0.41.1:e3_sd4ruRxmH3SwIiNsItA':raise UnsupportedResult('Version-matched native terminal capture is required')
 if not profile.headless_mode:raise UnsupportedResult('Actual headless terminal capture is required for this path')
 if any(not callable(fn) for fn in (capture_state_inputs,capture_statistics_inputs,capture_metadata)):
  raise UnsupportedResult('Actual final-state/statistics/metadata providers are required')
 machine=runtime.turn_machine
 expected={93:(1,2,0,1),116:(2,3,1,2),110:(3,4,3,4)}
 if machine is None or machine.has_quit or machine.immediate_state is not None or pending_state(machine) not in expected:
  raise UnsupportedResult('Actual native terminal send boundary is required')
 core,route,outcome,proto=expected[pending_state(machine)]
 if type(machine.core_status) is not int or type(getattr(runtime,'native_encounter_route_status',None)) is not int or machine.core_status!=core or runtime.native_encounter_route_status!=route or native_outcome(machine.status,machine.override)!=outcome:
  raise UnsupportedResult('Native current outcome no longer matches admitted terminal route')
 blockers=getattr(runtime,'initialization_blockers',None)
 if type(blockers) is not list or any(type(item) is not str for item in blockers):
  raise UnsupportedResult('Actual remaining encounter initialization blockers must be retained')
 if runtime._active_tape is not None or runtime._event_depth or runtime._pending_death_lifecycle():raise UnsupportedResult('Terminal combat callbacks remain pending')
 shadow=runtime._copy()
 if shadow.battle_statistics is None or shadow.battle_tracking is None:raise UnsupportedResult('Actual initialized native statistics observers are required')
 # FinishBattle's statistics factory finalizes outstanding enemy-death maxima.
 shadow.battle_statistics.finalize_enemy_deaths();shadow.battle_tracking.finalize_stats()
 metadata=capture_metadata(shadow)
 required=set(TerminalFinishInputs.__dataclass_fields__)-{'state','statistics','statistics_inputs','state_inputs'}
 if type(metadata) is not dict or set(metadata)!=required:raise UnsupportedResult('Every native terminal metadata field must be captured explicitly')
 statistics_inputs=capture_statistics_inputs(shadow)
 statistics=capture_statistics(shadow,statistics_inputs)
 state_inputs=capture_state_inputs(shadow)
 if type(state_inputs) is not dict or set(state_inputs)!=CAPTURE_FIELDS:raise UnsupportedResult('Complete runtime-bound terminal state inputs are required')
 for key,attribute in (('encounter_id','native_current_encounter_id'),('battle_data_encounter_id','native_battle_data_encounter_id'),('battle_seed','native_battle_seed')):
  if not hasattr(shadow,attribute) or state_inputs[key]!=getattr(shadow,attribute):raise UnsupportedResult('Terminal factory input disagrees with retained native '+key)
 state=capture_runtime_state(shadow,**state_inputs)
 inputs=TerminalFinishInputs(state=state,state_inputs=state_inputs,statistics=statistics,statistics_inputs=statistics_inputs,**metadata)
 _validate_finish_capture(shadow,inputs)
 if inputs.rounds:raise UnsupportedResult('Nonempty terminal BattleRound translation is not implemented')
 records=()
 if inputs.records:
  if not callable(capture_record_logging_flags):raise UnsupportedResult('Actual native server record-logging flags are required')
  from journey_record_translation import translate_records
  records=translate_records(inputs.records,logging_flags=capture_record_logging_flags(shadow),version=shadow.data['version'])
 envelope=encode('BattleFinishRequest',dict(battleOutcome=proto,isEditor=inputs.is_editor,battleTimedOut=inputs.timed_out,type=1,appCrashRecovery=inputs.crash_recovery,progress=inputs.progress,submitResults=True,battleRound=inputs.rounds,battleRecord=records,raidScore=inputs.raid_scores))
 payload=envelope+field(2,state.proto(battle_type=1,won=outcome==0,pending_operations=inputs.pending_operations))+field(10,encode('BattleCriteriaStats',statistics))
 return TerminalFinishPreview(payload,outcome,proto,pending_state(machine),tuple(blockers)+('Terminal transport admission and full encounter verification are not implemented',))
