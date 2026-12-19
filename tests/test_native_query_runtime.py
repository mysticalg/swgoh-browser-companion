"""Original active-tag/blackboard queries, plus Qui-Gon's complete special02."""
import unittest
from copy import deepcopy
from test_journey_combat import allow
import test_native_healing_runtime as healing
from test_seeded_thermal_ability import configure
import journey_combat as j
from journey_native_stats import PROTOCOL_TO_INTERNAL

QUERY='specialability_masterquigon02_max_prot_blackboard_is_it_less_than_4_query'
COUNTER='specialability_masterquigon02_max_prot_health_blackboard'
SPECIAL='specialability_masterquigon02'
HOT='specialability_chiefnebit01_hot_BASE'


class NativeQueryRuntimeTests(unittest.TestCase):
 def test_query_names_use_explicit_protocol_to_internal_conversion(self):
  self.assertEqual(len(j.QUERY_STATS),62)
  for name,row in j.STAT_QUERY_DATA['stats'].items():
   self.assertEqual(PROTOCOL_TO_INTERNAL[row['protocol']],row['native'],name)
  self.assertEqual(j.QUERY_STATS['ACCURACY'],17)
  self.assertEqual(j.STAT_QUERY_DATA['stats']['ACCURACY']['native'],18)
  self.assertEqual(j.QUERY_STATS['MAX_SHIELD'],28)

 def test_original_armor_query_reads_the_current_stat_and_active_modifier(self):
  r=self.runtime();r.units['a'].stats['8']=100
  self.assertEqual(self.query(r,'query_armor_self'),100)
  effect='test-active-armor'
  r.units['a'].effects.append(j.Persistent(effect,set(),stat=8,kind=8,numeric_amount=25,is_buff=True,is_debuff=False))
  self.assertEqual(self.query(r,'query_armor_self'),125)

 def test_original_mission_speed_query_uses_native_category_and_speed(self):
  r=self.runtime();r.units['a'].categories.add('selftag_missionvao');r.units['a'].stats['5']=195
  self.assertEqual(self.query(r,'query_mission_vao_speed'),195)

 def test_absent_stat_input_stops_and_rolls_back_instead_of_returning_zero(self):
  r=self.runtime();del r.units['a'].stats['8'];before=deepcopy((r.units,r.trace,r.native_rng.seed))
  with self.assertRaisesRegex(j.UnsupportedCombat,'queried stat input is absent'):self.query(r,'query_armor_self')
  self.assertEqual((r.units,r.trace,r.native_rng.seed),before)

 def test_original_buzz_droid_query_executes_without_rewriting_its_graph(self):
  id='generic_buzz_droid_blackboard_equal_3_query'
  for count,expected in ((2,0),(3,1),(4,0)):
   with self.subTest(count=count):
    r=self.runtime();effect=r.data['effect'][id]
    self.assertEqual(effect['param'],['EQUAL'])
    r.units['a'].blackboard[effect['blackboardName']]=count
    self.assertEqual(self.query(r,id),expected)

 def test_equality_uses_relative_native_approximately_and_inequality_inverts_it(self):
  for comparison in ('EQUAL','NOT_EQUAL'):
   for value,expected in ((4.0,1),(4.000001,1),(4.001,0),(3.0,0)):
    with self.subTest(comparison=comparison,value=value):
     r=self.runtime();self.fixture_effect(r,QUERY,param=[comparison],additiveAmountDecimal=40000)
     r.units['a'].blackboard[COUNTER]=value
     self.assertEqual(self.query(r,QUERY),expected if comparison=='EQUAL' else 1-expected)

 def test_equal_flag_precedes_relational_and_not_equal_flags(self):
  r=self.runtime();self.fixture_effect(r,QUERY,param=['NOT_EQUAL','GREATER_THAN','EQUAL'],additiveAmountDecimal=40000)
  r.units['a'].blackboard[COUNTER]=4.000001
  self.assertEqual(self.query(r,QUERY),1)

 def test_equality_requires_explicit_native_epsilon_and_rolls_back_rng(self):
  r=self.runtime();self.fixture_effect(r,QUERY,param=['EQUAL'],additiveAmountDecimal=40000)
  r.native_blackboard_epsilon=None;before=deepcopy((r.units,r.trace,r.native_rng.seed))
  with self.assertRaisesRegex(j.UnsupportedCombat,'Mathf.Epsilon'):self.query(r,QUERY)
  self.assertEqual((r.units,r.trace,r.native_rng.seed),before)

 def runtime(self):
  r=configure(healing.NativeHealingRuntimeTests().runtime(maximum=100,health=80))
  r.configure_native_blackboards({id:{} for id in r.units},epsilon=2**-149)
  return r

 def fixture_effect(self,r,id,**updates):
  effect=deepcopy(r.data['effect'][id]);effect.update(updates)
  r.data=dict(r.data,effect=dict(r.data['effect'],**{id:effect}));r.scripts.effects=r.data['effect']
  return effect

 def query(self,r,id):return r.replay_seeded_effect_checkpoint(id,'a',qualified_targets=['a'])[-1]['a']

 def observed_effect(self,r,id):
  effect=r.data['effect'][id]
  r.units['a'].effects.append(j.Persistent(id,j.tags(effect),kind=effect['type']))
  r.units['a'].refresh_tags()

 def test_original_full_quigon_special_caps_pool_increases_at_four(self):
  r=self.runtime();allow(r.units['a'],SPECIAL,0,'special')
  # Separate observed/test ready checkpoints, not five invented native turns.
  for cast in range(1,6):
   r.units['a'].cooldowns[SPECIAL]=0
   r.execute_seeded_character_ability('a',SPECIAL,0)
   expected=min(cast,4)
   self.assertEqual(r.units['a'].blackboard[COUNTER],expected)
   self.assertEqual(r.units['a'].stat(1),100+expected*25)
   self.assertEqual(r.units['a'].stat(28),1000+expected*250)
  self.assertFalse(r.full_encounter_ready)
  self.assertEqual(r.battle_statistics.unit_stats,{})

 def test_blackboard_relational_flags_have_exact_boundaries_and_native_priority(self):
  for flags,expected in [(['LESS_THAN'],[1,0,0]),(['GREATER_THAN'],[0,0,1]),(['LESS_THAN_OR_EQUAL'],[1,1,0]),(['GREATER_THAN_OR_EQUAL'],[0,1,1]),(['LESS_THAN','GREATER_THAN'],[0,0,1])]:
   for value,result in zip((3.99999,4,4.00001),expected):
    with self.subTest(flags=flags,value=value):
     r=self.runtime();self.fixture_effect(r,QUERY,param=flags)
     r.units['a'].blackboard[COUNTER]=value
     self.assertEqual(self.query(r,QUERY),result)

 def test_blackboard_threshold_uses_definition_multiplier_times_context(self):
  r=self.runtime();self.fixture_effect(r,QUERY,contextMultiplierDecimal=5000,additiveAmountDecimal=20000)
  r.units['a'].blackboard[COUNTER]=4
  context=[{'a':3,'b':2}]
  r._effect(QUERY,'a',None,context,[],j.DecisionTape())
  self.assertEqual(context[-1],{'a':1}) #4 < 2 + (3+2)*.5

 def test_blackboard_query_ignores_failed_chance_flags_but_consumes_the_native_draw(self):
  r=self.runtime();self.fixture_effect(r,QUERY,chance=0)
  self.assertEqual(self.query(r,QUERY),1)
  draws=[x for x in r.trace if x.get('kind')=='chanceRoll']
  self.assertEqual(len(draws),1)

 def test_original_hot_query_counts_repeated_applied_instances(self):
  r=self.runtime();self.observed_effect(r,HOT);self.observed_effect(r,HOT)
  self.assertEqual(self.query(r,'HoT_count_self'),2)

 def test_active_query_counts_each_matching_tag_not_each_effect(self):
  r=self.runtime();effect=self.fixture_effect(r,HOT,descriptiveTag=[dict(tag=t) for t in ('a','b','c')])
  self.observed_effect(r,HOT)
  self.fixture_effect(r,'HoT_count_self',effectedTag=[dict(tag=t) for t in ('a','c')])
  self.assertEqual(self.query(r,'HoT_count_self'),2)
  self.fixture_effect(r,'HoT_count_self',effectedTag=[])
  self.assertEqual(self.query(r,'HoT_count_self'),3)

 def test_failed_count_chance_returns_zero_without_reading_unknown_tracker_tags(self):
  r=self.runtime();r.units['a'].effects.append(j.Persistent('unknown',{'heal_over_time'},kind=9))
  self.fixture_effect(r,'HoT_count_self',chance=0)
  self.assertEqual(self.query(r,'HoT_count_self'),0)
  self.fixture_effect(r,'HoT_count_self',chance=100)
  before=deepcopy((r.units,r.trace,r.native_rng.seed))
  with self.assertRaisesRegex(j.UnsupportedCombat,'tag provenance'):self.query(r,'HoT_count_self')
  self.assertEqual((r.units,r.trace,r.native_rng.seed),before)

 def write_effect(self,r,**updates):
  id='specialability_masterquigon02_max_prot_health_blackboard_increase_CE'
  return self.fixture_effect(r,id,param=[],**updates)

 def test_seeded_blackboard_write_ignores_failed_chance_but_returns_native_one(self):
  r=self.runtime();effect=self.write_effect(r,chance=0)
  self.assertEqual(self.query(r,effect['id']),1)
  self.assertEqual(r.units['a'].blackboard[COUNTER],1)
  self.assertEqual([x['event'] for x in r.trace if x.get('event') in (98,99,100,101)],[100])

 def test_blackboard_clamps_existing_value_then_emits_change_before_maximum(self):
  r=self.runtime();r.units['a'].blackboard[COUNTER]=3
  r.configure_native_blackboards({'a':{COUNTER:(0,4)},'b':{}},epsilon=2**-149)
  effect=self.write_effect(r,additiveAmountDecimal=20000)
  self.query(r,effect['id'])
  self.assertEqual(r.units['a'].blackboard[COUNTER],4)
  self.assertEqual([x['event'] for x in r.trace if x.get('event') in (98,99,100,101)],[100,99])
  for row in (x for x in r.trace if x.get('event') in (100,99)):self.assertEqual(row['value'],COUNTER)

 def test_original_contextual_padawan_write_uses_the_executed_hot_count(self):
  r=self.runtime();self.observed_effect(r,HOT);self.observed_effect(r,HOT)
  write='basicability_padawanobiwan_HoT_blackboard_write'
  r.data=dict(r.data,ability=dict(r.data['ability'],**{'hot-count-write':dict(abilityType=7,effectReference=[dict(id='HoT_count_self'),dict(id=write)])}))
  allow(r.units['a'],'hot-count-write')
  r.execute_seeded_character_ability('a','hot-count-write')
  name=r.data['effect'][write]['blackboardName']
  self.assertEqual(r.units['a'].blackboard[name],2)
  self.assertEqual(r.units['a'].blackboard_sources[name],write)

 def test_blackboard_tiny_change_stores_value_without_change_condition(self):
  r=self.runtime();r.units['a'].blackboard[COUNTER]=1000000
  effect=self.write_effect(r,additiveAmountDecimal=5000)
  self.query(r,effect['id'])
  self.assertEqual(r.units['a'].blackboard[COUNTER],1000000.5)
  self.assertFalse(any(x.get('event') in (98,99,100,101) for x in r.trace))

 def test_unknown_blackboard_profile_does_not_change_units_trace_or_rng(self):
  r=self.runtime();effect=self.write_effect(r);r.native_blackboard_bounds=None
  before=deepcopy((r.units,r.trace,r.native_rng.seed))
  with self.assertRaisesRegex(j.UnsupportedCombat,'blackboard limits/comparison'):self.query(r,effect['id'])
  self.assertEqual((r.units,r.trace,r.native_rng.seed),before)

 def test_blackboard_reaction_failure_is_atomic(self):
  class Fail(j.CombatRuntime):
   def _emit(self,event,*args,**kwargs):
    if event==100:raise j.UnsupportedCombat('unsupported blackboard reaction')
    return super()._emit(event,*args,**kwargs)
  r=configure(healing.NativeHealingRuntimeTests().runtime(Fail,maximum=100,health=80))
  r.configure_native_blackboards({id:{} for id in r.units},epsilon=2**-149)
  effect=self.write_effect(r);before=deepcopy((r.units,r.trace,r.native_rng.seed))
  with self.assertRaisesRegex(j.UnsupportedCombat,'blackboard reaction'):self.query(r,effect['id'])
  self.assertEqual((r.units,r.trace,r.native_rng.seed),before)

 def test_named_blackboard_change_executes_its_registered_native_condition(self):
  r=self.runtime();effect=self.write_effect(r)
  child=deepcopy(effect);child.update(id='observe-named-change',blackboardName='observed')
  handler=dict(id='named-change-handler',type=9,param=[],target=[dict(unitSelect=4,battleSide=2)],triggerCondition=[dict(conditionType=100,conditionValue=COUNTER)],effectReference=[dict(id=child['id'])])
  r.data=dict(r.data,effect=dict(r.data['effect'],**{child['id']:child,handler['id']:handler}));r.scripts.effects=r.data['effect']
  r.install_script(dict(effectRefs=[handler['id']]),'a')
  self.query(r,effect['id'])
  self.assertEqual(r.units['a'].blackboard['observed'],1)
  self.assertTrue(any(x.get('action')=='triggered' and x.get('effect')==handler['id'] for x in r.trace))
  self.assertFalse(r.full_encounter_ready)


if __name__=='__main__':unittest.main()
