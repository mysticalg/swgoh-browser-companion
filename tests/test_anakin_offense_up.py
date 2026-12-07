"""Original active special graph with controlled offline component inputs."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as combat
from test_journey_combat import unit,allow
from test_seeded_thermal_ability import configure

ABILITY='specialability_anakinknight01'

class AnakinOffenseUpTests(unittest.TestCase):
 def test_active_original_special_buffs_six_allies_and_counts_six_attempts(self):
  caster=unit('anakin');caster.categories.add('selftag_anakinknight')
  allow(caster,ABILITY,3,'special')
  allies=[caster,*[unit('ally'+str(i)) for i in range(5)]]
  enemy=unit('foe','opponent',health=1000000,**{'1':1000000})
  runtime=configure(combat.CombatRuntime([*allies,enemy]),allow_chance=False)
  # This unmodified active definition contains a legacy 50% trigger row.
  # Native active activation does not evaluate it or roll a condition gate.
  self.assertTrue(runtime.data['ability'][ABILITY]['triggerCondition'])
  runtime.execute_seeded_character_ability('anakin',ABILITY,3,'foe')
  for ally in allies:
   self.assertEqual((runtime.units[ally.id].stat(6),runtime.units[ally.id].stat(7)),(1500,1500))
   self.assertIn('attack_buff',runtime.units[ally.id].tags)
  self.assertEqual(runtime.criteria.effects['featcounter_attack_buff'],6)
  self.assertEqual(runtime.criteria.abilities[ABILITY],1)
  self.assertEqual(runtime.units['anakin'].cooldowns[ABILITY],3)
  self.assertGreater(runtime.units['foe'].health,0)

 def test_triggered_passive_registration_remains_a_separate_requirement(self):
  with self.assertRaisesRegex(combat.UnsupportedCombat,'activation/charge'):
   combat.ability_plan(ABILITY,3,passive=True)

 def highest_tier_runtime(self):
  caster=unit('anakin',protection=500,**{'21':1.0})
  caster.categories.update(('selftag_anakinknight','affiliation_republic'))
  republic=unit('republic');republic.categories.add('affiliation_republic')
  outsider=unit('outsider')
  enemy=unit('foe','opponent',health=1000000,**{'1':1000000})
  allow(caster,ABILITY,6,'special')
  return configure(combat.CombatRuntime([caster,republic,outsider,enemy]))

 def test_actual_highest_tier_critical_creates_independent_republic_bonus_protection(self):
  runtime=self.highest_tier_runtime()
  runtime.execute_seeded_character_ability('anakin',ABILITY,6,'foe')
  for key in ('anakin','republic'):
   self.assertEqual(combat.shields.UnitShieldPool(runtime.units[key]).bonus,1000)
   self.assertIn('shield_buff',runtime.units[key].tags)
   self.assertAlmostEqual(runtime.units[key].stat(21),1.25 if key=='anakin' else .25)
   self.assertEqual(runtime.units[key].stat(22),.25)
  self.assertEqual(runtime.units['anakin'].protection,500)
  self.assertEqual(runtime.units['outsider'].bonus_shields,[])
  self.assertEqual(runtime.criteria.effects['featcounter_shield_buff'],2)
  self.assertEqual(runtime.criteria.effects['featcounter_attack_buff'],3)

 def test_depletion_removes_only_its_bonus_protection_tracker_and_keeps_offense_up(self):
  runtime=self.highest_tier_runtime()
  runtime.execute_seeded_character_ability('anakin',ABILITY,6,'foe')
  anakin=runtime.units['anakin']
  runtime.update_health(anakin,0,-1200)
  self.assertEqual(anakin.protection,300)
  self.assertEqual(anakin.bonus_shields,[])
  self.assertNotIn('shield_buff',anakin.tags)
  self.assertIn('attack_buff',anakin.tags)
  self.assertEqual(combat.shields.UnitShieldPool(runtime.units['republic']).bonus,1000)

 def test_native_one_turn_expiry_discards_bonus_balance_without_touching_permanent(self):
  runtime=self.highest_tier_runtime()
  runtime.execute_seeded_character_ability('anakin',ABILITY,6,'foe')
  runtime.dispatch_lifecycle(25,'anakin')
  runtime.dispatch_lifecycle(32,'anakin')
  self.assertEqual(runtime.units['anakin'].bonus_shields,[])
  self.assertEqual(runtime.units['anakin'].protection,500)
  self.assertEqual(combat.shields.UnitShieldPool(runtime.units['republic']).bonus,1000)

 def test_damage_uses_combined_protection_before_calculating_health_loss(self):
  runtime=self.highest_tier_runtime()
  runtime.execute_seeded_character_ability('anakin',ABILITY,6,'foe')
  attack=dict(id='shield_test_damage',type=1,param=['ATTACK_DAMAGE','NO_COUNTER_ATTACK','NO_HEALTH_STEAL'],damageType=1,multiplierAmountDecimal=15000,target=[dict(unitSelect=2,battleSide=3)])
  runtime.data=dict(runtime.data,effect=dict(runtime.data['effect'],shield_test_damage=attack),ability=dict(runtime.data['ability'],shield_test_attack=dict(abilityType=7,effectReference=[dict(id=attack['id'])])))
  runtime.scripts.effects=runtime.data['effect']
  allow(runtime.units['foe'],'shield_test_attack')
  runtime.execute('foe','shield_test_attack',selected='anakin',decisions=[dict(effect=attack['id'],target='anakin',hit=True)])
  self.assertEqual(runtime.units['anakin'].health,10000)
  self.assertEqual(runtime.units['anakin'].protection,0)
  self.assertEqual(runtime.units['anakin'].bonus_shields,[])
  damage=next(row for row in runtime.trace if row.get('effect')==attack['id'] and row.get('action')=='damage')
  self.assertEqual((damage['hpDamage'],damage['protectionDamage']),(0,1500))

 def test_bonus_protection_does_not_block_or_expire_on_speed_clock_updates(self):
  runtime=self.highest_tier_runtime()
  runtime.execute_seeded_character_ability('anakin',ABILITY,6,'foe')
  runtime.advance_time(1)
  self.assertEqual(combat.shields.UnitShieldPool(runtime.units['anakin']).bonus,1000)

if __name__=='__main__':unittest.main()
