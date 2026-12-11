"""Compose captured ordinary PvE retreat inputs; no transport or win override."""
from dataclasses import dataclass
from journey_final_state import NativeBattleState
from journey_runtime_state import CAPTURE_FIELDS,capture_runtime_state
from journey_results import UnsupportedResult,native_outcome
from journey_wire import encode
from protocol import field
from journey_quit_runtime import PveQuitProfile
from journey_statistics_capture import CaptureInputs,capture_statistics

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

def prepare_retreat(runtime,inputs,*,profile):
 """Wire composition is not independent admission of a complete battle engine."""
 if not isinstance(profile,PveQuitProfile):raise UnsupportedResult('Captured ordinary PvE quit profile is required')
 profile.validate()
 machine=runtime.turn_machine
 if machine is None or not machine.has_quit or machine.next_state!=121 or machine.status!=1 or machine.override not in (0,1) or native_outcome(machine.status,machine.override)!=2:
  raise UnsupportedResult('Actual pending ordinary PvE retreat is required')
 if not isinstance(inputs,RetreatInputs) or not isinstance(inputs.state,NativeBattleState):raise UnsupportedResult('Explicit captured retreat inputs are required')
 if type(inputs.pending_operations) is not tuple or inputs.pending_operations:raise UnsupportedResult('Finish capture still has pending operations')
 if type(inputs.rounds) is not tuple or type(inputs.records) is not tuple:raise UnsupportedResult('Explicit ordered round/record captures are required')
 if type(inputs.raid_scores) is not tuple or inputs.raid_scores:raise UnsupportedResult('Ordinary PvE requires an explicitly captured empty raid-score list')
 if any(type(value) is not bool for value in (inputs.timed_out,inputs.is_editor,inputs.crash_recovery)):raise UnsupportedResult('Explicit native finish flags are required')
 if inputs.timed_out or inputs.is_editor or inputs.crash_recovery:raise UnsupportedResult('Only ordinary non-timeout non-recovery retreat is admitted')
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
