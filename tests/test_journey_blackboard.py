"""Native per-unit blackboard components, not a full Zaalbar passive or clear."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
from test_journey_combat import unit,allow,hit

RESET='uniqueability_zaalbar01_defense_blackboard_reset'
INCREASE='uniqueability_zaalbar01_defense_blackboard_increase'
QUERY='uniqueability_zaalbar01_defense_blackboard_query'
NAME='zaalbar_defense_blackboard'

class NativeBlackboardTests(unittest.TestCase):
 def runtime(self,refs):
  base=j.catalogue();data=dict(base,ability=dict(base['ability']),effect=dict(base['effect']))
  data['ability']['fixture']=dict(abilityType=7,effectReference=[dict(id=id) for id in refs])
  a=unit('owner');b=unit('enemy','opponent');allow(a,'fixture')
  return j.CombatRuntime([a,b],data)
 def test_native_increment_reset_query_and_per_unit_isolation(self):
  r=self.runtime([INCREASE,INCREASE,QUERY]);r.execute('owner','fixture')
  self.assertEqual(r.units['owner'].blackboard[NAME],2)
  self.assertEqual(r.units['enemy'].blackboard,{})
  self.assertEqual(r.trace[-3]['value'],2)
  r.data['ability']['fixture']['effectReference']=[dict(id=RESET),dict(id=QUERY)]
  r.execute('owner','fixture');self.assertEqual(r.units['owner'].blackboard[NAME],0)
  self.assertEqual(r.units['owner'].blackboard_sources[NAME],RESET)
 def test_modify_adds_computed_delta_unless_override(self):
  r=self.runtime([INCREASE]);e=deepcopy(r.data['effect'][INCREASE]);e.update(id='mult',multiplierAmountDecimal=20000,additiveAmountDecimal='30000')
  r.data['effect']['mult']=e;r.data['ability']['fixture']['effectReference']=[dict(id=INCREASE),dict(id='mult'),dict(id=QUERY)]
  r.execute('owner','fixture');self.assertEqual(r.units['owner'].blackboard[NAME],6)
  e['param']=['BLACKBOARD_OVERRIDE'];r.execute('owner','fixture')
  self.assertEqual(r.units['owner'].blackboard[NAME],17)
 def test_native_missing_query_is_zero_and_negative_query_is_not_one(self):
  r=self.runtime([QUERY]);r.execute('owner','fixture');self.assertEqual(r.trace[-3]['value'],0)
  r.units['owner'].blackboard[NAME]=-2.5;r.execute('owner','fixture');self.assertEqual(r.trace[-3]['value'],-2.5)
 def test_native_start_turn_reset_and_pre_damage_handlers(self):
  r=self.runtime(['basicability_rancor_damage_nontaunt_BASE']);r.units['owner'].abilities['fixture']['kind']='basic'
  for id in ('uniqueability_zaalbar01_defense_blackboard_reset_handler','uniqueability_zaalbar01_defense_marker_handler'):
   r.install_script(dict(effectRefs=[id]),'enemy')
  r.execute('owner','fixture',-1,'enemy',[hit('basicability_rancor_damage_nontaunt_BASE','enemy')])
  self.assertEqual(r.units['enemy'].blackboard[NAME],1)
  r.execute('owner','fixture',-1,'enemy',[hit('basicability_rancor_damage_nontaunt_BASE','enemy')])
  self.assertEqual(r.units['enemy'].blackboard[NAME],2)
  r.dispatch_lifecycle(25,'enemy');self.assertEqual(r.units['enemy'].blackboard[NAME],0)
  # The defense handler now preflights; its complete unique is exercised in
  # test_journey_defense. Other passives and whole encounters remain guarded.
  r.install_script(dict(effectRefs=['uniqueability_zaalbar01_defense_handler_u05']),'enemy')
 def test_later_failure_rolls_back_blackboard_and_most_recent_source(self):
  r=self.runtime([INCREASE,'basicability_rancor_damage_nontaunt_BASE']);before=deepcopy(r.units)
  with self.assertRaises(j.UnsupportedCombat):r.execute('owner','fixture',-1,'enemy')
  self.assertEqual(r.units,before);self.assertEqual(r.trace,[])
 def test_unimplemented_equality_and_malformed_blackboard_queries_stay_guarded(self):
  for change in (dict(param=['EQUAL']),dict(blackboardName='')):
   r=self.runtime([QUERY]);r.data['effect'][QUERY]=dict(r.data['effect'][QUERY],**change)
   with self.assertRaises(j.UnsupportedCombat):r.execute('owner','fixture')
  self.assertEqual(j.validate_condition(dict(conditionType=100,conditionValue=NAME)).kind,100)
  with self.assertRaises(j.UnsupportedCombat):j.validate_condition(dict(conditionType=106,conditionValue=NAME))

if __name__=='__main__':unittest.main()
