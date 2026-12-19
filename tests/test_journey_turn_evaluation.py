"""Native full evaluator branches with explicit view/module observations."""
import sys,unittest
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import journey_lifecycle as l
import journey_turns as t
from test_journey_combat import unit,allow

class NativeTurnEvaluationTests(unittest.TestCase):
 def runtime(self):
  a=unit('a');b=unit('b','opponent')
  for u in (a,b):u.death_required_for_encounter=True
  r=j.CombatRuntime([a,b]);r.configure_native_targeting(dict(player=[dict(id='a',slot=0,role=1)],opponent=[dict(id='b',slot=0,role=1)]),dict(player=4,opponent=0))
  r.configure_native_turn_state(l.TurnMachine('a',status=1,last_unit='a',unit_timer=12))
  r.round_state.move_started=True
  self.kw=dict(views={id:l.ViewState(True,True) for id in ('a','b')},module='pve',time_ran_out=False,portrait_animating=False,encounter_over=False,is_pvp=False,prevent_before_move=True,check_queues=True)
  return r
 def cooldowns(self,r):
  a=r.units['a']
  for id,tier,kind in [('specialability_zaalbar01',4,'special'),('uniqueability_raidboss01',-1,'unique'),('uniqueability_zaalbar01',3,'unique'),('basicability_zaalbar',5,'basic')]:allow(a,id,tier,kind)
  a.cooldowns={id:5 for id in a.abilities}
  allow(r.units['b'],'uniqueability_raidboss01',-1,'unique');r.units['b'].cooldowns['uniqueability_raidboss01']=7
 def test_normal_end_condition_commits_once_and_defers_cooldowns_to_state_38(self):
  r=self.runtime();self.cooldowns(r);before=deepcopy(r.units['a'].cooldowns)
  r.replay_turn_evaluation(**self.kw)
  self.assertEqual(r.turn_machine.next_state,38);self.assertTrue(r.round_state.end_reached)
  self.assertEqual(r.units['a'].cooldowns,before)
  self.assertEqual([(x['event'],x['recipient']) for x in r.trace if 'event' in x],[(32,'a')])
  r.replay_turn_evaluation(**self.kw)
  self.assertEqual(len([x for x in r.trace if x.get('event')==32]),1)
 def test_lethal_encounter_status_processes_native_special_and_tagged_unique_cooldowns(self):
  r=self.runtime();self.cooldowns(r);r.units['b'].health=0;r.units['b'].alive=False
  r.replay_turn_evaluation(**self.kw)
  cd=r.units['a'].cooldowns
  self.assertEqual(cd['uniqueability_raidboss01'],4);self.assertEqual(cd['specialability_zaalbar01'],3) # Native special max clamp.
  self.assertEqual(cd['uniqueability_zaalbar01'],5);self.assertEqual(cd['basicability_zaalbar'],5)
  self.assertEqual(r.units['b'].cooldowns['uniqueability_raidboss01'],7)
  self.assertEqual((r.turn_machine.status,r.turn_machine.immediate_state),(2,42))
  self.assertEqual((r.turn_machine.last_unit,r.turn_machine.unit_timer),(None,0))
  self.assertNotIn(32,[x.get('event') for x in r.trace]);self.assertIsNone(r.outcome);self.assertFalse(r.full_encounter_ready)
  with self.assertRaisesRegex(j.UnsupportedCombat,'state handler is pending'):r.replay_turn_evaluation(**self.kw)
 def test_terminal_pvp_does_not_decrement_cooldowns(self):
  r=self.runtime();self.cooldowns(r);before=deepcopy(r.units['a'].cooldowns)
  r.units['b'].health=0;r.units['b'].alive=False
  r.replay_turn_evaluation(**{**self.kw,'is_pvp':True})
  self.assertEqual(r.units['a'].cooldowns,before);self.assertEqual(r.turn_machine.immediate_state,42)
 def test_terminal_already_observed_and_retreat_only_clear_stall_tracking(self):
  for current,override in [(2,0),(3,0),(4,0),(5,0),(1,5)]:
   r=self.runtime();self.cooldowns(r);before=deepcopy(r.units['a'].cooldowns)
   r.turn_machine.status=current;r.turn_machine.override=override
   r.replay_turn_evaluation(**self.kw)
   self.assertIsNone(r.turn_machine.immediate_state);self.assertEqual(r.units['a'].cooldowns,before)
   self.assertEqual((r.turn_machine.last_unit,r.turn_machine.unit_timer),(None,0))
 def test_new_override_resolves_without_inventing_module_victory_or_account_outcome(self):
  r=self.runtime();r.turn_machine.override=4;r.replay_turn_evaluation(**self.kw)
  self.assertEqual((r.turn_machine.status,r.turn_machine.override,r.turn_machine.immediate_state),(1,4,42))
  self.assertIsNone(r.outcome)
 def test_finished_core_battle_or_encounter_does_not_request_another_end_handler(self):
  for core,encounter_over in [(1,False),(0,True)]:
   r=self.runtime();self.cooldowns(r);before=deepcopy(r.units['a'].cooldowns)
   r.turn_machine.override=2;r.turn_machine.core_status=core
   r.replay_turn_evaluation(**{**self.kw,'encounter_over':encounter_over})
   self.assertIsNone(r.turn_machine.immediate_state);self.assertEqual(r.units['a'].cooldowns,before)
 def test_readiness_gate_precedes_status_update_even_with_dead_opponent(self):
  r=self.runtime();r.units['b'].health=0;r.units['b'].alive=False
  before=deepcopy((r.turn_machine,r.round_state,r.trace))
  self.kw['views']['b']=l.ViewState(True,False,False)
  r.replay_turn_evaluation(**self.kw)
  self.assertEqual((r.turn_machine,r.round_state,r.trace),before)
  self.kw['views']['b']=l.ViewState(True,False,True);r.replay_turn_evaluation(**self.kw)
  self.assertEqual(r.turn_machine.immediate_state,42)
 def test_pending_actions_moves_and_configured_queues_prevent_tail(self):
  for row in [t.ActionState('b',actions=0,maximum=2),t.ActionState('b',move_state=1),t.ActionState('b',queued=1)]:
   r=self.runtime();r.action_states['b']=row;r.round_state.counter_pending=True
   r.replay_turn_evaluation(**self.kw)
   self.assertEqual(r.turn_machine.next_state,0);self.assertFalse(r.round_state.end_reached)
  r=self.runtime();r.action_states['b']=t.ActionState('b',queued=1)
  r.replay_turn_evaluation(**{**self.kw,'check_queues':False});self.assertEqual(r.turn_machine.next_state,38)
 def test_native_counter_queue_precedes_end_latch_and_condition(self):
  for end_reached in (False,True):
   r=self.runtime();r.round_state.counter_pending=True;r.round_state.end_reached=end_reached
   r.replay_turn_evaluation(**self.kw)
   self.assertEqual(r.turn_machine.next_state,35);self.assertNotIn(32,[x.get('event') for x in r.trace])
 def test_pending_reserve_actions_count_without_inventing_a_main_view_controller(self):
  r=self.runtime();reserve=unit('reserve');reserve.squad_role=5;reserve.death_required_for_encounter=True
  r=j.CombatRuntime([*r.units.values(),reserve])
  r.configure_native_targeting(dict(player=[dict(id='a',slot=0,role=1),dict(id='reserve',slot=1,role=5)],opponent=[dict(id='b',slot=0,role=1)]),dict(player=4,opponent=0))
  r.configure_native_turn_state(l.TurnMachine('a',status=1));r.round_state.move_started=True
  r.action_states['reserve']=t.ActionState('reserve',maximum=1)
  r.replay_turn_evaluation(**self.kw);self.assertEqual(r.turn_machine.next_state,0)
  r.action_states['reserve']=replace(r.action_states['reserve'],actions=1)
  r.replay_turn_evaluation(**self.kw);self.assertEqual(r.turn_machine.next_state,38)
 def test_before_move_setting_defers_only_the_normal_tail(self):
  r=self.runtime();r.round_state.move_started=False;r.replay_turn_evaluation(**self.kw)
  self.assertEqual(r.turn_machine.next_state,0)
  r.replay_turn_evaluation(**{**self.kw,'prevent_before_move':False});self.assertEqual(r.turn_machine.next_state,38)
  r=self.runtime();r.round_state.move_started=False;r.turn_machine.override=2;r.replay_turn_evaluation(**self.kw)
  self.assertEqual(r.turn_machine.immediate_state,42)
 def test_multi_action_budget_uses_committed_controller_states(self):
  r=self.runtime();r.action_states['a']=t.ActionState('a',actions=4,maximum=5)
  r.replay_turn_evaluation(**self.kw);self.assertEqual(r.turn_machine.next_state,0)
  r.action_states['a']=replace(r.action_states['a'],actions=5)
  r.replay_turn_evaluation(**self.kw);self.assertEqual(r.turn_machine.next_state,38)
 def test_transformed_end_condition_recipient_and_missing_controller_rollback(self):
  r=self.runtime();r.units['a'].remove_on_turn_end=True;r.units['a'].transformed_unit='b'
  r.replay_turn_evaluation(**self.kw)
  self.assertEqual([(x['event'],x['recipient']) for x in r.trace if 'event' in x],[(32,'b')])
  r=self.runtime();r.units['a'].remove_on_turn_end=True;before=deepcopy((r.units,r.round_state,r.turn_machine,r.trace,r.criteria,r.outcome))
  with self.assertRaisesRegex(j.UnsupportedCombat,'transformed-unit'):r.replay_turn_evaluation(**self.kw)
  self.assertEqual((r.units,r.round_state,r.turn_machine,r.trace,r.criteria,r.outcome),before)
 def test_scripted_end_resolution_rolls_back_pending_latch_and_state(self):
  r=self.runtime();effects=dict(r.data['effect'])
  effects['end']=dict(id='end',type=9,target=[dict(unitSelect=4,battleSide=2,healthState=1,battleDeploymentState=1)],triggerCondition=[dict(conditionType=32)],effectReference=[dict(id='finish')])
  effects['finish']=dict(id='finish',type=27,param=['VICTORY'],target=[])
  r.data=dict(r.data,effect=effects);r.scripts.effects=effects;r.install_script(dict(effectRefs=['end']),'a')
  before=deepcopy((r.units,r.round_state,r.turn_machine,r.trace,r.criteria,r.outcome))
  with self.assertRaisesRegex(j.UnsupportedCombat,'complete native scheduler'):r.replay_turn_evaluation(**self.kw)
  self.assertEqual((r.units,r.round_state,r.turn_machine,r.trace,r.criteria,r.outcome),before)
 def test_tagged_unique_cooldown_is_connected_to_existing_normal_turn_tail(self):
  r=self.runtime();self.cooldowns(r)
  for u in r.units.values():u.action_count_min=u.action_count_max=1
  r._turn_tail('a')
  self.assertEqual(r.units['a'].cooldowns['uniqueability_raidboss01'],4)
  self.assertEqual(r.units['a'].cooldowns['uniqueability_zaalbar01'],5)

if __name__=='__main__':unittest.main()
