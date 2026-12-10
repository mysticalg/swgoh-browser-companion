import sys,unittest
from pathlib import Path
from dataclasses import replace
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_finish_request import RetreatInputs,prepare_retreat
from journey_final_state import NativeBattleState
from journey_results import UnsupportedResult
from protocol import decode,first,text
from test_journey_results import JourneyResultTests

class FinishRequestTests(unittest.TestCase):
 def fixture(self):
  runtime=SimpleNamespace(turn_machine=SimpleNamespace(has_quit=True,next_state=121,status=1,override=0),criteria=SimpleNamespace(effects={'THERMAL_DETONATOR':4}))
  inputs=RetreatInputs(NativeBattleState('1','1',123,(),(),()),JourneyResultTests().serialize(),(),(),(),1,False,False,False,())
  return runtime,inputs
 def test_captured_statistics_and_retreat_outcome_are_preserved(self):
  runtime,inputs=self.fixture();wire=decode(prepare_retreat(runtime,inputs))
  self.assertEqual(first(wire,3),3);self.assertEqual(first(wire,7),1);self.assertEqual(first(wire,13),1)
  effect=decode(first(decode(first(wire,10)),3));self.assertEqual(text(effect,1),'THERMAL_DETONATOR');self.assertEqual(first(effect,2),4)
  self.assertEqual(first(decode(first(wire,2)),3),1)
 def test_invented_effect_progress_and_pending_work_are_rejected(self):
  runtime,inputs=self.fixture()
  for changed in (replace(inputs,pending_operations=('damage',)),replace(inputs,timed_out=True),replace(inputs,statistics=dict(inputs.statistics,effectStat=[dict(effectDescriptiveTag='THERMAL_DETONATOR',executionCount=100)]))):
   with self.assertRaises(UnsupportedResult):prepare_retreat(runtime,changed)
  runtime.turn_machine.status=2
  with self.assertRaises(UnsupportedResult):prepare_retreat(runtime,inputs)
