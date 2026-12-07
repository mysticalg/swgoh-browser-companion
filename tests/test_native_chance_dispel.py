"""Native failed-chance boundary for Zam's original unavoidable dispel."""
import unittest
from test_journey_combat import unit,allow
from test_seeded_thermal_ability import configure
import journey_combat as j

EFFECT='contractability_zamwesell_dispel'


class NativeChanceDispelTests(unittest.TestCase):
 def runtime(self,state=12345678):
  r=configure(j.CombatRuntime([unit('zam'),unit('target','opponent')]),state=state)
  r.units['target'].categories.add('selftag_zamwesell')
  r.units['target'].effects.append(j.Persistent('actual-debuff',{'clearable_debuff'},stat=5,add=-10,kind=8,numeric_amount=-10,is_buff=False,is_debuff=True,stacking_line='observed-line'))
  r.units['target'].refresh_tags()
  r.data=dict(r.data,ability=dict(r.data['ability'],**{'dispel-fixture':dict(abilityType=7,effectReference=[dict(id=EFFECT)])}))
  allow(r.units['zam'],'dispel-fixture')
  return r

 def test_failed_chance_returns_zero_without_removal_or_dispatched_dispel_callbacks(self):
  r=self.runtime();context=[]
  r._effect(EFFECT,'zam','target',context,[],j.DecisionTape([dict(effect=EFFECT,target='target',chance=False)]))
  self.assertEqual(context,[{'target':0}])
  self.assertEqual(r.units['target'].stat(5),90)
  self.assertFalse(any(x.get('action')=='dispelled' for x in r.trace))

 def test_seeded_original_effect_uses_one_chance_draw_and_its_actual_result(self):
  outcomes=set()
  for state in range(100,120):
   r=self.runtime(state);r.execute_seeded_character_ability('zam','dispel-fixture',selected='target')
   rolls=[x for x in r.trace if x.get('kind')=='chanceRoll' and x.get('effect')==EFFECT]
   self.assertEqual(len(rolls),1)
   # The recorded native draw drives removal; no desired contract result.
   removed=any(x.get('action')=='dispelled' for x in r.trace)
   self.assertEqual(removed,rolls[0]['roll']<25)
   outcomes.add(removed)
   self.assertFalse(r.full_encounter_ready)
  self.assertEqual(outcomes,{False,True})


if __name__=='__main__':unittest.main()
