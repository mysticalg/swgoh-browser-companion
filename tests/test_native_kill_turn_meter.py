"""Original Culling Blade kill trigger with real seeded draws and death callbacks.
Offline controlled death profiles; no account requests or win submissions.
"""
import unittest
from copy import deepcopy
import test_native_split_attack_phase as f
from test_seeded_thermal_ability import configure
from test_journey_combat import unit,allow
ABILITY='specialability_vader01'
HANDLER='trigger_extra_turn_self_ENEMYKILLED'

def observation(r):
 value=f.frame(r)
 value['views']={id:f.lifecycle.view_from_fsm_state(fsm_present=True,state_name=r.native_character_schedulers[id].state if id in r.native_character_schedulers else 'Idle-Battle',destroyed=False,playing_hit=False) for id in r.units}
 return value

class NativeKillTurnMeterTests(unittest.TestCase):
 def runtime(self,health=1000,seed=12345679):
  r=configure(f.j.CombatRuntime([unit('a'),unit('b','opponent',health=health),unit('c','opponent')]))
  for u in r.units.values():
   allow(u,f.BASIC,5);u.action_count_min=u.action_count_max=1;u.death_required_for_encounter=True;u.unit_class=0
  r.configure_native_targeting(dict(player=[dict(id='a',slot=0,role=1)],opponent=[dict(id='b',slot=0,role=1),dict(id='c',slot=1,role=1)]),dict(player=4,opponent=0))
  r.configure_native_random_state(seed);r.configure_native_move_callbacks(f.finish.OrdinaryPveSpecialProfile('BattleUnitControllerPvePlayerModule','BattleUnitControllerPveOpponentModule','NoOpAudioSystem'),f.finish.FreshAbilityObservers(True,0,0))
  r.configure_native_turn_state(f.lifecycle.TurnMachine('a',status=1))
  allow(r.units['a'],'specialability_vader01',0,'special')
  r.configure_native_blackboards({id:{} for id in r.units},epsilon=2**-149)
  r.configure_native_headless_death_callbacks(f.death.CallbackMode(1,'BattleUnitControllerPvePlayerModule','BattleUnitControllerPveOpponentModule',1,'NoOpBattleView','HeadlessUnitComponent','GameObjectHeadless'),{id:dict(summoned=False,transformed=False,active=True) for id in r.units})
  r.configure_native_battle_statistics({id:f.results.StatisticsUnit(id,id,0 if u.side=='player' else 1,()) for id,u in r.units.items()},original_basic_ids={id:f.BASIC for id in r.units})
  r.configure_native_death_wait_profiles({'b':f.scheduler.WaitProfile(.15,.7,True,0)})
  r.configure_native_death_frame(now=0)
  return r
 def opening(self,r):
  f.SplitNativeAttackTests().opening(r)
  r.execute_seeded_native_opening_move('a',ABILITY,0,'b',evaluation=observation)
 def finish_death(self,r):
  for now in (1,2):r.advance_native_character_death('b',now=now,scaled_delta=1,evaluation=observation,native_rolls=True)
 def test_lethal_original_graph_grants_meter_once_before_death_finishes(self):
  r=self.runtime();self.opening(r)
  self.assertEqual(r.units['b'].health,0)
  self.assertEqual(r.units['a'].speed_fill,1000)
  self.assertEqual(r.battle_statistics.unit_stats['a'].kills,1)
  self.assertTrue(r._pending_death_lifecycle())
  self.assertEqual(sum(row.get('effect')==HANDLER and row.get('action')=='triggered' for row in r.trace),1)
  self.finish_death(r)
  self.assertTrue(f.death.callbacks_complete(r.native_death_units['b']))
  self.assertFalse(r._pending_death_lifecycle())
  self.assertEqual(r.turn_machine.status,1) # Surviving c prevents encounter end.
  r.continue_seeded_native_counter_phase(evaluation=observation)
  self.assertEqual(r.turn_machine.next_state,38)
  self.assertEqual(r.units['a'].speed_fill,1000)
  self.assertFalse(any(p.id==HANDLER for p in r.units['a'].effects))
  self.assertEqual(r.battle_statistics.unit_stats['a'].kills,1)
  self.assertFalse(r.full_encounter_ready)
 def test_repeated_death_request_does_not_duplicate_kill_or_meter_notifications(self):
  r=self.runtime();self.opening(r)
  before=deepcopy((r.units['a'].speed_fill,r.units['a'].speed_overflow,r.battle_statistics,r.native_rng.seed))
  notifications=sum(row.get('event')==68 for row in r.trace)
  r.start_native_character_death('b',now=.1,evaluation=observation,native_rolls=True)
  self.assertEqual((r.units['a'].speed_fill,r.units['a'].speed_overflow,r.battle_statistics,r.native_rng.seed),before)
  self.assertEqual(sum(row.get('event')==68 for row in r.trace),notifications)
  self.finish_death(r)
  self.assertEqual(r.battle_statistics.unit_stats['a'].kills,1)

 def test_surviving_target_does_not_grant_meter_and_handler_expires(self):
  r=self.runtime(health=10000);self.opening(r)
  self.assertGreater(r.units['b'].health,0);self.assertLess(r.units['b'].health,10000)
  self.assertEqual(r.units['a'].speed_fill,0)
  r.continue_seeded_native_counter_phase(evaluation=observation)
  self.assertFalse(any(p.id==HANDLER for p in r.units['a'].effects))
  self.assertEqual(r.battle_statistics.unit_stats.get('a',f.results.UnitStatistics()).kills,0)
 def test_real_seeded_evasion_does_not_report_a_kill_or_meter_grant(self):
  r=self.runtime(seed=12345678);self.opening(r)
  self.assertEqual(r.units['b'].health,1000)
  self.assertEqual(r.units['a'].speed_fill,0)
  self.assertEqual(r.battle_statistics.unit_stats.get('a',f.results.UnitStatistics()).kills,0)
  self.assertFalse(r.native_character_schedulers)
 def test_missing_death_profile_rolls_back_damage_rng_and_kill_reward(self):
  r=self.runtime();r.native_death_wait_profiles={}
  f.SplitNativeAttackTests().opening(r)
  before=deepcopy((r.units,r.trace,r.native_rng.seed,r.criteria,r.battle_statistics))
  with self.assertRaisesRegex(f.j.UnsupportedCombat,'death|Death'):r.execute_seeded_native_opening_move('a',ABILITY,0,'b',evaluation=observation)
  self.assertEqual((r.units,r.trace,r.native_rng.seed,r.criteria,r.battle_statistics),before)

if __name__=='__main__':unittest.main()
