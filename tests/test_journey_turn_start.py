"""Connected native ready state/start conditions; not complete encounter clears."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import journey_turns as t
import journey_reactions as reactions
from test_journey_combat import unit,allow,hit

BASIC='basicability_zaalbar';DAMAGE='basicability_zaalbar_damage_u06'

class NativeTurnStartTests(unittest.TestCase):
 def test_counter_preparation_resets_bonus_counts_except_recent_summons_without_clearing_queues(self):
  r=self.runtime();r.units['b'].recently_summoned=True
  for id in ('a','b'):
   r.units[id].bonus_moves_given['native-effect']=2
   r.action_states[id]=replace(r.action_states[id],actions=3,maximum=5,move_state=2,queued=2,awaiting_opening=True)
  summon_before=r.action_states['b']
  r._prepare_counter_actions(reactions.CounterFrame('a',{},[],targeting=r.native_targeting))
  actor=r.action_states['a'];self.assertEqual((actor.actions,actor.maximum,actor.move_state,actor.queued,actor.awaiting_opening),(0,0,0,2,True))
  self.assertEqual(r.units['a'].bonus_moves_given,{})
  self.assertEqual(r.action_states['b'],summon_before);self.assertEqual(r.units['b'].bonus_moves_given,{'native-effect':2})
 def runtime(self,kind=j.CombatRuntime):
  a=unit('a');b=unit('b','opponent')
  for u in (a,b):allow(u,BASIC,5);u.action_count_min=u.action_count_max=1
  r=kind([a,b]);r.configure_native_targeting(dict(player=[dict(id='a',slot=0,role=1)],opponent=[dict(id='b',slot=0,role=1)]),dict(player=4,opponent=0))
  return r
 def snapshot(self,r):return deepcopy((r.units,r.action_states,r.round_state,r.trace,r.criteria,r.deaths,r.outcome))
 def phase(self,r,owner='a',end_turn=True,end_round=True):
  target='b' if owner=='a' else 'a'
  return r.replay_native_attack_phase(owner,BASIC,5,target,[hit(DAMAGE,target,counterRoll=99)],end_turn=end_turn,end_round=end_round)
 def test_ready_state_is_initialized_before_own_start_condition_and_preserves_other_actions(self):
  class Observe(j.CombatRuntime):
   def _emit(self,event,recipient=None,*args,**kw):
    if event==25:self.trace.append(dict(observedReady=self.action_states[recipient],bonusCounts={id:len(u.bonus_moves_given) for id,u in self.units.items()},counterPending=self.round_state.counter_pending,endReached=self.round_state.end_reached))
    return super()._emit(event,recipient,*args,**kw)
  r=self.runtime(Observe);r.start_round()
  r.action_states['a']=replace(r.action_states['a'],actions=5,maximum=9,move_state=2,queued=4)
  r.action_states['b']=replace(r.action_states['b'],actions=3,maximum=6,move_state=2,queued=2)
  other=r.action_states['b']
  for u in r.units.values():u.bonus_moves_given['effect-guid']=8
  r.begin_turn('a',0)
  row=next(x for x in r.trace if 'observedReady' in x);ready=row['observedReady']
  self.assertEqual((ready.actions,ready.maximum,ready.move_state,ready.queued,ready.awaiting_opening),(0,1,0,0,True))
  self.assertEqual(row['bonusCounts'],dict(a=0,b=0));self.assertTrue(row['counterPending']);self.assertFalse(row['endReached'])
  self.assertEqual(r.action_states['b'],other);self.assertEqual(r.round_state.turn_owner,'a')
 def test_unchanged_native_buff_expiry_runs_through_connected_start_move_counter_tail_and_round(self):
  r=self.runtime();r.install_script(dict(effectRefs=['taunt_buff_2turn']),'a')
  for turn in (1,2):
   r.start_round();r.begin_turn('a',0);self.phase(r)
   self.assertEqual('taunt_buff' in r.units['a'].tags,turn==1)
   self.assertFalse(r.action_states['a'].awaiting_opening);self.assertIsNone(r.round_state.turn_owner)
  self.assertEqual(r.round_state.turn_count,2)
  self.assertEqual([x['event'] for x in r.trace if x.get('event') in (3,25,32,2,1)],[3,25,32,2,1]*2)
  self.assertFalse(r.full_encounter_ready);self.assertFalse(r.criteria.snapshot()['complete'])
 def test_fixed_range_still_requires_an_explicit_bound_one_draw_and_random_range_uses_offset(self):
  self.assertEqual(t.action_count(1,1,0),1)
  for offset in (None,True,1,-1):
   with self.assertRaises(t.UnsupportedTurn):t.action_count(1,1,offset)
  self.assertEqual([t.action_count(1,3,x) for x in range(3)],[1,2,3])
  self.assertEqual(t.action_span(2147483647,-2147483648),2)
  self.assertEqual(t.action_count(2147483647,-2147483648,1),-2147483648)
  for minimum,maximum in ((None,None),(True,True),(3,1),(0,2147483647),(1<<31,1)):
   with self.assertRaises(t.UnsupportedTurn):t.action_span(minimum,maximum)
 def test_multi_action_ready_state_does_not_misrepresent_counter_phase_as_a_complete_turn(self):
  r=self.runtime();r.units['a'].action_count_min=1;r.units['a'].action_count_max=3;r.start_round();r.begin_turn('a',2)
  self.assertEqual(r.action_states['a'].maximum,3);before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'multi-action'):self.phase(r,end_turn=False,end_round=False)
  self.assertEqual(self.snapshot(r),before)
 def test_duplicate_start_and_low_level_bypass_are_rejected_without_mutation(self):
  r=self.runtime();r.start_round();r.begin_turn('a',0);before=self.snapshot(r)
  for call in (lambda:r.begin_turn('a',0),lambda:r.dispatch_lifecycle(25,'a'),lambda:r.execute('a',BASIC,5,'b',[hit(DAMAGE,'b')]),lambda:self.phase(r,owner='b')):
   with self.assertRaises(j.UnsupportedCombat):call()
   self.assertEqual(self.snapshot(r),before)
  self.phase(r);r.start_round();r.begin_turn('b',0);self.phase(r,owner='b')
  self.assertEqual((r.round_state.player_turn_count,r.round_state.opponent_turn_count),(1,1))
 def test_failed_start_callback_rolls_back_ready_flags_counters_effects_and_criteria(self):
  r=self.runtime();target=dict(unitSelect=4,battleSide=2,healthState=2,battleDeploymentState=2)
  r.data=dict(r.data,effect=dict(r.data['effect']));r.data['effect'].update({'start-hit':dict(id='start-hit',type=9,target=[target],triggerCondition=[dict(conditionType=25)],effectReference=[dict(id='hit')]),'hit':dict(id='hit',type=1,param=['ATTACK_DAMAGE','NO_HEALTH_STEAL'],multiplierAmountDecimal=1000,target=[target])});r.scripts.effects=r.data['effect']
  r.install_script(dict(effectRefs=['start-hit']),'a');r.start_round();r.units['b'].bonus_moves_given['keep']=1;before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'hit decision'):r.begin_turn('a',0)
  self.assertEqual(self.snapshot(r),before)
  r.begin_turn('a',0,[hit('hit','a')]);self.assertEqual(r.units['a'].health,9900)
  self.assertEqual(r.units['b'].bonus_moves_given,{})
 def test_separate_component_phase_can_finish_tail_and_round_once(self):
  r=self.runtime();r.start_round();r.begin_turn('a',0);self.phase(r,end_turn=False,end_round=False);before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'opening move'):self.phase(r,end_turn=False,end_round=False)
  self.assertEqual(self.snapshot(r),before)
  r.finish_turn();r.finish_round();self.assertEqual(r.round_state.turn_count,1)
  with self.assertRaisesRegex(j.UnsupportedCombat,'No completed'):r.finish_turn()
 def test_missing_round_owner_range_and_pending_move_guards_precede_mutation(self):
  r=self.runtime();before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'round-start'):r.begin_turn('a',0)
  self.assertEqual(self.snapshot(r),before);r.start_round()
  for owner,offset in (('missing',0),('a',None),('a',1)):
   before=self.snapshot(r)
   with self.assertRaises(j.UnsupportedCombat):r.begin_turn(owner,offset)
   self.assertEqual(self.snapshot(r),before)
  r.action_states['b']=replace(r.action_states['b'],move_state=1);before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'Outstanding'):r.begin_turn('a',0)
  self.assertEqual(self.snapshot(r),before)
 def test_move_entry_latch_and_meter_reset_precede_ability_callbacks_without_resetting_other_units(self):
  class Observe(j.CombatRuntime):
   def _emit(self,event,recipient=None,*args,**kw):
    if event in (25,36):self.trace.append(dict(observedEvent=event,moveStarted=self.round_state.move_started,fill=self.units['a'].speed_fill,overflow=self.units['a'].speed_overflow))
    return super()._emit(event,recipient,*args,**kw)
  r=self.runtime(Observe);r.units['a'].speed_fill=1100;r.units['a'].speed_overflow=150;r.units['b'].speed_fill=730;r.units['b'].speed_overflow=30
  r.start_round();r.begin_turn('a',0);self.phase(r)
  rows=[x for x in r.trace if 'observedEvent' in x]
  self.assertEqual([(x['observedEvent'],x['moveStarted'],x['fill'],x['overflow']) for x in rows],[(25,False,1100,150),(36,True,0,0)])
  self.assertEqual((r.units['b'].speed_fill,r.units['b'].speed_overflow),(730,30))
  self.assertFalse(r.round_state.move_started)
  # A standalone ability component is not an FSM move-entry callback.
  component=self.runtime();component.execute('a',BASIC,5,'b',[hit(DAMAGE,'b')])
  self.assertFalse(component.round_state.move_started)
 def test_native_one_full_turn_stun_skips_ability_and_expires_before_next_round(self):
  r=self.runtime();effect=r.data['effect']['generic_stun_all']
  # Explicit previously applied native stun state; its original duration and
  # tags are unchanged. This fixture does not claim to replay the earlier hit.
  r.units['a'].effects.append(j.Persistent(effect['id'],j.tags(effect),expiry=deepcopy(effect['expirationCondition']),kind=3,source='b'));r.units['a'].refresh_tags()
  r.units['a'].speed_fill=1000;r.units['a'].speed_overflow=130
  r.start_round();r.begin_turn('a',0);r.skip_stunned_turn(end_round=True)
  self.assertEqual((r.units['a'].speed_fill,r.units['a'].speed_overflow),(0,0))
  self.assertFalse(j.reactions.stunned(r.units['a']));self.assertEqual(r.units['b'].health,10000)
  self.assertFalse(any(x.get('event')==35 for x in r.trace));self.assertEqual(r.round_state.turn_count,1)
  r.start_round();r.begin_turn('a',0);self.phase(r);self.assertLess(r.units['b'].health,10000)
 def test_stun_skip_rejects_mobile_actor_and_late_callback_failure_rolls_back_skip(self):
  r=self.runtime();r.start_round();r.begin_turn('a',0);before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'not stunned'):r.skip_stunned_turn()
  self.assertEqual(self.snapshot(r),before)
  effect=r.data['effect']['generic_stun_all'];r.units['a'].effects.append(j.Persistent(effect['id'],j.tags(effect),expiry=deepcopy(effect['expirationCondition']),kind=3,source='b'));r.units['a'].refresh_tags()
  r.data=dict(r.data,effect=dict(r.data['effect']));target=dict(unitSelect=4,battleSide=2,healthState=2,battleDeploymentState=2)
  r.data['effect'].update({'late':dict(id='late',type=9,target=[target],triggerCondition=[dict(conditionType=32)],effectReference=[dict(id='hit')]),'hit':dict(id='hit',type=1,param=['ATTACK_DAMAGE','NO_HEALTH_STEAL'],multiplierAmountDecimal=1000,target=[target])});r.scripts.effects=r.data['effect']
  r.install_script(dict(effectRefs=['late']),'a');before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'hit decision'):r.skip_stunned_turn(end_round=True)
  self.assertEqual(self.snapshot(r),before)

if __name__=='__main__':unittest.main()
