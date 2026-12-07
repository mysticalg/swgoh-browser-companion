"""Whole native Zaalbar unique graph under controlled offline combat inputs.

Numeric values are source-derived component expectations, not live battle
observations. Full Revan and other opening sets still require further mechanics.
"""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import journey_persistent as p
from test_journey_combat import unit,allow,hit
from test_journey_numeric import modifier

DAMAGE='basicability_rancor_damage_nontaunt_BASE'
BUFF='uniqueability_zaalbar01_defense_u05'
NAME='zaalbar_defense_blackboard'

class NativeDefenseUniqueTests(unittest.TestCase):
 def runtime(self,initial_percent=.5):
  base=j.catalogue();data=dict(base,ability=dict(base['ability']))
  data['ability']['attack']=dict(abilityType=7,effectReference=[dict(id=DAMAGE)])
  a=unit('zaalbar',**{'8':400,'9':200,'49':initial_percent});b=unit('enemy','opponent')
  allow(a,'uniqueability_zaalbar01',4,'unique');allow(b,'attack')
  r=j.CombatRuntime([a,b],data);r.initialize_passives();return r
 def attack(self,r):r.execute('enemy','attack',-1,'zaalbar',[hit(DAMAGE,'zaalbar')])
 def test_complete_native_unique_accumulates_replaces_and_changes_next_damage(self):
  r=self.runtime()
  for count,hp,armor,suppression in ((1,9517,417,208),(2,9044,436,218),(3,8582,454,227)):
   self.attack(r);u=r.units['zaalbar']
   self.assertEqual((u.health,u.stat(8),u.stat(9)),(hp,armor,suppression))
   self.assertEqual(u.blackboard[NAME],count)
   self.assertEqual(sum(e.id==BUFF for e in u.effects),1)
  self.assertEqual(sum(t.get('action')=='dispelled' for t in r.trace),2)
  self.assertFalse(r.full_encounter_ready);self.assertFalse(r.native_draw_order_verified)
 def test_native_initial_stat_scaling_can_yield_no_modifier(self):
  r=self.runtime(0);self.attack(r);self.attack(r);u=r.units['zaalbar']
  self.assertEqual(u.blackboard[NAME],2);self.assertEqual(u.health,9034)
  self.assertFalse(any(e.id==BUFF for e in u.effects));self.assertEqual(u.stat(8),400)
 def test_cached_roster_percent_aliases_are_not_applied_twice(self):
  r=self.runtime();u=r.units['zaalbar'];u.stats['23']=.5;u.stats['24']=.5
  self.assertEqual(u.stat(8),400);self.assertEqual(u.stat(9),200)
  self.attack(r);u=r.units['zaalbar']
  self.assertEqual(u.stat(8),417);self.assertEqual(u.stat(9),208)
  self.assertAlmostEqual(u.stat(23),.545);self.assertAlmostEqual(u.stat(49),.545)
  self.assertEqual(u.stat(6),1000)
 def test_full_turn_resets_counter_and_then_expires_defense(self):
  r=self.runtime();self.attack(r);self.attack(r)
  r.dispatch_lifecycle(25,'zaalbar');u=r.units['zaalbar']
  self.assertEqual(u.blackboard[NAME],0);self.assertEqual(u.stat(8),436)
  r.dispatch_lifecycle(32,'zaalbar');self.assertEqual(r.units['zaalbar'].stat(8),400)
  self.attack(r);self.assertEqual(r.units['zaalbar'].blackboard[NAME],1)
  self.assertEqual(r.units['zaalbar'].stat(8),417)
 def test_failure_after_displacement_rolls_back_the_whole_action(self):
  from copy import deepcopy
  r=self.runtime();self.attack(r);before=deepcopy(r.units)
  # A valid new starting handler followed by unsupported borrowed context
  # must not leave the increment, damage or removed defense committed.
  data=dict(r.data,effect=dict(r.data['effect']));bad=dict(data['effect'][BUFF]);bad['contextIndex']=[100]
  data['effect'][BUFF]=bad;r.data=data;r.scripts.effects=data['effect']
  with self.assertRaises(j.UnsupportedCombat):self.attack(r)
  self.assertEqual(r.units,before)
 def test_contextual_numeric_classification_uses_definition_coefficient(self):
  self.assertEqual(p.numeric_flags(49,0,0,set(),.09),(True,False))
  self.assertEqual(p.numeric_flags(49,0,0,set(),-.09),(False,True))
  self.assertEqual(p.contextual_amount(.5,0,0,2,.09,True),j.f32(.09))
  self.assertEqual(p.contextual_amount(.5,0,0,2,.09,False),j.f32(.18))

