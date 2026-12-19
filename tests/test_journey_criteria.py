"""Execution-derived local counters; never scripted quest progress or claims."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import journey_criteria as criteria
from test_journey_combat import unit,allow,hit

DAMAGE='basicability_zaalbar_damage_u06'

class NativeCriteriaTests(unittest.TestCase):
 def runtime(self):
  a=unit('a');b=unit('b','opponent')
  for u in (a,b):allow(u,'basicability_zaalbar',5)
  return j.CombatRuntime([a,b])
 def test_committed_native_basic_tracks_player_ability_and_effect_tags(self):
  r=self.runtime();r.execute('a','basicability_zaalbar',5,'b',[hit(DAMAGE,'b')])
  self.assertEqual(r.criteria.abilities['basicability_zaalbar'],1)
  self.assertEqual(r.criteria.effects['physical_damage'],1)
  self.assertFalse(r.criteria.snapshot()['complete']);self.assertFalse(r.criteria.snapshot()['killCreditsReady'])
  r.execute('b','basicability_zaalbar',5,'a',[hit(DAMAGE,'a')])
  self.assertEqual(r.criteria.abilities['basicability_zaalbar'],1);self.assertEqual(r.criteria.effects['physical_damage'],1)
 def test_missed_hit_is_an_effect_attempt_without_damage_or_invented_kill(self):
  r=self.runtime();r.execute('a','basicability_zaalbar',5,'b',[dict(effect=DAMAGE,target='b',hit=False)])
  self.assertEqual(r.units['b'].health,10000);self.assertEqual(r.criteria.effects['physical_damage'],1)
  self.assertNotIn('kills',r.criteria.snapshot())
 def test_failed_chance_records_native_attempt_count_without_applying_debuff(self):
  r=self.runtime();c=unit('c','opponent');r=j.CombatRuntime([*r.units.values(),c])
  data=dict(r.data,effect=dict(r.data['effect']),ability=dict(r.data['ability']))
  data['effect']['stun-attempt']=dict(id='stun-attempt',type=3,chance=50,descriptiveTag=[dict(tag='paralysis_debuff')],target=[dict(unitSelect=1,battleSide=3,healthState=2,battleDeploymentState=2)])
  data['ability']['attempt']=dict(abilityType=7,descriptiveTag=[dict(tag='ability-use')],effectReference=[dict(id='stun-attempt')])
  r.data=data;r.scripts.effects=data['effect'];allow(r.units['a'],'attempt')
  r.execute('a','attempt',selected='b',decisions=[dict(effect='stun-attempt',target=id,chance=False) for id in ('b','c')])
  self.assertEqual(r.criteria.effects['paralysis_debuff'],2);self.assertEqual(r.criteria.abilities['ability-use'],1)
  self.assertEqual(r.units['b'].effects,[]);self.assertEqual(r.units['c'].effects,[])
 def test_missing_decision_rolls_back_counter_state_with_the_entire_move(self):
  r=self.runtime();before=deepcopy(r.criteria)
  with self.assertRaises(j.UnsupportedCombat):r.execute('a','basicability_zaalbar',5,'b',[])
  self.assertEqual(r.criteria,before);self.assertEqual(r.trace,[]);self.assertEqual(r.units['b'].health,10000)
 def test_resisted_effect_records_attempt_without_claiming_a_successful_application(self):
  r=self.runtime();data=dict(r.data,effect=dict(r.data['effect']),ability=dict(r.data['ability']))
  data['effect']['resisted']=dict(id='resisted',type=3,applyType=2,descriptiveTag=[dict(tag='paralysis_debuff')],target=[dict(unitSelect=2,battleSide=3,healthState=2,battleDeploymentState=2)])
  data['ability']['resisted']=dict(abilityType=7,effectReference=[dict(id='resisted')]);r.data=data;r.scripts.effects=data['effect'];allow(r.units['a'],'resisted')
  r.execute('a','resisted',selected='b',decisions=[dict(effect='resisted',target='b',resisted=True)])
  self.assertEqual(r.criteria.effects['paralysis_debuff'],1);self.assertEqual(r.units['b'].effects,[])
 def test_deferred_opponent_counter_does_not_inflate_player_execution_stats(self):
  r=self.runtime();r.units['b'].stats['58']=1
  r.configure_native_targeting(dict(player=[dict(id='a',slot=0,role=1)],opponent=[dict(id='b',slot=0,role=1)]),dict(player=4,opponent=0))
  r.replay_native_attack_phase('a','basicability_zaalbar',5,'b',[hit(DAMAGE,'b',counterRoll=0,counterTargetIndex=0),hit(DAMAGE,'a')])
  self.assertEqual(r.criteria.effects['physical_damage'],1);self.assertEqual(r.criteria.abilities['basicability_zaalbar'],1)
  self.assertTrue(any(row.get('action')=='counter executed' for row in r.trace))
 def test_native_integer_wrap_zero_attempts_and_guarded_creator_attribution(self):
  c=criteria.Criteria();a=unit('a');e=dict(descriptiveTag=[dict(tag='effect')])
  c.effect(a,e,0);self.assertEqual(c.effects,{'effect':0})
  c.effects['effect']=2147483647;c.effect(a,e,1);self.assertEqual(c.effects['effect'],-2147483648)
  with self.assertRaises(criteria.UnsupportedCriteria):c.effect(a,dict(e,param=['SOURCE_OVERRIDE_CREATOR']),1)
  with self.assertRaises(criteria.UnsupportedCriteria):c.ability(a,dict(descriptiveTag=[dict(tag='not-a-positive-tag',exclude=True)]))

if __name__=='__main__':unittest.main()
