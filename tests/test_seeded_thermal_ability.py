"""Original Zam graphs driven by native draws; no network or encounter claims."""
import unittest
from copy import deepcopy
from test_journey_combat import unit,allow
from test_thermal_combat import ABILITY,HANDLER,DAMAGE,CONSTANTS
import journey_combat as j
import journey_evasion as evasion
import journey_resistance as resistance
from journey_rng import JavaRandom,BattleRandomStreams

def raw_rng(state):
 r=JavaRandom(0);r.seed=state;return r

def configure(r,state=12345678,allow_chance=True):
 for u in r.units.values():u.combat_type=1;u.squad_position_priority=0
 allies={id:[x.id for x in r.units.values() if x.side==u.side] for id,u in r.units.items()}
 enemies={id:[x.id for x in r.units.values() if x.side!=u.side] for id,u in r.units.items()}
 r.configure_native_random_state(state)
 r.configure_native_critical_constants(CONSTANTS,allow_chance_mechanics=allow_chance)
 r.configure_native_resistance(resistance.BUILD_0411,allow_chance_mechanics=allow_chance,allies_by_unit=allies)
 r.configure_native_character_ability_context(evasion.BUILD_0411,allow_chance_mechanics=allow_chance,ally_pools=allies,enemy_pools=enemies,main_units=list(r.units),bypass_category='cannot_evade',counter_window_open=False)
 return r

