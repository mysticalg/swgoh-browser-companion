import sys,unittest
from pathlib import Path
from copy import deepcopy
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import test_journey_quit_runtime as fixture
from journey_statistics_capture import CaptureInputs,capture_statistics
from journey_results import UnsupportedResult
from journey_wire import encode

class CaptureTests(unittest.TestCase):
 def test_executed_zam_graph_supplies_effect_and_ability_counts_without_mutating_runtime(self):
  runtime=fixture.QuitRuntimeTests().runtime()
  squad=tuple(key for key,u in runtime.native_statistics_units.items() if u.owner==0)
  inputs=CaptureInputs(squad,len(squad),1,0,{},())
  before=deepcopy((runtime.criteria,runtime.battle_statistics,runtime.battle_tracking,runtime.move_statistics))
  value=capture_statistics(runtime,inputs)
  self.assertEqual({r['effectDescriptiveTag']:r['executionCount'] for r in value['effectStat']},dict(runtime.criteria.effects))
  self.assertEqual({r['abilityDescriptiveTag']:r['executionCount'] for r in value['abilityStat']},dict(runtime.criteria.abilities))
  self.assertTrue(encode('BattleCriteriaStats',value));self.assertEqual(before,(runtime.criteria,runtime.battle_statistics,runtime.battle_tracking,runtime.move_statistics))
  with self.assertRaises(UnsupportedResult):capture_statistics(runtime,replace(inputs,missing_operations=('turn callback',)))
  runtime.battle_tracking.current_enemy_deaths_per_turn=1
  with self.assertRaises(UnsupportedResult):capture_statistics(runtime,inputs)
