"""Native action gates, callback attribution and connected turn-tail replay."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import journey_turns as t
from test_journey_combat import unit,allow,hit

BASIC='basicability_zaalbar';DAMAGE='basicability_zaalbar_damage_u06'
SPECIAL='specialability_zaalbar01';SPECIAL_DAMAGE='specialability_zaalbar01_damage_u05'

class NativeTurnTests(unittest.TestCase):
 def runtime(self,counter=False,kind=j.CombatRuntime):
  a=unit('a');a.action_count_min=a.action_count_max=1
  b=unit('b','opponent',**{'58':1 if counter else 0})
  for u in (a,b):allow(u,BASIC,5);allow(u,SPECIAL,4,'special')
  r=kind([a,b]);r.configure_native_targeting(dict(player=[dict(id='a',slot=0,role=1)],opponent=[dict(id='b',slot=0,role=1)]),dict(player=4,opponent=0))
  return r
 def phase(self,r,*,special=False,counter=False,end_turn=True):
  rows=[hit(SPECIAL_DAMAGE if special else DAMAGE,'b',counterRoll=0 if counter else 99,**dict(counterTargetIndex=0) if counter else {})]
  if counter:rows.append(hit(DAMAGE,'a'))
  return r.replay_native_attack_phase('a',SPECIAL if special else BASIC,4 if special else 5,'b',rows,end_turn=end_turn)
 def handler(self,r,id,event,value=''):
  data=dict(r.data,effect=dict(r.data['effect']))
  target=dict(unitSelect=4,battleSide=2,healthState=2,battleDeploymentState=2)
  data['effect'][id]=dict(id=id,type=9,target=[target],triggerCondition=[dict(conditionType=event,conditionValue=value)],effectReference=[dict(id='observe')])
  data['effect']['observe']=dict(id='observe',type=11,target=[target]);r.data=data;r.scripts.effects=data['effect'];r.install_script(dict(effectRefs=[id]),'a')
 def test_native_action_and_queue_gates_cover_each_stopping_reason(self):
  complete=t.ActionState('u',actions=1,maximum=1,move_state=2)
  self.assertEqual(t.pending_actions([complete],check_queues=True),[])
  for row in (replace(complete,actions=0),replace(complete,move_state=1),replace(complete,queued=1)):
   self.assertEqual(t.pending_actions([row],check_queues=True),['u'])
  for row in (replace(complete,actions=0,health=0),replace(complete,actions=0,stunned=True),replace(complete,actions=0,fled=True),replace(complete,queued=1)):
   self.assertEqual(t.pending_actions([row],check_queues=False),[])
  self.assertEqual(t.pending_actions([replace(complete,move_state=1,health=0)],check_queues=True),['u'])
 def test_counter_pending_precedes_end_turn_and_end_latch_prevents_duplicate(self):
  flags=dict(counter_pending=False,end_reached=False,move_started=True,prevent_before_move=True,check_queues=True)
  self.assertEqual(t.tail_state([],**flags),38)
  self.assertEqual(t.tail_state([],**dict(flags,counter_pending=True)),35)
  self.assertEqual(t.tail_state([],**dict(flags,counter_pending=True,end_reached=True)),35)
  self.assertIsNone(t.tail_state([],**dict(flags,end_reached=True)))
  self.assertIsNone(t.tail_state([],**dict(flags,move_started=False)))
  self.assertEqual(t.tail_state([],**dict(flags,move_started=False,prevent_before_move=False)),38)
 def test_signed_native_cooldown_arithmetic_and_tier_maximum(self):
  for maximum,current,expected in ((3,3,2),(3,0,0),(3,99,3),(0,1,0),(32767,-2147483648,32767),(3,-1,0)):
   self.assertEqual(t.cooldown(current,maximum,decrement=True),expected)
  self.assertEqual(t.cooldown_definition(dict(cooldown=4,cooldownType=1,tier=[dict(cooldownMaxOverride=2)]),0),(2,1))
  self.assertEqual(t.cooldown_definition(dict(cooldown=4,tier=[dict(cooldownMaxOverride=0)]),0),(4,1))
  self.assertEqual(t.set_cooldown(3,3,2,actual_type=1,requested_type=0),2)
  self.assertEqual(t.set_cooldown(99,3,2,actual_type=1),3)
  for current,maximum in ((True,3),(0,True),(0,-1),(0,32768),(1<<31,3)):
   with self.assertRaises(t.UnsupportedTurn):t.cooldown(current,maximum)
 def test_native_special_sets_cooldown_after_start_callbacks_before_damage(self):
  class Observed(j.CombatRuntime):
   def _emit(self,event,recipient=None,*args,**kw):
    if event in (37,35,12,32):self.trace.append(dict(observedCallback=event,cooldown=self.units['a'].cooldowns.get(SPECIAL,0)))
    return super()._emit(event,recipient,*args,**kw)
   def _damage(self,e,source,target,tape,context_value=0.0,*,stat_attacker=None):
    self.trace.append(dict(observedDamage=e['id'],cooldown=self.units['a'].cooldowns.get(SPECIAL,0)))
    return super()._damage(e,source,target,tape,context_value,stat_attacker=stat_attacker)
  r=self.runtime(kind=Observed);self.phase(r,special=True)
  observed=[(x.get('observedCallback',x.get('observedDamage')),x['cooldown']) for x in r.trace if 'observedCallback' in x or 'observedDamage' in x]
  self.assertEqual(observed,[(37,0),(35,0),(SPECIAL_DAMAGE,3),(12,3),(32,3)])
  self.assertEqual(r.units['a'].cooldowns[SPECIAL],2)
 def test_deferred_counter_precedes_turn_end_and_only_actor_cooldowns_decrease(self):
  r=self.runtime(counter=True)
  for u in r.units.values():u.cooldowns[SPECIAL]=3
  self.phase(r,counter=True)
  self.assertEqual((r.units['a'].cooldowns[SPECIAL],r.units['b'].cooldowns[SPECIAL]),(2,3))
  counter=next(i for i,x in enumerate(r.trace) if x.get('action')=='counter executed')
  end=next(i for i,x in enumerate(r.trace) if x.get('event')==32)
  cooldown=next(i for i,x in enumerate(r.trace) if x.get('action')=='turn cooldown processed')
  self.assertLess(counter,end);self.assertLess(end,cooldown)
  self.assertEqual((r.action_states['a'].actions,r.action_states['a'].maximum,r.action_states['a'].move_state),(0,0,0))
  self.assertEqual((r.action_states['b'].actions,r.action_states['b'].maximum,r.action_states['b'].move_state),(1,0,2))
  self.assertFalse(r.full_encounter_ready);self.assertFalse(r.trace[-1]['roundEndExecuted'])
 def test_old_phase_mode_does_not_silently_execute_a_turn_tail(self):
  r=self.runtime();r.units['a'].cooldowns[SPECIAL]=3;self.phase(r,end_turn=False)
  self.assertEqual(r.units['a'].cooldowns[SPECIAL],3);self.assertFalse(any(x.get('event')==32 for x in r.trace))
 def test_unknown_random_multi_action_budget_is_guarded_without_any_mutation(self):
  for limits in ((None,None),(0,0),(1,2),(2,2),(True,True)):
   r=self.runtime();r.units['a'].action_count_min,r.units['a'].action_count_max=limits;before=deepcopy((r.units,r.action_states,r.trace))
   with self.assertRaisesRegex(j.UnsupportedCombat,'single-action'):self.phase(r)
   self.assertEqual((r.units,r.action_states,r.trace),before)
 def test_end_turn_script_resolution_rolls_back_damage_cooldowns_stats_and_actions(self):
  r=self.runtime();self.handler(r,'finish',32)
  r.data['effect']['observe'].update(type=27,param=['VICTORY'],target=[])
  before=deepcopy((r.units,r.action_states,r.criteria,r.trace,r.deaths))
  with self.assertRaisesRegex(j.UnsupportedCombat,'End-of-turn death/resolution'):self.phase(r,special=True)
  self.assertEqual((r.units,r.action_states,r.criteria,r.trace,r.deaths),before)
 def test_native_ability_callback_uses_all_tags_and_owner_associate_not_selected_enemy(self):
  r=self.runtime();id='specialability_capitalstardestroyer02_ONBOARDING';allow(r.units['a'],id,-1,'special');r.units['a'].categories.add('owner-category')
  for name,event,value in [('start-special',37,'aoe'),('start-move',35,'aoe'),('end-special',12,'aoe'),('end-move',10,'aoe'),('own-category',35,'owner-category'),('wrong-id',35,id)]:self.handler(r,name,event,value)
  damage=r.data['ability'][id]['effectReference'][0]['id']
  r.execute('a',id,-1,'b',[hit(damage,'b')])
  triggered=[x['effect'] for x in r.trace if x.get('action')=='triggered']
  self.assertEqual(triggered,['start-special','start-move','own-category','end-special','end-move'])
 def test_no_descriptive_tags_do_not_fabricate_ability_id_callback_tag(self):
  r=self.runtime();self.handler(r,'wrong-id',35,BASIC)
  r.data=dict(r.data,ability=dict(r.data['ability']));r.data['ability'][BASIC]=dict(r.data['ability'][BASIC],descriptiveTag=[])
  r.execute('a',BASIC,5,'b',[hit(DAMAGE,'b')])
  self.assertFalse(any(x.get('action')=='triggered' for x in r.trace))
 def test_source_catalogue_retains_fixed_and_multi_action_ranges(self):
  d=j.catalogue()
  self.assertEqual((d['unit']['ZAALBAR:FOUR_STAR']['actionCountMin'],d['unit']['ZAALBAR:FOUR_STAR']['actionCountMax']),(1,1))
  self.assertTrue(any(u['actionCountMax']>1 for u in d['unit'].values()))
 def test_pending_move_or_queue_is_not_discarded_to_manufacture_turn_end(self):
  for changes in (dict(queued=1),dict(move_state=1)):
   r=self.runtime();r.action_states['b']=replace(r.action_states['b'],**changes)
   before=deepcopy((r.units,r.action_states,r.trace))
   with self.assertRaisesRegex(j.UnsupportedCombat,'Outstanding native'):self.phase(r)
   self.assertEqual((r.units,r.action_states,r.trace),before)
 def test_native_full_turn_expiry_uses_start_then_connected_end_callbacks(self):
  r=self.runtime();r.install_script(dict(effectRefs=['taunt_buff_2turn']),'a')
  for number in (1,2):
   r.dispatch_lifecycle(25,'a');self.phase(r)
   self.assertEqual('taunt_buff' in r.units['a'].tags,number==1)
   r.finish_round()
  self.assertEqual(sum(x.get('action')=='native turn tail replayed' for x in r.trace),2)

if __name__=='__main__':unittest.main()