class SeededThermalAbilityTests(unittest.TestCase):
 def runtime(self,foes=None,allow_chance=True):
  r=configure(j.CombatRuntime([unit('zam'),*(foes or [unit('foe','opponent')])]),allow_chance=allow_chance)
  r.units['zam'].categories.update(('selftag_zamwesell','profession_scoundrel'))
  allow(r.units['zam'],ABILITY,-1,'special');allow(r.units['zam'],'basicability_zamwesell')
  return r
 def test_original_special_runs_selection_evasion_and_effects_without_supplied_outcomes(self):
  r=self.runtime();r.execute_seeded_character_ability('zam',ABILITY)
  self.assertIn('bomb_debuff',r.units['foe'].tags)
  self.assertEqual(r.criteria.effects['featcounter_bomb_debuff'],1)
  draws=[x for x in r.trace if x.get('action')=='native random draw']
  self.assertEqual([x['kind'] for x in draws],['moduleSelectionRoll']*6+['evasionRoll']*2+['chanceRoll']*5+['resistanceRoll','chanceRoll'])
  reference=raw_rng(12345678)
  for _ in range(6):reference.next(32)
  for _ in range(9):reference.next_int(100)
  self.assertEqual(r.native_rng.seed,reference.seed)
  phase=next(x for x in r.trace if x.get('action')=='native ability targeting and evasion replayed')
  self.assertEqual(phase['evasionOrder'],['foe','zam']);self.assertEqual(phase['executionCandidates'],['zam','foe'])
  self.assertFalse(r.full_encounter_ready);self.assertFalse(r.native_draw_order_verified)

 def test_ability_effects_use_native_battle_stream_without_consuming_ai_streams(self):
  r=self.runtime();r.native_random_streams=BattleRandomStreams(*(raw_rng(12345678) for _ in range(5)))
  ai=r.native_random_streams.player_ability.seed
  r.execute_seeded_character_ability('zam',ABILITY)
  self.assertEqual(r.native_random_streams.player_ability.seed,ai)
  self.assertEqual(r.native_random_streams.opponent_ability.seed,ai)
  reference=raw_rng(12345678)
  for _ in range(15):reference.next_int(100) if _>=6 else reference.next(32)
  self.assertEqual(r.native_random_streams.battle.seed,reference.seed)
 def test_physically_evaded_bomb_has_no_application_attempt_or_resistance_draw(self):
  r=self.runtime();r.units['foe'].stats['12']=2400
  r.execute_seeded_character_ability('zam',ABILITY)
  self.assertNotIn('bomb_debuff',r.units['foe'].tags)
  self.assertEqual(r.criteria.effects.get('featcounter_bomb_debuff',0),0)
  self.assertFalse(any(x.get('kind')=='resistanceRoll' for x in r.trace))
 def test_second_target_turn_executes_three_fresh_child_selection_modules(self):
  r=self.runtime();r.execute_seeded_character_ability('zam',ABILITY)
  r.replay_seeded_lifecycle_checkpoint(25,'foe');before=r.native_rng.seed
  r.replay_seeded_lifecycle_checkpoint(25,'foe')
  new=[x for x in r.trace if x.get('kind')=='moduleSelectionRoll' and x.get('phase')=='triggered']
  self.assertEqual([x['effect'] for x in new],[DAMAGE,ABILITY+'_bomb_damage_raidboss_BASE',ABILITY+'_bomb_damage_percenthealthresistant_BASE'])
  reference=raw_rng(before);reference.next(32);reference.next_int(100);roll=reference.next_int(100);reference.next(32);reference.next(32)
  self.assertEqual(r.units['foe'].health,10000-(2250 if j.critical_roll(.1,roll) else 1500))
  self.assertEqual(r.native_rng.seed,reference.seed);self.assertNotIn('bomb_debuff',r.units['foe'].tags)
 def test_original_basic_detonates_bomb_and_grants_turn_meter_with_same_stream(self):
  r=self.runtime();r.execute_seeded_character_ability('zam',ABILITY)
  r.execute_seeded_character_ability('zam','basicability_zamwesell',selected='foe')
  self.assertNotIn('bomb_debuff',r.units['foe'].tags)
  self.assertEqual((r.units['zam'].speed_fill,r.units['zam'].speed_overflow),(100,100))
  damages=[x for x in r.trace if x.get('action')=='damage']
  self.assertEqual([x['effect'] for x in damages],[DAMAGE,'basicability_zamwesell_damage_BASE'])
  self.assertEqual([x['source'] for x in damages],['foe','zam'])
  self.assertTrue(any(x.get('kind')=='varianceRoll' for x in r.trace))
 def test_multi_enemy_evasion_precedes_all_bomb_chance_draws(self):
  r=self.runtime([unit('a','opponent'),unit('b','opponent')]);r.execute_seeded_character_ability('zam',ABILITY)
  phase=next(x for x in r.trace if x.get('action')=='native ability targeting and evasion replayed')
  self.assertEqual(phase['evasionOrder'],['a','b','zam']);self.assertEqual(phase['executionCandidates'],['zam','a','b'])
  draws=[x for x in r.trace if x.get('action')=='native random draw']
  self.assertEqual([x['target'] for x in draws if x['kind']=='evasionRoll'],['a','a','b','b'])
  self.assertLess(max(i for i,x in enumerate(draws) if x['kind']=='evasionRoll'),min(i for i,x in enumerate(draws) if x['kind']=='chanceRoll'))
 def test_chance_disabled_still_draws_selection_and_effect_chance(self):
  r=self.runtime(allow_chance=False);r.execute_seeded_character_ability('zam',ABILITY)
  kinds=[x['kind'] for x in r.trace if x.get('action')=='native random draw']
  self.assertEqual(kinds,['moduleSelectionRoll']*6+['chanceRoll']*6)
  self.assertIn('bomb_debuff',r.units['foe'].tags)
 def test_missing_configuration_rolls_back_actions_cooldown_rng_and_counters(self):
  r=self.runtime();r.native_resistance_config=None
  before=dict(units=deepcopy(r.units),actions=deepcopy(r.action_states),seed=r.native_rng.seed,trace=deepcopy(r.trace))
  with self.assertRaisesRegex(j.UnsupportedCombat,'resisted'):r.execute_seeded_character_ability('zam',ABILITY)
  self.assertEqual(r.units,before['units']);self.assertEqual(r.action_states,before['actions']);self.assertEqual(r.native_rng.seed,before['seed']);self.assertEqual(r.trace,before['trace'])
 def test_lethal_trigger_rolls_back_until_native_death_callbacks_can_continue(self):
  r=self.runtime();r.execute_seeded_character_ability('zam',ABILITY);r.units['foe'].health=1000
  r.replay_seeded_lifecycle_checkpoint(25,'foe')
  before=dict(units=deepcopy(r.units),seed=r.native_rng.seed,trace=deepcopy(r.trace))
  with self.assertRaisesRegex(j.UnsupportedCombat,'triggered death lifecycle'):r.replay_seeded_lifecycle_checkpoint(25,'foe')
  self.assertEqual(r.units,before['units']);self.assertEqual(r.native_rng.seed,before['seed']);self.assertEqual(r.trace,before['trace'])
 def test_changed_fled_or_removal_state_cannot_use_guessed_qualification(self):
  for flag in ('fled','remove_on_turn_end','unload_on_turn_end'):
   r=self.runtime();setattr(r.units['foe'],flag,True);before=r.native_rng.seed
   with self.assertRaisesRegex(j.UnsupportedCombat,'fleeing/removal'):r.execute_seeded_character_ability('zam',ABILITY)
   self.assertEqual(r.native_rng.seed,before)
 def test_open_counter_window_cannot_be_silently_treated_as_closed(self):
  r=self.runtime();context=deepcopy(r.native_ability_context)
  with self.assertRaisesRegex(j.UnsupportedCombat,'explicitly closed'):
   r.configure_native_character_ability_context(evasion.BUILD_0411,allow_chance_mechanics=True,ally_pools=context['allies'],enemy_pools=context['enemies'],main_units=context['main'],bypass_category=context['bypassCategory'],counter_window_open=True)
  self.assertEqual(r.native_ability_context,context)
 def test_explicitly_closed_window_does_not_draw_or_queue_a_target_counter(self):
  r=self.runtime();r.units['foe'].stats['58']=1
  r.execute_seeded_character_ability('zam','basicability_zamwesell',selected='foe')
  self.assertFalse(any(x.get('kind')=='counterRoll' or x.get('action')=='counter queued' for x in r.trace))
 def test_zero_integer_variance_spread_still_consumes_next_int_one(self):
  original=j.catalogue();data=dict(original,effect=dict(original['effect']))
  id='basicability_zamwesell_damage_BASE';data['effect'][id]={**data['effect'][id],'multiplierAmountDecimal':1,'resultVarianceDecimal':100}
  r=configure(j.CombatRuntime([unit('zam'),unit('foe','opponent')],data=data),allow_chance=False)
  r.replay_seeded_effect_checkpoint(id,'zam','foe',qualified_targets=['foe'])
  draws=[x for x in r.trace if x.get('action')=='native random draw']
  self.assertEqual([(x['kind'],x['bound']) for x in draws],[('chanceRoll',100),('varianceRoll',1)])
  reference=raw_rng(12345678);reference.next_int(100);reference.next_int(1)
  self.assertEqual(r.native_rng.seed,reference.seed);self.assertEqual(r.units['foe'].health,9999)

if __name__=='__main__':unittest.main()