class TaggedDispelTests(unittest.TestCase):
 def runtime(self,quota=1):
  base=j.catalogue();effects={}
  for id,line in (('a','one'),('b','two')):
   effects[id]=modifier(id,1000,line=line);effects[id]['descriptiveTag']=[dict(tag='purge')]
  effects['dispel']=dict(id='dispel',type=5,target=[dict(unitSelect=4,battleSide=2)],effectedTag=[dict(tag='purge')],additiveAmountDecimal=str(quota*10000))
  data=dict(base,effect=effects,ability={id:dict(abilityType=7,effectReference=[dict(id=id)]) for id in effects})
  u=unit('owner')
  for id in effects:allow(u,id)
  return j.CombatRuntime([u],data)
 def test_instance_add_and_infliction_precede_first_tag_signals(self):
  r=self.runtime();r.execute('owner','a')
  self.assertEqual([t['event'] for t in r.trace if t.get('value')=='purge'],[50,60,28,59])
  r.trace=[];r.execute('owner','a')
  self.assertEqual([t['event'] for t in r.trace if t.get('value')=='purge'],[50,60])
 def test_quota_selects_original_instances_and_final_tag_notification_order(self):
  r=self.runtime();r.execute('owner','a');r.execute('owner','b');r.trace=[]
  r.execute('owner','dispel');self.assertEqual([p.id for p in r.units['owner'].effects],['b'])
  signals=[t['event'] for t in r.trace if t.get('value')=='purge']
  self.assertEqual(signals,[85,84,51]);self.assertIn('purge',r.units['owner'].tags)
  r.trace=[];r.execute('owner','dispel');self.assertFalse(r.units['owner'].effects)
  signals=[t['event'] for t in r.trace if t.get('value')=='purge']
  self.assertEqual(signals,[85,84,51,86,83,29])
 def test_plain_expiration_reports_instance_then_final_tag_removal(self):
  r=self.runtime();r.data['effect']['a']['expirationCondition']=[dict(conditionType=32)]
  r.execute('owner','a');r.trace=[];r.dispatch_lifecycle(32,'owner')
  self.assertEqual([t['event'] for t in r.trace if t.get('value')=='purge'],[51,29])
 def test_reentrant_reapplication_keeps_native_frozen_final_tag_notifications(self):
  r=self.runtime()
  r.data['effect']['renew']=dict(id='renew',type=9,target=[dict(unitSelect=4,battleSide=2)],triggerCondition=[dict(conditionType=51,conditionValue='purge')],effectReference=[dict(id='b')])
  r.install_script(dict(effectRefs=['renew']),'owner');r.execute('owner','a');r.trace=[]
  r.execute('owner','dispel')
  self.assertEqual([t['event'] for t in r.trace if t.get('value')=='purge'],[85,84,51,50,60,28,59,86,83,29])
  self.assertIn('purge',r.units['owner'].tags);self.assertEqual([p.id for p in r.units['owner'].effects],['renew','b'])
 def test_resistible_multitag_fractional_and_cross_type_disallows_are_explicit(self):
  for change in (dict(applyType=2),dict(effectedTag=[dict(tag='purge'),dict(tag='other')]),dict(additiveAmountDecimal='15000')):
   r=self.runtime();r.data['effect']['dispel'].update(change)
   with self.assertRaises(j.UnsupportedCombat):r.execute('owner','dispel')
  r=self.runtime();r.data['effect']['b']['param']=['TAUNT']
  r.execute('owner','a');r.execute('owner','b')
  with self.assertRaises(j.UnsupportedCombat):r.execute('owner','dispel')

if __name__=='__main__':unittest.main()
