"""Registration of native conditions does not implement their FLEE/SUMMON producer."""
import unittest
from copy import deepcopy
import test_native_pool_runtime as pool
from test_journey_combat import allow
import journey_combat as j
from journey_rng import BattleRandomStreams,JavaRandom
from test_seeded_thermal_ability import configure as configure_native_ability


class GuardedSubscriptionTests(unittest.TestCase):
 def runtime(self):
  r=pool.NativePoolRuntimeTests().runtime()
  r.units['a'].categories=set(r.data['unit']['ZAMWESELL:FOUR_STAR']['categories'])
  for id in ('uniqueability_zamwesell01','contractability_zamwesell01'):allow(r.units['a'],id,0,'unique')
  return r

 def test_actual_zam_unique_and_contract_register_together_without_skipping_graphs(self):
  r=self.runtime();r.initialize_passives()
  self.assertEqual(r.opening_applied,{('a','uniqueability_zamwesell01'),('a','contractability_zamwesell01')})
  self.assertEqual(r.units['a'].cooldowns['contractability_zamwesell01'],1000)
  self.assertTrue(any(p.id=='uniqueability_ZAMWESELL01_SELF_contract_completion_handler_u01' for p in r.units['a'].effects))
  self.assertFalse(r.full_encounter_ready)
  self.assertEqual(r.criteria.effects.get('featcounter_bomb_debuff',0),0)

 def test_seeded_unique_initialization_requires_owner_order_and_uses_battle_stream(self):
  r=self.runtime();configure_native_ability(r);r.native_random_streams=BattleRandomStreams(*(JavaRandom(123) for _ in range(5)));r.native_rng=r.native_random_streams.battle
  before=r.native_random_streams.battle.seed
  with self.assertRaisesRegex(j.UnsupportedCombat,'owner order'):r.initialize_seeded_passives([])
  self.assertEqual(r.native_random_streams.battle.seed,before);self.assertFalse(r.opening_applied)
  trace=r.initialize_seeded_passives(['a'])
  self.assertEqual(r.opening_applied,{('a','uniqueability_zamwesell01'),('a','contractability_zamwesell01')})
  self.assertNotEqual(r.native_random_streams.battle.seed,before)
  self.assertEqual(r.native_random_streams.player_ability.calls,0)
  self.assertEqual(r.native_random_streams.opponent_ability.calls,0)
  self.assertTrue(any(row.get('action')=='seeded native opening unique applied' for row in trace))
  self.assertFalse(r.full_encounter_ready)

 def test_flee_and_summon_conditions_can_be_stored_but_unimplemented_events_cannot_be_sent(self):
  r=self.runtime();r.initialize_passives()
  for kind in (52,53,54,72,73,74):
   with self.subTest(kind=kind):
    self.assertEqual(j.validate_condition(dict(conditionType=kind,conditionValue='')).kind,kind)
    before=deepcopy((r.units,r.trace,r.criteria,r._event_budget))
    with self.assertRaisesRegex(j.UnsupportedCombat,'event producers'):r._emit(kind,'a')
    self.assertEqual((r.units,r.trace,r.criteria,r._event_budget),before)

 def test_actual_flee_and_summon_effect_operations_remain_unimplemented(self):
  for kind in (15,24):
   effect=dict(id='guarded-producer',type=kind,param=[])
   with self.assertRaisesRegex(j.UnsupportedCombat,'Effect type'):
    j.validate_effect({effect['id']:effect},effect['id'])


if __name__=='__main__':unittest.main()
