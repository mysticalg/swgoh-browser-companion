"""Broader native effect quests: original graphs and observed local counters."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as combat
import journey_player_policy as policy
import journey_resistance as resistance
from journey_damage import f32
import test_journey_player_policy as player_fixture
import test_native_split_attack_phase as opening_fixture
from test_journey_combat import unit,allow
from test_seeded_thermal_ability import configure


class EffectObjectiveTests(unittest.TestCase):
    def provider(self,tag):
        return policy.objective_player_provider(objective_provider=lambda r,owner:(policy.ObjectiveCounter('effects',tag,max(0,100-r.criteria.effects.get(tag,0))),),
            evaluation=opening_fixture.frame,auto_status=1,allow_basic_fallback=False,context_provider=player_fixture.captures)

    def test_five_additional_native_effects_are_chosen_and_applied(self):
        cases = (
            ('basicability_magnaguard','featcounter_target_lock','target_lock'),
            ('specialability_amilynholdo01','featcounter_daze_debuff','daze_debuff'),
            ('specialability_luminaraunduli01','featcounter_stifle_debuff','stifle_debuff'),
            ('specialability_finn02','featcounter_expose','expose'),
            ('basicability_bb8','featcounter_tenacity_debuff','tenacity_debuff'),
        )
        for ability,tag,effect_tag in cases:
            with self.subTest(ability=ability):
                r=player_fixture.ObjectivePlayerPolicyTests().runtime(ability,0)
                choice=self.provider(tag)(r,'a',lambda move:None)
                self.assertEqual(choice.ability,ability)
                self.assertEqual(r.criteria.effects[tag],1)
                self.assertIn(effect_tag,r.units['b'].tags)
                self.assertEqual(r.turn_machine.next_state,35)
                self.assertFalse(r.full_encounter_ready)
                if ability=='specialability_finn02':
                    self.assertTrue(any(effect.kind==3 for effect in r.units['b'].effects))
                    rolls=[row for row in r.trace if row.get('effect')=='specialability_finn02_stun_BASE' and row.get('kind')=='chanceRoll']
                    self.assertEqual(len(rolls),1)

    def test_protection_up_and_daze_can_share_one_actual_wampa_move(self):
        r=player_fixture.ObjectivePlayerPolicyTests().runtime('specialability_wampa01',0)
        r.units['a'].stats['28']=500; r.units['a'].protection=500
        objectives=(policy.ObjectiveCounter('effects','featcounter_shield_buff',10),policy.ObjectiveCounter('effects','featcounter_daze_debuff',15))
        provider=policy.objective_player_provider(objective_provider=lambda r,owner:objectives,
            evaluation=opening_fixture.frame,auto_status=1,allow_basic_fallback=False,context_provider=player_fixture.captures)
        choice=provider(r,'a',lambda move:None)
        self.assertEqual(choice.ability,'specialability_wampa01')
        self.assertEqual(r.criteria.effects['featcounter_shield_buff'],1)
        self.assertEqual(r.criteria.effects['featcounter_daze_debuff'],1)
        self.assertEqual(r.units['a'].protection,500)
        self.assertEqual(sum(shield.amount for shield in r.units['a'].bonus_shields),10000)
        self.assertIn('special_shield_buff',r.units['a'].tags)
        self.assertIn('daze_debuff',r.units['b'].tags)

    def test_tenacity_down_changes_decimal_tenacity_not_special_armor(self):
        caster=unit('bb8');foe=unit('foe','opponent',health=1000000,**{'1':1000000,'18':.25,'9':600})
        allow(caster,'basicability_bb8',0)
        r=configure(combat.CombatRuntime([caster,foe]),allow_chance=False)
        r.execute_seeded_character_ability('bb8','basicability_bb8',0,'foe')
        self.assertEqual(r.units['foe'].stat(18),f32(.25-9999))
        self.assertEqual(r.units['foe'].stat(9),600)
        self.assertEqual(resistance.unit_resistance_chance(r.units['bb8'],r.units['foe'],resistance.BUILD_0411),f32(.15))
        r.dispatch_lifecycle(32,'foe');r.dispatch_lifecycle(25,'foe');r.dispatch_lifecycle(32,'foe');r.dispatch_lifecycle(25,'foe');r.dispatch_lifecycle(32,'foe')
        self.assertEqual(r.units['foe'].stat(18),.25)
        self.assertNotIn('tenacity_debuff',r.units['foe'].tags)
        self.assertEqual(r.criteria.effects['featcounter_tenacity_debuff'],1)

    def test_original_expose_triggers_percentage_damage_on_a_later_real_hit(self):
        caster=unit('finn');foe=unit('foe','opponent',health=1000000,**{'1':1000000})
        allow(caster,'specialability_finn02',0,'special');allow(caster,player_fixture.BASIC,5)
        r=configure(combat.CombatRuntime([caster,foe]),allow_chance=False)
        r.execute_seeded_character_ability('finn','specialability_finn02',0,'foe')
        self.assertIn('expose',r.units['foe'].tags)
        before=r.units['foe'].health
        r.execute_seeded_character_ability('finn',player_fixture.BASIC,5,'foe')
        self.assertGreaterEqual(before-r.units['foe'].health,200000)
        self.assertNotIn('expose',r.units['foe'].tags)
        self.assertEqual(r.criteria.effects['featcounter_expose'],1)
        self.assertFalse(r.full_encounter_ready)

    def test_missions_failed_chance_is_an_attempt_not_a_fabricated_applied_daze(self):
        r=player_fixture.ObjectivePlayerPolicyTests().runtime('basicability_missionvao',0)
        self.provider('featcounter_daze_debuff')(r,'a',lambda move:None)
        # This genuine seeded chance roll fails the shipped 70% effect.
        self.assertEqual(r.criteria.effects['featcounter_daze_debuff'],1)
        self.assertNotIn('daze_debuff',r.units['b'].tags)
        rolls=[row for row in r.trace if row.get('effect')=='basicability_missionvao_daze_part1' and row.get('kind')=='chanceRoll']
        self.assertEqual(len(rolls),1)
        self.assertGreaterEqual(rolls[0]['roll'],70)

    def test_expose_damage_and_expiry_are_confined_to_the_actually_hit_holder(self):
        caster=unit('spy');foes=[unit(id,'opponent',health=1000000,**{'1':1000000}) for id in ('one','two')]
        # Actual catalogue rank4 is its first 100% Expose graph.
        allow(caster,'specialability_geonosianspy02',4,'special');allow(caster,player_fixture.BASIC,5)
        r=configure(combat.CombatRuntime([caster,*foes]),allow_chance=False)
        r.execute_seeded_character_ability('spy','specialability_geonosianspy02',4,'one')
        self.assertTrue(all('expose' in r.units[id].tags for id in ('one','two')))
        other_health=r.units['two'].health
        r.execute_seeded_character_ability('spy',player_fixture.BASIC,5,'one')
        self.assertNotIn('expose',r.units['one'].tags)
        self.assertIn('expose',r.units['two'].tags)
        self.assertEqual(r.units['two'].health,other_health)
        self.assertEqual(r.criteria.effects['featcounter_expose'],2)


if __name__=='__main__':unittest.main()
