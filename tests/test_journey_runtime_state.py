import sys,unittest
from pathlib import Path
from types import SimpleNamespace
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_runtime_state import capture_runtime_state
from journey_final_state import FactoryEntry,StateQueries,UnscathedLatch
from journey_results import UnsupportedResult
from protocol import decode,first,text

class RuntimeStateTests(unittest.TestCase):
 def test_native_factory_reads_actual_health_protection_and_ability_cooldown(self):
  unit=SimpleNamespace(id='controller',health=33,protection=17,fled=False,speed_fill=250,speed_overflow=0)
  latch=UnscathedLatch.checkpoint(False)
  runtime=SimpleNamespace(native_targeting=SimpleNamespace(members={'player':['controller'],'opponent':[]}),units={'controller':unit},native_unscathed_latches={'controller':latch},_active_tape=None,_event_depth=0,_pending_death_lifecycle=lambda:False,_statistics_unit=lambda key:SimpleNamespace(unit_id='account-unit'))
  entry=FactoryEntry(unit,'account-unit',1,0,False,False,False,None,unit,latch)
  queries=StateQueries(lambda u,key:{1:100,28:50}[key],lambda e,key:{1:100,28:50}[key],lambda e,kind:(('actual-special',2),) if kind=='special' else (),1000)
  arguments=dict(main_players=(entry,),main_opponents=(),encounter_id='1',battle_data_encounter_id='1',battle_seed=123,player_reinforcements=(),opponent_reinforcements=(),prior_opponent_states=(),queries=queries,pending_operations=())
  state=capture_runtime_state(runtime,**arguments);player=decode(first(decode(state.proto(battle_type=1,won=False,pending_operations=())),6))
  self.assertEqual(text(player,1),'account-unit');self.assertEqual(first(player,8),33);self.assertEqual(first(player,16),17);self.assertEqual(first(decode(first(player,6)),2),2)
  for changed in (replace(entry,unit=SimpleNamespace(**vars(unit))),replace(entry,unit_id='invented'),replace(entry,unscathed=UnscathedLatch.checkpoint(True))):
   with self.assertRaises(UnsupportedResult):capture_runtime_state(runtime,**dict(arguments,main_players=(changed,)))
