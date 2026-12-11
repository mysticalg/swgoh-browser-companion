import sys,unittest
from pathlib import Path
from types import SimpleNamespace
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_runtime_state import capture_runtime_state,runtime_queries,queries_from_native_inputs
from journey_final_state import FactoryEntry,StateQueries,UnscathedLatch
from journey_results import UnsupportedResult
from protocol import decode,first,text

class RuntimeStateTests(unittest.TestCase):
 def test_native_factory_reads_actual_health_protection_and_ability_cooldown(self):
  unit=SimpleNamespace(id='controller',health=33,protection=17,fled=False,speed_fill=250,speed_overflow=0,combat_type=1,unit_class=0,summoned=False,transformed=False,side='player')
  latch=UnscathedLatch.checkpoint(False)
  runtime=SimpleNamespace(native_targeting=SimpleNamespace(members={'player':['controller'],'opponent':[]}),units={'controller':unit},native_unscathed_latches={'controller':latch},_active_tape=None,_event_depth=0,_pending_death_lifecycle=lambda:False,_statistics_unit=lambda key:SimpleNamespace(unit_id='account-unit'))
  entry=FactoryEntry(unit,'account-unit',1,0,False,False,False,None,unit,latch)
  queries=StateQueries(lambda u,key:{1:100,28:50}[key],lambda e,key:{1:100,28:50}[key],lambda e,kind:(('actual-special',2),) if kind=='special' else (),1000)
  arguments=dict(main_players=(entry,),main_opponents=(),encounter_id='1',battle_data_encounter_id='1',battle_seed=123,player_reinforcements=(),opponent_reinforcements=(),prior_opponent_states=(),queries=queries,pending_operations=())
  state=capture_runtime_state(runtime,**arguments);player=decode(first(decode(state.proto(battle_type=1,won=False,pending_operations=())),6))
  self.assertEqual(text(player,1),'account-unit');self.assertEqual(first(player,8),33);self.assertEqual(first(player,16),17);self.assertEqual(first(decode(first(player,6)),2),2)
  for changed in (replace(entry,unit=SimpleNamespace(**vars(unit))),replace(entry,unit_id='invented'),replace(entry,unscathed=UnscathedLatch.checkpoint(True)),replace(entry,unit_class=1),replace(entry,summoned=True),replace(entry,temporary_ownership=True)):
   with self.assertRaises(UnsupportedResult):capture_runtime_state(runtime,**dict(arguments,main_players=(changed,)))

 def query_fixture(self):
  unit=SimpleNamespace(id='u',modified={1:200,28:100},abilities={'basic':dict(kind='basic'),'s':dict(kind='special'),'q':dict(kind='unique')},cooldowns={'s':2000,'q':0})
  unit.stat=lambda id:unit.modified[int(id)]
  runtime=SimpleNamespace(units={'u':unit})
  base={'u':{1:100,28:50}};order={'u':dict(special=('s',),unique=('q',))}
  return runtime,unit,base,order

 def test_live_runtime_queries_keep_base_maxima_separate_and_read_current_cooldowns(self):
  runtime,unit,base,order=self.query_fixture()
  queries=runtime_queries(runtime,unit_do_stats=base,ability_order=order,unit_speed_fill_max=1000)
  entry=SimpleNamespace(unit=unit)
  self.assertEqual(queries.modified_stat(unit,1),200);self.assertEqual(queries.unit_do_stat(entry,1),100)
  base['u'][1]=9999 # Retained UnitDO observation is copied, not a mutable caller alias.
  self.assertEqual(queries.unit_do_stat(entry,1),100)
  self.assertEqual(queries.ability_contexts(entry,'special'),(('s',2000),))
  unit.cooldowns['s']=1000
  self.assertEqual(queries.ability_contexts(entry,'special'),(('s',1000),))

 def test_context_order_must_include_every_actual_special_and_unique(self):
  runtime,unit,base,order=self.query_fixture()
  for special in ((),('s','s'),('invented',),['s']):
   with self.subTest(special=special),self.assertRaises(UnsupportedResult):runtime_queries(runtime,unit_do_stats=base,ability_order={'u':dict(special=special,unique=('q',))},unit_speed_fill_max=1000)

 def test_missing_cooldown_or_changed_context_membership_is_not_defaulted(self):
  runtime,unit,base,order=self.query_fixture()
  queries=runtime_queries(runtime,unit_do_stats=base,ability_order=order,unit_speed_fill_max=1000)
  del unit.cooldowns['s']
  with self.assertRaises(UnsupportedResult):queries.ability_contexts(SimpleNamespace(unit=unit),'special')
  unit.abilities['new']=dict(kind='unique')
  with self.assertRaises(UnsupportedResult):queries.ability_contexts(SimpleNamespace(unit=unit),'unique')

 def test_base_maxima_and_controller_identity_require_actual_inputs(self):
  runtime,unit,base,order=self.query_fixture()
  for values in ({}, {'u':{1:0,28:0}}, {'u':{1:float('nan'),28:0}}, {'u':{1:True,28:0}}):
   with self.assertRaises(UnsupportedResult):runtime_queries(runtime,unit_do_stats=values,ability_order=order,unit_speed_fill_max=1000)
  queries=runtime_queries(runtime,unit_do_stats=base,ability_order=order,unit_speed_fill_max=1000)
  with self.assertRaises(UnsupportedResult):queries.modified_stat(SimpleNamespace(id='u'),1)

 def test_native_binding_requires_input_provenance_and_preserves_observed_maxima(self):
  runtime,unit,base,order=self.query_fixture()
  with self.assertRaises(UnsupportedResult):queries_from_native_inputs(runtime,ability_order=order,unit_speed_fill_max=1000)
  runtime.native_input_connected=True;runtime.native_unit_do_stats=base
  queries=queries_from_native_inputs(runtime,ability_order=order,unit_speed_fill_max=1000)
  self.assertEqual(queries.unit_do_stat(SimpleNamespace(unit=unit),1),100)
  self.assertEqual(queries.modified_stat(unit,1),200)
