"""Actual original basic graph after native NPC selection; no account transport."""
import sys, unittest
from copy import deepcopy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as combat
import journey_lifecycle as lifecycle
import journey_npc_adapter as adapter
from journey_rng import BattleRandomStreams
import test_native_split_attack_phase as split_fixture
frame=split_fixture.frame
BASIC=split_fixture.BASIC

class NativeOpponentExecutionTests(unittest.TestCase):
 def runtime(self):
  r=split_fixture.SplitNativeAttackTests().runtime()
  r.configure_native_turn_state(lifecycle.TurnMachine('b',status=1))
  r.native_random_streams=BattleRandomStreams.fresh(r.data['version'],77)
  r.native_rng=r.native_random_streams.battle
  r.start_round();r.begin_turn('b',0);r.round_state.move_started=True
  primary=adapter.ContextSnapshot('actual-primary',BASIC,5,0,True,0)
  return r,primary
 def snapshot(self,r):
  return deepcopy((r.units,r.trace,r.criteria,r.action_states,r.round_state,r.turn_machine,r._counter_frame,r.native_move_callbacks,r.attack_registrations,getattr(r,'native_last_opponent_targets',None),tuple((stream.seed,stream.calls) for stream in (r.native_random_streams.battle,r.native_random_streams.player_ability,r.native_random_streams.opponent_ability,r.native_random_streams.player_target,r.native_random_streams.opponent_target))))
 def test_actual_selected_basic_applies_damage_and_leaves_native_counter_state_pending(self):
  r,primary=self.runtime();battle=r.native_random_streams.battle.seed
  r.execute_seeded_native_opponent_move('b',current_enemy_target=None,primary=primary,specials=(),evaluation=frame)
  self.assertLess(r.units['a'].health,10000);self.assertGreater(r.units['a'].health,0)
  self.assertEqual(r.units['b'].health,10000)
  selected=next(row for row in r.trace if row.get('action')=='native opponent move selected')
  self.assertEqual((selected['unit'],selected['ability'],selected['enemy'],selected['moveType']),('b',BASIC,'a',0))
  self.assertEqual(r.native_last_opponent_targets,{'b':'a'})
  self.assertEqual(r.turn_machine.next_state,35)
  self.assertNotEqual(r.native_random_streams.battle.seed,battle)
  self.assertEqual(r.native_random_streams.opponent_ability.calls,1)
  self.assertEqual(r.action_states['b'].actions,1)
  self.assertFalse(r.full_encounter_ready)
 def test_selected_opponent_attack_keeps_real_player_counter_for_later_state35(self):
  r,primary=self.runtime();r.units['a'].stats['58']=1
  r.execute_seeded_native_opponent_move('b',current_enemy_target=None,primary=primary,specials=(),evaluation=frame)
  self.assertEqual(r._counter_frame.queued,{'a':['b']})
  self.assertEqual(r.units['b'].health,10000)
  r.continue_seeded_native_counter_phase(evaluation=frame)
  self.assertLess(r.units['b'].health,10000)
  self.assertEqual(r.turn_machine.next_state,38)
  self.assertIsNone(r._counter_frame)

 def test_selection_and_effects_roll_back_together_after_late_finish_failure(self):
  r,primary=self.runtime();before=self.snapshot(r)
  with self.assertRaises(TypeError):r.execute_seeded_native_opponent_move('b',current_enemy_target=None,primary=primary,specials=(),evaluation={})
  self.assertEqual(self.snapshot(r),before)
 def test_wrong_owner_checkpoint_and_unknown_retained_contexts_cannot_start_a_move(self):
  for change in ('owner','checkpoint','contexts','target'):
   r,primary=self.runtime()
   if change=='checkpoint':r.round_state.move_started=False
   before=self.snapshot(r)
   kwargs=dict(current_enemy_target=None,primary=primary,specials=(),evaluation=frame)
   if change=='contexts':kwargs.pop('primary');kwargs.pop('specials')
   if change=='target':kwargs['current_enemy_target']='b'
   with self.subTest(change=change),self.assertRaises((combat.UnsupportedCombat,adapter.npc.UnsupportedNpcMove)):
    r.execute_seeded_native_opponent_move('a' if change=='owner' else 'b',**kwargs)
   self.assertEqual(self.snapshot(r),before)

if __name__=='__main__':unittest.main()
