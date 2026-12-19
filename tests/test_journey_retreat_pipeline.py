import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import test_journey_quit_runtime as fixture
from journey_quit_runtime import advance_pve_quit
from journey_statistics_capture import CaptureInputs
from journey_final_state import NativeBattleState
from journey_finish_request import captured_retreat_builder
from journey_results import UnsupportedResult
from protocol import decode,first,text

class RetreatPipelineTests(unittest.TestCase):
 def test_executed_graph_to_one_wire_finish_waits_for_real_callback(self):
  helper=fixture.QuitRuntimeTests();runtime=helper.runtime();helper.request(runtime);sent=[]
  metadata=dict(rounds=(),records=(),raid_scores=(),progress=1,timed_out=False,is_editor=False,crash_recovery=False,pending_operations=())
  def statistics(r):
   squad=tuple(k for k,u in r.native_statistics_units.items() if u.owner==0)
   return CaptureInputs(squad,len(squad),1,0,{},())
  build=captured_retreat_builder(profile=helper.profile(),capture_state_inputs=helper.state_inputs,capture_statistics_inputs=statistics,capture_metadata=lambda r:metadata)
  def send(wire,finished,failed):sent.append((wire,finished))
  value=advance_pve_quit(runtime,helper.profile(),finish_builder=build,send_finish=send)
  wire=decode(sent[0][0]);self.assertEqual(first(wire,3),3)
  effects={text(decode(raw),1):first(decode(raw),2) for raw in decode(first(wire,10)).get(3,[])}
  self.assertEqual(effects,dict(runtime.criteria.effects));self.assertEqual(effects['featcounter_bomb_debuff'],1)
  self.assertIs(advance_pve_quit(runtime,helper.profile(),finish_builder=build,send_finish=send),value);self.assertEqual(len(sent),1);self.assertTrue(value.waiting)
  sent[0][1]();self.assertEqual(runtime.turn_machine.next_state,122);self.assertTrue(value.completed)
  with self.assertRaises(UnsupportedResult):build(runtime,native_outcome=0,protocol_outcome=1,submit_results=True,practice_mode=False)

 def test_actual_damaged_opponent_and_tracked_latch_reach_wire_state(self):
  helper=fixture.QuitRuntimeTests();runtime=helper.runtime(ability=fixture.attacks.BASIC);helper.request(runtime)
  self.assertLess(runtime.units['b'].health,10000)
  from journey_runtime_state import capture_runtime_state
  state=capture_runtime_state(runtime,**helper.state_inputs(runtime))
  opponent=decode(first(decode(state.proto(battle_type=1,won=False,pending_operations=())),5))
  self.assertEqual(text(opponent,1),'b');self.assertGreater(first(opponent,8),0);self.assertLess(first(opponent,8),10000)
  self.assertEqual(first(opponent,20),0)
