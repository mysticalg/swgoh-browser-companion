"""Overlapping stat-effect/lifetime regressions; never account battle evidence."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import journey_persistent as p
from test_journey_combat import unit,allow

def modifier(id,add=0,multiplier=0,line='',param='ACCURACY',extra=(),turns=None):
 return dict(id=id,type=8,param=[param,*extra],target=[dict(unitSelect=4,battleSide=2)],additiveAmountDecimal=str(add),multiplierAmountDecimal=str(multiplier),stackingLineOverride=line,expirationCondition=[] if turns is None else [dict(conditionType=49,conditionValue=str(turns))])

class NumericPersistentTests(unittest.TestCase):
 def test_offense_percentage_alias_affects_both_damage_stats_and_clamps_after_expiry(self):
  r=self.runtime(modifier('up',4000,param='OFFENSE_PERCENT_ADDITIVE',turns=1),modifier('down',-20000,param='OFFENSE_PERCENT_ADDITIVE',turns=2))
  r.units['owner'].stats.update({'6':1001,'7':2003,'48':.2}) # cached queries already contain initial modifiers
  r.execute('owner','up');self.assertEqual((r.units['owner'].stat(6),r.units['owner'].stat(7)),(1401,2804))
  r.execute('owner','down');self.assertEqual((r.units['owner'].stat(6),r.units['owner'].stat(7)),(1,1))
  r.dispatch_lifecycle(25,'owner');r.dispatch_lifecycle(32,'owner');self.assertEqual(r.units['owner'].stat(6),1)
  r.dispatch_lifecycle(25,'owner');r.dispatch_lifecycle(32,'owner');self.assertEqual((r.units['owner'].stat(6),r.units['owner'].stat(7)),(1001,2003))
 def runtime(self,*effects):
  data=dict(j.catalogue(),effect={e['id']:e for e in effects},ability={})
  a=unit('owner',**{'17':.1})
  for e in effects:
   data['ability'][e['id']]=dict(abilityType=7,effectReference=[dict(id=e['id'])]);allow(a,e['id'])
  return j.CombatRuntime([a],data)
 def test_strongest_same_line_with_independent_expiry_and_fallback(self):
  r=self.runtime(modifier('weak',2000,turns=2),modifier('strong',7000,turns=1))
  r.execute('owner','weak');r.execute('owner','strong')
  self.assertAlmostEqual(r.units['owner'].stat(17),.8);self.assertEqual(len(r.units['owner'].effects),2)
  r.dispatch_lifecycle(25,'owner');r.dispatch_lifecycle(32,'owner')
  self.assertAlmostEqual(r.units['owner'].stat(17),.3);self.assertEqual(len(r.units['owner'].effects),1)
  r.dispatch_lifecycle(25,'owner');r.dispatch_lifecycle(32,'owner');self.assertAlmostEqual(r.units['owner'].stat(17),.1)
 def test_separate_buff_and_debuff_lines_and_strongest_negative(self):
  r=self.runtime(modifier('buff',3000),modifier('debuff',-2000),modifier('worse',-5000),modifier('other',4000,line='other'))
  for id in ('buff','debuff','worse','other'):r.execute('owner',id)
  self.assertAlmostEqual(r.units['owner'].stat(17),.3)
 def test_multiplier_amount_is_snapshotted_on_application(self):
  r=self.runtime(modifier('mult',1000,5000));r.execute('owner','mult')
  self.assertAlmostEqual(r.units['owner'].stat(17),.25)
  r.units['owner'].stats['17']=.2;self.assertAlmostEqual(r.units['owner'].stat(17),.35)
 def test_forced_classification_uses_definition_flags_not_result_sign(self):
  r=self.runtime(modifier('a',-2000,extra=['FORCE_BUFF']),modifier('b',-5000,extra=['FORCE_BUFF']),modifier('c',1000,extra=['FORCE_DEBUFF']))
  for id in ('a','b','c'):r.execute('owner',id)
  self.assertAlmostEqual(r.units['owner'].stat(17),0)
  self.assertEqual(p.numeric_flags(17,-1,0,{'FORCE_BUFF','FORCE_DEBUFF'}),(True,False))
  self.assertEqual(p.numeric_flags(17,-1,1,set()),(True,False))
  self.assertEqual(p.numeric_flags(17,1,-1,set()),(False,True))
 def test_distinct_override_creates_a_new_line_without_changing_battle_rng(self):
  r=self.runtime(modifier('a',2000,line='DISTINCT-STACKING-LINE'))
  r.execute('owner','a');r.execute('owner','a');self.assertAlmostEqual(r.units['owner'].stat(17),.5)
  self.assertEqual(len({e.stacking_line for e in r.units['owner'].effects}),2)
 def test_taunt_positive_wins_and_negative_uses_most_negative(self):
  for order in (('stealth','deep','taunt'),('taunt','deep','stealth')):
   r=self.runtime(modifier('stealth',-10000,param='TAUNT'),modifier('deep',-50000,param='TAUNT'),modifier('taunt',10000,param='TAUNT',turns=1))
   for id in order:r.execute('owner',id)
   self.assertEqual(r.units['owner'].stat(59),1)
   r.dispatch_lifecycle(25,'owner');r.dispatch_lifecycle(32,'owner');self.assertEqual(r.units['owner'].stat(59),-5)
 def test_native_mission_potency_does_not_double_when_applied_twice(self):
  e=j.catalogue()['effect']['uniqueability_missionvao01_potency_u04'];r=self.runtime(e)
  r.execute('owner',e['id']);r.execute('owner',e['id'])
  self.assertAlmostEqual(r.units['owner'].stat(17),.8);self.assertEqual(len(r.units['owner'].effects),2)

if __name__=='__main__':unittest.main()
