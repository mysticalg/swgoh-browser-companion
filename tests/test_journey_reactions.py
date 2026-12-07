"""Source-derived attack/counter phase replay with explicit tactic pools/draws."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import journey_reactions as reactions
from test_journey_combat import unit,allow,hit

DAMAGE='basicability_zaalbar_damage_u06'

class NativeReactionTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.data=j.catalogue()
 def runtime(self,chance=1):
  a=unit('attacker',health=9500,**{'58':1});b=unit('defender','opponent',health=8000,**{'58':chance})
  for u in (a,b):allow(u,'basicability_zaalbar',5)
  r=j.CombatRuntime([a,b],self.data)
  return r,dict(target_pools={'attacker':['defender'],'defender':['attacker']},enemy_order=['defender'])
 def decisions(self,roll=0):return [hit(DAMAGE,'defender',counterRoll=roll,counterTargetIndex=0),hit(DAMAGE,'attacker')]
 def test_native_basic_counter_is_deferred_until_root_recovery_and_cannot_chain(self):
  r,inputs=self.runtime();r.replay_attack_phase('attacker','basicability_zaalbar',5,'defender',self.decisions(),**inputs)
  self.assertEqual((r.units['attacker'].health,r.units['defender'].health),(8400,7400))
  counters=[t for t in r.trace if t.get('action')=='counter executed'];self.assertEqual(len(counters),1)
  self.assertEqual(counters[0]['unit'],'defender')
  phase=next(i for i,t in enumerate(r.trace) if t.get('action')=='counter phase started')
  end=next(i for i,t in enumerate(r.trace) if t.get('event')==10 and t['recipient']=='attacker');self.assertLess(end,phase)
  self.assertEqual(sum(t.get('action')=='counter roll' for t in r.trace),1)
  self.assertIsNone(r._counter_frame);self.assertFalse(r.full_encounter_ready);self.assertFalse(r.native_draw_order_verified)
 def test_strict_counter_roll_threshold_and_zero_chance_still_requires_observed_roll(self):
  for chance,roll,expected in [(0,0,0),(.25,25,0),(.25,24,1),(1,99,1)]:
   with self.subTest(chance=chance,roll=roll):
    r,inputs=self.runtime(chance);r.replay_attack_phase('attacker','basicability_zaalbar',5,'defender',self.decisions(roll),**inputs)
    self.assertEqual(sum(t.get('action')=='counter executed' for t in r.trace),expected)
  r,inputs=self.runtime(0);before=deepcopy(r.units)
  with self.assertRaisesRegex(j.UnsupportedCombat,'counterRoll'):r.replay_attack_phase('attacker','basicability_zaalbar',5,'defender',[hit(DAMAGE,'defender')],**inputs)
  self.assertEqual(r.units,before);self.assertEqual(r.trace,[])
 def test_stun_flee_and_source_stealth_prevent_counter_draws(self):
  for mode in ('stun','typed-stun','flee','stealth'):
   with self.subTest(mode=mode):
    r,inputs=self.runtime()
    if mode=='stun':r.units['defender'].base_tags.add('paralysis_debuff');r.units['defender'].refresh_tags()
    elif mode=='typed-stun':r.units['defender'].effects.append(j.Persistent('typed-stun',{'custom_tag'},kind=3))
    elif mode=='flee':r.units['defender'].fled=True
    else:r.units['attacker'].stats['59']=-1
    r.replay_attack_phase('attacker','basicability_zaalbar',5,'defender',[hit(DAMAGE,'defender')],**inputs)
    self.assertFalse(any(t.get('action')=='counter roll' for t in r.trace))
 def test_counter_retargets_to_highest_taunt_and_prefers_original_attacker_only_if_eligible(self):
  r,inputs=self.runtime();taunter=unit('taunter',health=5000,**{'59':1});r=j.CombatRuntime([*r.units.values(),taunter],self.data)
  inputs['target_pools'].update(defender=['attacker','taunter'],taunter=['defender'])
  r.replay_attack_phase('attacker','basicability_zaalbar',5,'defender',[hit(DAMAGE,'defender',counterRoll=0,counterTargetIndex=0),hit(DAMAGE,'taunter')],**inputs)
  self.assertEqual(r.units['taunter'].health,3400);self.assertEqual(r.units['attacker'].health,10000)
  units={'a':unit('a',**{'59':-1}),'b':unit('b',**{'59':-1})}
  self.assertEqual(reactions.targets(units,['a','b'],'b'),['b'])
  units['b'].stats['59']=0;self.assertEqual(reactions.targets(units,['a','b'],'a'),['b'])
 def test_two_defenders_follow_explicit_enemy_order_with_ordinal_decisions(self):
  data=dict(self.data,effect=dict(self.data['effect']),ability=dict(self.data['ability']))
  area=deepcopy(data['effect'][DAMAGE]);area.update(id='area',target=[dict(unitSelect=1,battleSide=3,healthState=2,battleDeploymentState=2)])
  data['effect']['area']=area;data['ability']['area']=dict(abilityType=7,effectReference=[dict(id='area')])
  a=unit('a',**{'58':1});allow(a,'area')
  b=unit('b','opponent',**{'58':1});c=unit('c','opponent',**{'58':1})
  for u in (b,c):allow(u,'basicability_zaalbar',5)
  r=j.CombatRuntime([a,b,c],data)
  tape=[hit('area',target,counterRoll=0,counterTargetIndex=0) for target in ('b','c')]+[hit(DAMAGE,'a',occurrence=n) for n in (0,1)]
  r.replay_attack_phase('a','area',-1,None,tape,target_pools={'a':['b','c'],'b':['a'],'c':['a']},enemy_order=['c','b'])
  self.assertEqual([t['unit'] for t in r.trace if t.get('action')=='counter executed'],['c','b'])
  self.assertEqual(r.units['a'].health,6800)
 def test_missing_basic_target_choice_death_or_phase_order_roll_back_entire_attack(self):
  for mode in ('basic','choice','missing-choice','death','order','invalid-pool'):
   with self.subTest(mode=mode):
    r,inputs=self.runtime();tape=self.decisions()
    if mode=='basic':r.units['defender'].abilities.clear()
    elif mode=='choice':tape[0]['counterTargetIndex']=1
    elif mode=='missing-choice':del tape[0]['counterTargetIndex']
    elif mode=='death':r.units['attacker'].health=1
    elif mode=='invalid-pool':inputs['target_pools']['defender']=[{}]
    else:inputs['enemy_order']=[]
    before=deepcopy(r.units)
    with self.assertRaises(j.UnsupportedCombat):r.replay_attack_phase('attacker','basicability_zaalbar',5,'defender',tape,**inputs)
    self.assertEqual(r.units,before);self.assertEqual(r.trace,[]);self.assertIsNone(r._counter_frame)
 def test_no_counter_effects_do_not_require_rolls(self):
  r,inputs=self.runtime();data=dict(self.data,ability=dict(self.data['ability']),effect=dict(self.data['effect']))
  effect=deepcopy(data['effect'][DAMAGE]);effect['id']='no-counter';effect['param'].append('NO_COUNTER_ATTACK');data['effect'][effect['id']]=effect
  data['ability']['no-counter']=dict(abilityType=7,effectReference=[dict(id=effect['id'])]);r.data=data;r.scripts.effects=data['effect'];allow(r.units['attacker'],'no-counter')
  r.replay_attack_phase('attacker','no-counter',-1,'defender',[hit('no-counter','defender')],**inputs)
  self.assertFalse(any(t.get('action')=='counter roll' for t in r.trace))

if __name__=='__main__':unittest.main()
