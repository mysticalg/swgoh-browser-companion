"""Connected, ordered death callbacks; no account or encounter submission."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import journey_lifecycle as l
import journey_death_callbacks as d
import journey_death_turns as dt
from test_journey_combat import unit,allow,hit

BASIC='basicability_zaalbar';DAMAGE='basicability_zaalbar_damage_u06'

class NativeDeathRuntimeTests(unittest.TestCase):
 def runtime(self,survivor=True,kind=j.CombatRuntime):
  units=[unit('a'),unit('b','opponent',health=1000)]
  if survivor:units.append(unit('c','opponent',**{'5':50}))
  for u in units:
   u.combat_type=1;u.death_required_for_encounter=True
   u.action_count_min=u.action_count_max=1
   allow(u,BASIC,5)
  r=kind(units)
  r.configure_native_targeting(dict(player=[dict(id='a',slot=0,role=1)],opponent=[dict(id=u.id,slot=n,role=1) for n,u in enumerate(units[1:])]),dict(player=4,opponent=0))
  r.configure_native_headless_death_callbacks(d.CallbackMode(1,'BattleUnitControllerPvePlayerModule','BattleUnitControllerPveOpponentModule',1,'NoOpBattleView','HeadlessUnitComponent','GameObjectHeadless'),{u.id:dict(summoned=False,transformed=False,active=True) for u in units})
  r.configure_native_turn_state(l.TurnMachine('b',status=1,last_unit='a',unit_timer=12))
  r.action_states['b']=replace(r.action_states['b'],awaiting_opening=True)
  self.frame=dict(views={u.id:l.ViewState(True,True) for u in units},module='pve',time_ran_out=False,portrait_animating=False,encounter_over=False,is_pvp=False,prevent_before_move=True,check_queues=True)
  r.execute('a',BASIC,5,'b',[hit(DAMAGE,'b')])
  return r
 def finish(self,r):
  r.replay_character_death_event('b','PlayDeath',play_sequence=True)
  r.replay_character_death_event('b','FINISHED')
  r.replay_character_death_event('b','MaterializeFinished',evaluation=self.frame)
 def snapshot(self,r):
  return deepcopy((r.units,r.deaths,r.death_statistics,r.native_death_units,r.turn_machine,r.action_states,r.round_state,r.character_deaths,r.trace))
 def test_statistics_precede_grouped_reactions_and_finish_orders_functional_callbacks(self):
  class Observe(j.CombatRuntime):
   def _death_started_conditions(self,id):
    self.trace.append(dict(observedDeaths=self.death_statistics.current_enemy_deaths_per_turn))
    return super()._death_started_conditions(id)
   def _death_finished_conditions(self,id):
    self.trace.append(dict(observedActive=self.native_death_units[id].active,observedHeadlessState=self.native_death_units[id].headless_state))
    return super()._death_finished_conditions(id)
  r=self.runtime(kind=Observe);self.finish(r)
  self.assertEqual(next(x['observedDeaths'] for x in r.trace if 'observedDeaths' in x),1)
  self.assertEqual(next((x['observedActive'],x['observedHeadlessState']) for x in r.trace if 'observedActive' in x),(False,2))
  self.assertEqual(r.death_statistics.unit_deaths,{'b':1})
  self.assertTrue(d.callbacks_complete(r.native_death_units['b']));self.assertFalse(r._pending_death_lifecycle())
  self.assertEqual(r.turn_machine.next_state,37);self.assertIsNone(r.turn_machine.immediate_state)
  actions=[x.get('action') for x in r.trace]
  self.assertLess(actions.index('native death-finish conditions replayed'),actions.index('death-finished turn subscriber replayed'))
  self.assertLess(actions.index('death-finished turn subscriber replayed'),actions.index('native turn conditions evaluated'))
  self.assertEqual((r.units['b'].health,r.deaths['b'].killer),(0,'a'))
 def test_last_enemy_idle_evaluation_requests42_before_pending37_executes(self):
  r=self.runtime(False);self.finish(r)
  self.assertEqual((r.turn_machine.next_state,r.turn_machine.immediate_state,r.turn_machine.status),(37,42,2))
  self.assertTrue(d.callbacks_complete(r.native_death_units['b']))
  with self.assertRaisesRegex(j.UnsupportedCombat,'immediate'):r.continue_death_finished_turn(evaluation=self.frame)
  self.assertIsNone(r.outcome);self.assertFalse(r.full_encounter_ready)
 def test_missing_actual_idle_observations_rolls_back_deactivation_and_own_death(self):
  r=self.runtime();r.replay_character_death_event('b','PlayDeath',play_sequence=True);r.replay_character_death_event('b','FINISHED')
  before=self.snapshot(r)
  for frame in (None,{},dict(self.frame,views={})):
   with self.assertRaises(j.UnsupportedCombat):r.replay_character_death_event('b','MaterializeFinished',evaluation=frame)
   self.assertEqual(self.snapshot(r),before)
  r.replay_character_death_event('b','MaterializeFinished',evaluation=self.frame)
  self.assertEqual(r.death_statistics.unit_deaths,{'b':1})
 def test_headless_does_not_invent_synchronous_death_completion(self):
  r=self.runtime();before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'does not suppress'):r.replay_character_death_event('b','PlayDeath',play_sequence=False,evaluation=self.frame)
  self.assertEqual(self.snapshot(r),before)
  r.replay_character_death_event('b','PlayDeath',play_sequence=True)
  self.assertFalse(d.callbacks_complete(r.native_death_units['b']));self.assertTrue(r._pending_death_lifecycle())
  self.assertEqual(r.death_statistics.unit_deaths,{'b':1})
 def test_completed_latches_are_retained_when_speed_and_round_notifications_resume(self):
  r=self.runtime();self.finish(r);r.continue_death_finished_turn(evaluation=self.frame)
  r.advance_native_turn_tail();self.assertEqual(r.turn_machine.next_state,39)
  r.advance_native_turn_tail();self.assertEqual(r.turn_machine.next_state,40)
  profile=dt.TurnBoundaryProfile('BattleCinematicNoOpController','BattleLayout',True,True,False,True)
  r.advance_native_turn_tail(boundary=profile);self.assertEqual(r.turn_machine.next_state,41)
  r.advance_native_turn_tail(boundary=profile);self.assertEqual(r.turn_machine.next_state,29)
  self.assertTrue(r.turn_machine.skip_frame_on_next_update)
  # State29 onward remains a separate explicit component boundary.
  r.start_round();selection=r.select_turn()
  self.assertEqual(selection['unit'],'a');r.begin_turn('a',0)
  self.assertIn('b',r.deaths);self.assertFalse(r.units['b'].alive)
  self.assertEqual((r.death_statistics.current_enemy_deaths_per_turn,r.death_statistics.most_enemy_deaths_per_turn),(0,1))
  self.assertEqual(r.death_statistics.unit_deaths,{'b':1})
 def test_pending_death_cannot_skip_to_cooldowns_and_completed_death_is_not_removed(self):
  r=self.runtime();r.turn_machine.next_state=38;r.round_state.end_reached=True
  before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'Complete native death'):r.advance_native_turn_tail()
  self.assertEqual(self.snapshot(r),before)
  r.turn_machine.next_state=0;r.round_state.end_reached=False;self.finish(r);r.continue_death_finished_turn(evaluation=self.frame)
  # Native character EndRound does not unload dead units or unrelated flags.
  r.units['b'].unload_on_turn_end=True;r.units['a'].remove_on_turn_end=True
  r.advance_native_turn_tail();r.advance_native_turn_tail()
  self.assertEqual(set(r.units),{'a','b','c'});self.assertIn('b',r.deaths)
 def test_camera_or_cinematic_identity_is_not_inferred_from_headless_mode(self):
  r=self.runtime();self.finish(r);r.continue_death_finished_turn(evaluation=self.frame)
  r.advance_native_turn_tail();r.advance_native_turn_tail();before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'profile'):r.advance_native_turn_tail()
  self.assertEqual(self.snapshot(r),before)
  profile=dt.TurnBoundaryProfile('BattleCinematicNoOpController','BattleLayout',True,True,True,True)
  r.advance_native_turn_tail(boundary=profile);before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'asynchronous'):r.advance_native_turn_tail(boundary=profile)
  self.assertEqual(self.snapshot(r),before)
 def test_condition_only_death_never_unlocks_full_round_or_speed_continuation(self):
  r=self.runtime();r.replay_death_condition_checkpoint('b')
  self.assertTrue(r._pending_death_lifecycle())
  before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'encounter/death'):r.start_round()
  self.assertEqual(self.snapshot(r),before)

if __name__=='__main__':unittest.main()
