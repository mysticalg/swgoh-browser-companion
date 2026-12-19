"""Round notifications/counters and native delayed-dispel graph components."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import journey_turns as t
from test_journey_combat import unit,allow,hit

BASIC='basicability_zaalbar';DAMAGE='basicability_zaalbar_damage_u06'

class NativeRoundTests(unittest.TestCase):
 def runtime(self,counter=False):
  a=unit('a');b=unit('b','opponent',**{'58':1 if counter else 0})
  for u in (a,b):allow(u,BASIC,5);u.action_count_min=u.action_count_max=1
  r=j.CombatRuntime([a,b]);r.configure_native_targeting(dict(player=[dict(id='a',slot=0,role=1)],opponent=[dict(id='b',slot=0,role=1)]),dict(player=4,opponent=0))
  return r
 def phase(self,r,*,owner='a',end_round=False,counter=False):
  target='b' if owner=='a' else 'a'
  decisions=[hit(DAMAGE,target,counterRoll=0 if counter else 99,**dict(counterTargetIndex=0) if counter else {})]
  if counter:decisions.append(hit(DAMAGE,owner))
  return r.replay_native_attack_phase(owner,BASIC,5,target,decisions,end_turn=True,end_round=end_round)
 def snapshot(self,r):return deepcopy((r.units,r.trace,r.action_states,r.round_state,r.criteria,r.deaths,r.outcome))
 def effects(self,r,rows):
  r.data=dict(r.data,effect=dict(r.data['effect']));r.data['effect'].update(rows);r.scripts.effects=r.data['effect']
 def handler(self,id,event,child,*,priority=0,value=''):
  return dict(id=id,type=9,target=[dict(unitSelect=4,battleSide=2,healthState=2,battleDeploymentState=2)],triggerCondition=[dict(conditionType=event,conditionValue=value,priority=priority)],effectReference=[dict(id=child)])
 def mark(self,id,name,value=1):return dict(id=id,type=21,param=['BLACKBOARD_OVERRIDE'],target=[dict(unitSelect=4,battleSide=2,healthState=2,battleDeploymentState=2)],blackboardName=name,additiveAmountDecimal=value*10000)
 def test_end_of_round_completes_before_round_count_even_with_opposite_priorities(self):
  r=self.runtime();self.effects(r,{'eor':self.handler('eor',2,'mark-eor',priority=1),'count':self.handler('count',1,'mark-count',priority=999999),'mark-eor':self.mark('mark-eor','eor'),'mark-count':self.mark('mark-count','count')})
  for id in ('eor','count'):r.install_script(dict(effectRefs=[id]),'a')
  self.phase(r,end_round=True)
  self.assertEqual([x['effect'] for x in r.trace if x.get('action')=='triggered'],['eor','count'])
  self.assertEqual(r.units['a'].blackboard,dict(RECENT_DAMAGE_VALUE=1600,eor=1,count=1))
  self.assertEqual(r.round_state.turn_count,1);self.assertEqual(r.round_state.player_turn_count,1)
  self.assertTrue(r.trace[-1]['roundEndExecuted']);self.assertFalse(r.trace[-1]['recordingSupported'])
 def test_handler_installed_by_end_of_round_participates_in_same_round_count_pass(self):
  r=self.runtime();self.effects(r,{'install':self.handler('install',2,'new-counter'),'new-counter':self.handler('new-counter',1,'mark'),'mark':self.mark('mark','new-counter-ran')})
  r.install_script(dict(effectRefs=['install']),'a');self.phase(r,end_round=True)
  self.assertEqual(r.units['a'].blackboard['new-counter-ran'],1)
  self.assertEqual([x['effect'] for x in r.trace if x.get('action')=='triggered'],['install','new-counter'])
 def test_counter_and_round_start_notification_order_with_separate_side_totals(self):
  r=self.runtime(counter=True);r.start_round();r.dispatch_lifecycle(25,'a');self.phase(r,counter=True,end_round=True)
  self.assertEqual((r.round_state.turn_count,r.round_state.player_turn_count,r.round_state.opponent_turn_count),(1,1,0))
  r.start_round();r.dispatch_lifecycle(25,'b');self.phase(r,owner='b',end_round=True)
  self.assertEqual((r.round_state.turn_count,r.round_state.player_turn_count,r.round_state.opponent_turn_count),(2,1,1))
  self.assertFalse(r.round_state.started);self.assertFalse(r.round_state.move_started);self.assertIsNone(r.round_state.pending_owner)
  self.assertEqual([x['event'] for x in r.trace if x.get('event') in (1,2,3)],[3,2,1,3,2,1])
  self.assertEqual(sum(x.get('action')=='counter executed' for x in r.trace),1)
 def test_original_oneup_dispeller_runs_at_round_count_after_end_of_round(self):
  r=self.runtime();r.install_script(dict(effectRefs=['uniqueability_dispel_myself_of_1up_effects']),'a')
  # Explicit observed pool-limit state; the original dispeller graph is unchanged.
  marker=j.Persistent('observed-oneup',{'jedi_health_limit'},stat=1,multiplier=.1,kind=20)
  r.units['a'].effects.append(marker);r.units['a'].refresh_tags();self.phase(r)
  self.assertIn('jedi_health_limit',r.units['a'].tags)
  r.finish_round();self.assertNotIn('jedi_health_limit',r.units['a'].tags)
  self.assertTrue(any(x.get('action')=='triggered' and x.get('effect')=='uniqueability_dispel_myself_of_1up_effects' and x.get('event')==1 for x in r.trace))
 def test_round_start_is_separate_from_round_count_and_cannot_be_repeated(self):
  r=self.runtime();self.effects(r,{'s':self.handler('s',3,'mark'),'mark':self.mark('mark','started')})
  r.install_script(dict(effectRefs=['s']),'a');r.start_round()
  self.assertEqual(r.units['a'].blackboard['started'],1);self.assertEqual(r.round_state.turn_count,0)
  self.assertFalse(any(x.get('event')==1 for x in r.trace));before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'already in progress'):r.start_round()
  self.assertEqual(self.snapshot(r),before)
 def test_pending_round_blocks_other_combat_mutations_and_duplicate_finish(self):
  r=self.runtime();self.phase(r);before=self.snapshot(r)
  for call in (lambda:r.execute('a',BASIC,5,'b',[hit(DAMAGE,'b')]),lambda:r.dispatch_lifecycle(3),lambda:r.initialize_passives(),lambda:r.install_script(dict(effectRefs=['taunt_buff_2turn']),'a'),lambda:self.phase(r),lambda:r.start_round()):
   with self.assertRaisesRegex(j.UnsupportedCombat,'pending native round'):call()
   self.assertEqual(self.snapshot(r),before)
  r.finish_round();before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'No completed'):r.finish_round()
  self.assertEqual(self.snapshot(r),before)
 def test_late_missing_decision_rolls_back_both_notifications_and_counter_increment(self):
  r=self.runtime();damage=dict(id='late-damage',type=1,param=['ATTACK_DAMAGE','NO_HEALTH_STEAL'],multiplierAmountDecimal=1000,target=[dict(unitSelect=4,battleSide=2,healthState=2,battleDeploymentState=2)])
  self.effects(r,{'eor':self.handler('eor',2,'mark'),'count':self.handler('count',1,'late-damage'),'mark':self.mark('mark','eor-ran'),'late-damage':damage})
  for id in ('eor','count'):r.install_script(dict(effectRefs=[id]),'a')
  self.phase(r);before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'hit decision'):r.finish_round()
  self.assertEqual(self.snapshot(r),before)
  r.finish_round([hit('late-damage','a')]);self.assertEqual(r.units['a'].blackboard['eor-ran'],1);self.assertEqual(r.units['a'].health,9900)
 def test_combined_phase_and_round_failure_rolls_back_earlier_attack(self):
  r=self.runtime();self.effects(r,{'count':self.handler('count',1,'unknown-hit'),'unknown-hit':dict(id='unknown-hit',type=1,param=['ATTACK_DAMAGE'],multiplierAmountDecimal=1000,target=[dict(unitSelect=4,battleSide=2,healthState=2,battleDeploymentState=2)])})
  r.install_script(dict(effectRefs=['count']),'a');before=self.snapshot(r)
  with self.assertRaises(j.UnsupportedCombat):self.phase(r,end_round=True)
  self.assertEqual(self.snapshot(r),before)
 def test_local_resolution_does_not_skip_second_notification_or_submit_a_win(self):
  r=self.runtime();self.effects(r,{'eor':self.handler('eor',2,'resolve'),'resolve':dict(id='resolve',type=27,param=['VICTORY'],target=[]),'count':self.handler('count',1,'mark'),'mark':self.mark('mark','after-signal')})
  for id in ('eor','count'):r.install_script(dict(effectRefs=[id]),'a')
  self.phase(r,end_round=True)
  self.assertEqual(r.outcome,'VICTORY');self.assertEqual(r.units['a'].blackboard['after-signal'],1)
  self.assertFalse(r.full_encounter_ready);self.assertFalse(r.criteria.snapshot()['complete'])
  with self.assertRaisesRegex(j.UnsupportedCombat,'encounter/death'):r.start_round()
 def test_cleanup_flags_and_deaths_remain_guarded_without_discarding_pending_round(self):
  for flag in ('unload_on_turn_end','remove_on_turn_end'):
   r=self.runtime();self.phase(r);setattr(r.units['b'],flag,True);before=self.snapshot(r)
   with self.assertRaisesRegex(j.UnsupportedCombat,'unloading/removal'):r.finish_round()
   self.assertEqual(self.snapshot(r),before)
   setattr(r.units['b'],flag,False);r.finish_round();self.assertEqual(r.round_state.turn_count,1)
  r=self.runtime();self.phase(r);r.units['b'].health=0;r.units['b'].alive=False;before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'death ordering'):r.finish_round()
  self.assertEqual(self.snapshot(r),before)
 def test_native_round_counters_wrap_signed32_and_validate_owner(self):
  s=t.RoundState(turn_count=2147483647,player_turn_count=2147483647);s.increment('player')
  self.assertEqual((s.turn_count,s.player_turn_count,s.opponent_turn_count),(-2147483648,-2147483648,0))
  s.increment('opponent');self.assertEqual(s.opponent_turn_count,1)
  before=deepcopy(s)
  with self.assertRaises(t.UnsupportedTurn):s.increment('unknown')
  self.assertEqual(s,before)
 def test_round_option_requires_turn_tail_and_is_not_truthy_coerced(self):
  for end_turn,end_round in ((False,True),(True,1)):
   r=self.runtime();before=self.snapshot(r)
   with self.assertRaises(j.UnsupportedCombat):r.replay_native_attack_phase('a',BASIC,5,'b',[hit(DAMAGE,'b',counterRoll=99)],end_turn=end_turn,end_round=end_round)
   self.assertEqual(self.snapshot(r),before)

if __name__=='__main__':unittest.main()
