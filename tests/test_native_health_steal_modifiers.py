"""Original Health Steal/accuracy graphs with native healing callbacks."""
import unittest
import test_native_healing_runtime as heal_fixture
import test_journey_player_policy as player_fixture
from test_journey_combat import allow
from test_seeded_thermal_ability import configure
import journey_combat as combat
import journey_move_finish as finish
import journey_lifecycle as lifecycle
from journey_damage import f32

VISAS='specialability_visasmarr01'
BAZE='specialability_bazemalbus02'
BASIC='basicability_zaalbar'
TAG='featcounter_healthsteal_buff'

class NativeHealthStealModifierTests(unittest.TestCase):
 def runtime(self):
  r=configure(heal_fixture.NativeHealingRuntimeTests().runtime(),allow_chance=False)
  for u in r.units.values():
   u.unit_class=0;u.action_count_min=u.action_count_max=1
   u.death_required_for_encounter=True
   allow(u,BASIC,5);u.cooldowns[BASIC]=0
  for owner,ability in (('a',VISAS),('b',BAZE)):
   allow(r.units[owner],ability,0,'special');r.units[owner].cooldowns[ability]=0
  return r
 def execute(self,r,owner,ability,target):
  r.execute_seeded_character_ability(owner,ability,5 if ability==BASIC else 0,target)
 def test_objective_provider_executes_full_visas_graph_with_real_healing(self):
  r=self.runtime()
  r.configure_native_move_callbacks(finish.OrdinaryPveSpecialProfile('BattleUnitControllerPvePlayerModule','BattleUnitControllerPveOpponentModule','NoOpAudioSystem'),finish.FreshAbilityObservers(True,0,0))
  r.configure_native_turn_state(lifecycle.TurnMachine('a',status=1))
  r.native_opening_targets={'a':'b','b':'a'}
  r.start_round();r.begin_turn('a',0);r.round_state.move_started=True
  choice=player_fixture.ObjectivePlayerPolicyTests().provider(TAG)(r,'a',lambda move:None)
  self.assertEqual(choice.ability,VISAS)
  self.assertEqual(r.criteria.effects[TAG],1)
  self.assertEqual((r.units['a'].health,r.units['a'].stat(27)),(3000,.5))
  self.assertEqual(r.battle_statistics.unit_stats['a'].healing_dealt,2000)
  self.assertFalse(r.full_encounter_ready)
 def test_real_followup_damage_heals_by_modified_health_steal_without_double_counting_statistics(self):
  r=self.runtime();self.execute(r,'a',VISAS,'b');before=r.units['a'].health;index=len(r.trace)
  self.execute(r,'a',BASIC,'b')
  damage=next(row['damage'] for row in r.trace[index:] if row.get('action')=='damage')
  # Zaalbar separately recovers 10% HP: health steal is the additional amount.
  self.assertEqual(r.units['a'].health-before,1000+int(f32(damage*.5)))
  self.assertEqual(r.battle_statistics.unit_stats['a'].healing_dealt,3000)
  self.assertEqual(r.criteria.effects[TAG],1)
 def test_baze_converts_existing_health_steal_buff_then_negative_rate_cannot_damage_or_heal(self):
  r=self.runtime();self.execute(r,'a',VISAS,'b')
  self.execute(r,'b',BAZE,'a')
  self.assertEqual(r.units['a'].stat(27),-.5)
  self.assertFalse(any(p.stat==27 and p.is_buff for p in r.units['a'].effects))
  self.assertTrue(any(p.stat==27 and p.is_debuff for p in r.units['a'].effects))
  before=r.units['a'].health
  self.execute(r,'a',BASIC,'b')
  self.assertEqual(r.units['a'].health-before,1000)
  self.assertEqual(r.criteria.effects[TAG],1)
 def test_baze_without_matching_buffs_does_not_invent_conversions_or_counters(self):
  r=self.runtime();r.units['a'].health=3000;self.execute(r,'b',BAZE,'a')
  self.assertEqual(r.units['a'].stat(27),0)
  self.assertEqual(r.criteria.effects.get('featcounter_accuracy_debuff',0),0)
  self.assertFalse(any(p.stat in (27,52) for p in r.units['a'].effects))
 def test_converted_health_steal_expires_without_recreating_removed_buff(self):
  r=self.runtime();self.execute(r,'a',VISAS,'b');self.execute(r,'b',BAZE,'a')
  r.replay_seeded_lifecycle_checkpoint(32,'a');self.assertEqual(r.units['a'].stat(27),-.5)
  for _ in range(2):r.replay_seeded_lifecycle_checkpoint(25,'a');r.replay_seeded_lifecycle_checkpoint(32,'a')
  self.assertEqual(r.units['a'].stat(27),0)
  self.assertFalse(any(p.stat==27 for p in r.units['a'].effects))
 def test_original_accuracy_module_aliases_both_families_and_baze_converts_it(self):
  r=self.runtime();r.units['a'].health=3000;id='generic_accuracy_buff_self'
  tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
  # Isolated original module fixture: full ability source is not claimed.
  r._prepare_native_ability('a',BASIC,{'references':[{'id':id}]},'b',tape)
  tape.root_effect=('a',id,0);r._effect(id,'a','b',[],[],tape)
  self.assertAlmostEqual(r.units['a'].stat(33),.15,places=6)
  self.assertEqual(r.units['a'].stat(33),r.units['a'].stat(34))
  self.execute(r,'b',BAZE,'a')
  self.assertEqual(r.criteria.effects['featcounter_accuracy_buff'],1)
  # Baze is the opponent in this fixture: its attempt is not ours.
  self.assertEqual(r.criteria.effects.get('featcounter_accuracy_debuff',0),0)
  self.assertAlmostEqual(r.units['a'].stat(33),-.15,places=6)
  self.assertEqual(r.units['a'].stat(33),r.units['a'].stat(34))
  self.assertEqual(r.units['b'].stat(33),0)

 def test_player_baze_conversion_records_only_the_players_debuff_attempt(self):
  r=self.runtime();allow(r.units['a'],BAZE,0,'special');r.units['a'].cooldowns[BAZE]=0
  id='generic_accuracy_buff_self';tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
  r._prepare_native_ability('b',BASIC,{'references':[{'id':id}]},'a',tape)
  tape.root_effect=('b',id,0);r._effect(id,'b','a',[],[],tape)
  self.execute(r,'a',BAZE,'b')
  self.assertEqual(r.criteria.effects['featcounter_accuracy_debuff'],1)
  self.assertEqual(r.criteria.effects.get('featcounter_accuracy_buff',0),0)
  self.assertAlmostEqual(r.units['b'].stat(33),-.15,places=6)
  self.assertEqual(r.units['b'].stat(33),r.units['b'].stat(34))

if __name__=='__main__':unittest.main()
