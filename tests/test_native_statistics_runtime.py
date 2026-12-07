"""Statistics are driven by actual damage/kill/death callbacks, not outcomes."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import journey_death_callbacks as d
import journey_results as results
import test_seeded_counter_phase as counters
from test_journey_combat import hit

DAMAGE='basicability_zaalbar_damage_u06'
BASIC=counters.BASIC

class NativeStatisticsRuntimeTests(unittest.TestCase):
 def runtime(self):
  r=counters.SeededCounterPhaseTests().runtime(0)
  r.units['a'].categories={'native-category-a'};r.units['b'].categories={'native-category-b'}
  r.configure_native_headless_death_callbacks(d.CallbackMode(1,'BattleUnitControllerPvePlayerModule','BattleUnitControllerPveOpponentModule',1,'NoOpBattleView','HeadlessUnitComponent','GameObjectHeadless'),{id:dict(summoned=False,transformed=False,active=True) for id in r.units})
  r.configure_native_battle_statistics({'a':results.StatisticsUnit('a','native-unit-a',0,('native-category-a',)),'b':results.StatisticsUnit('b','native-unit-b',1,('native-category-b',))})
  return r
 def test_damage_records_final_float_overkill_and_kill_before_death_start(self):
  r=self.runtime();r.units['b'].health=1000
  r.execute('a',BASIC,5,'b',[hit(DAMAGE,'b',criticalRoll=99)])
  stats=r.battle_statistics
  self.assertEqual(stats.unit_stats['a'].damage_dealt,1600)
  self.assertEqual(stats.unit_stats['b'].damage_received,1600)
  self.assertEqual(stats.most_damage_per_hit,1600);self.assertEqual(stats.unit_stats['a'].kills,1)
  self.assertEqual(stats.unit_stats['b'].deaths,0)
  r.replay_character_death_event('b','PlayDeath',play_sequence=True)
  self.assertEqual(r.battle_statistics.unit_stats['b'].deaths,1)
  self.assertEqual(r.battle_statistics.current_enemy_deaths_per_turn,1)
  self.assertEqual(r.death_statistics.unit_deaths,{'b':1})
 def test_opponent_damage_does_not_enter_player_damage_statistics(self):
  r=self.runtime();r.execute('b',BASIC,5,'a',[hit(DAMAGE,'a',criticalRoll=99)])
  self.assertEqual(r.battle_statistics.unit_stats,{})
  self.assertEqual(r.battle_statistics.most_damage_per_hit,0)
 def test_turn_start_uses_supplied_native_unit_id_and_cannot_be_inferred_from_outcome(self):
  r=self.runtime();r.start_round();r.begin_turn('a',0)
  self.assertEqual(r.battle_statistics.player_turn_count,1)
  self.assertEqual(r.battle_statistics.turn_counts,{'native-unit-a':1})
  before=deepcopy(r.battle_statistics);r.outcome='VICTORY'
  self.assertEqual(r.battle_statistics,before);self.assertFalse(r.full_encounter_ready)
 def test_unknown_current_category_mutation_fails_atomically_instead_of_guessing_order(self):
  r=self.runtime();r.units['b'].categories.add('untracked-category')
  before=deepcopy((r.units,r.battle_statistics,r.native_rng.seed,r.trace,r.criteria))
  with self.assertRaisesRegex(j.UnsupportedCombat,'category order'):r.execute_seeded_native_attack_phase('a',BASIC,5,'b')
  self.assertEqual((r.units,r.battle_statistics,r.native_rng.seed,r.trace,r.criteria),before)
 def test_statistics_cannot_be_retroactively_enabled_after_missing_damage(self):
  r=self.runtime();r.execute('a',BASIC,5,'b',[hit(DAMAGE,'b',criticalRoll=99)])
  with self.assertRaisesRegex(j.UnsupportedCombat,'before executing'):r.configure_native_battle_statistics(r.native_statistics_units)

if __name__=='__main__':unittest.main()
