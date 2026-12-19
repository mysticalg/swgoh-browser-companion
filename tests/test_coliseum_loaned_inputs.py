"""Qualified neutral loan inputs. No saved account imports or requests."""
from copy import deepcopy
import gzip
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from test_coliseum_upgrades import setUpModule
import coliseum_loaned_inputs as inputs


ROOT = Path(__file__).resolve().parents[1]
with gzip.open(ROOT / 'helper/ability-catalogue.json.gz', 'rt', encoding='utf8') as source:
    DATA = json.load(source)
with gzip.open(ROOT / 'helper/era-upgrade-catalogue.json.gz', 'rt', encoding='utf8') as source:
    ERA = json.load(source)['eras']['ERA11_ROGUEONE']
LEVELS = {row['level']: row for row in ERA['eraLevel']}


def project(base='SAWGERRERA', level=18, role=2, data=None, definition=None):
    return inputs.project_loaned(base + ':LOANED', level,
                                 LEVELS[level] if definition is None else definition,
                                 role, DATA if data is None else data)


class LoanedInputs(unittest.TestCase):
    def test_all_eighteen_captured_loans_have_qualified_seven_star_stats(self):
        held = inputs.catalogue()
        self.assertEqual(len(held['units']), 18)
        for identity in held['units']:
            with self.subTest(identity=identity):
                result = project(identity.split(':')[0])
                unit = result['unitInput']
                self.assertEqual(unit['rarity'], 7)
                self.assertEqual(unit['mods'], [])
                self.assertEqual(len(result['computed']['nativeStats']), 62)
                self.assertEqual(result['initialState']['healthPercent'], 100)
                self.assertFalse(result['combatReady'])

    def test_held_era_level_and_prefix_gear_are_applied_without_owned_inputs(self):
        result = project()
        definition = LEVELS[18]
        unit = result['unitInput']
        self.assertEqual((unit['level'], unit['gear'], unit['relic']),
                         (definition['currentUnitLevel'], definition['currentGearTier'], definition['currentRelicTier']))
        expected = inputs.journey_stats.DATA['unitData']['SAWGERRERA']['gearLvl'][str(unit['gear'])]['gear'][:definition['currentGearPieces']]
        self.assertEqual(unit['equipment'], expected)
        self.assertEqual(result['equipmentSlots'], dict(enumerate(expected)))

    def test_recipe_thresholds_preserve_absent_skill_and_zero_based_tier(self):
        held = inputs.catalogue()
        loan = held['units']['SAWGERRERA:LOANED']
        skill = 'basicskill_SAWGERRERA'
        self.assertNotIn(skill, inputs.skill_tiers(loan, 9, held))
        self.assertEqual(inputs.skill_tiers(loan, 10, held)[skill], 0)
        self.assertEqual(inputs.skill_tiers(loan, 24, held)[skill], 0)
        self.assertEqual(inputs.skill_tiers(loan, 25, held)[skill], 1)
        self.assertEqual(inputs.skill_tiers(loan, 125, held)[skill], 6)
        self.assertNotIn('leaderskill_SAWGERRERA', inputs.skill_tiers(loan, 14, held))
        self.assertEqual(inputs.skill_tiers(loan, 15, held)['leaderskill_SAWGERRERA'], 0)

    def test_iteration_stops_before_a_later_lower_threshold(self):
        held = dict(skill={'s': dict(tier=[dict(recipeId='a'), dict(recipeId='b'), dict(recipeId='c')])},
                    recipeThresholds=dict(a=10, b=30, c=15))
        self.assertEqual(inputs.skill_tiers(dict(skillReferences=[dict(id='s')]), 20, held), {'s': 0})

    def test_missing_skill_retains_native_context_default_without_storing_tier_zero(self):
        result = project(level=1)
        self.assertEqual(result['skills'], {})
        ability = result['abilities']['basicability_sawgerrera']
        self.assertEqual(ability['tier'], 0)
        self.assertEqual(ability['nativeSkillTier'], 0)
        self.assertTrue(ability['unlockVerified'])

    def test_native_loan_factory_has_no_inherited_source_despite_cassian_labels(self):
        result = project('CASSIANANDOR')
        self.assertTrue(any(ref['inheritMappingId'] for ref in result['nativeDefinition']['abilityReferences']))
        self.assertIsNone(result['inheritedSource'])
        self.assertTrue(all(row['inheritedSource'] is None for row in result['abilities'].values()))
        self.assertIn('basicability_cassianandor', result['abilities'])

    def test_leader_context_requires_actual_leader_role(self):
        self.assertIn('leaderability_sawgerrera', project(role=2)['abilities'])
        self.assertNotIn('leaderability_sawgerrera', project(role=1)['abilities'])

    def test_unknown_definition_and_unheld_level_do_not_substitute_a_base(self):
        with self.assertRaisesRegex(inputs.UnsupportedLoanedInput, 'exact loaned UnitDefinition'):
            project('MOROFF')
        with self.assertRaisesRegex(inputs.UnsupportedLoanedInput, 'exact loaned Era level'):
            project(definition=LEVELS[17])
        with self.assertRaisesRegex(inputs.UnsupportedLoanedInput, 'held loaned Era level'):
            inputs.project_loaned('SAWGERRERA:LOANED', 0, {}, 2, DATA)

    def test_different_version_or_mutated_skill_does_not_cross_qualifications(self):
        data = dict(DATA, version='unknown')
        with self.assertRaisesRegex(inputs.UnsupportedLoanedInput, 'versions disagree'):
            project(data=data)
        skill = deepcopy(DATA['skill']['basicskill_SAWGERRERA'])
        skill['tier'][0]['recipeId'] = 'unknown'
        data = dict(DATA, skill=dict(DATA['skill'], basicskill_SAWGERRERA=skill))
        with self.assertRaisesRegex(inputs.UnsupportedLoanedInput, 'skill definition changed'):
            project(data=data)

    def test_stat_reference_and_graph_mutation_under_same_version_are_rejected(self):
        raw = deepcopy(inputs.journey_stats.DATA['unitData']['SAWGERRERA'])
        raw['growthModifiers']['7']['2'] += 1
        with patch.dict(inputs.journey_stats.DATA['unitData'], SAWGERRERA=raw):
            with self.assertRaisesRegex(inputs.UnsupportedLoanedInput, 'base stat inputs changed'):
                project()
        data = dict(DATA, ability=dict(DATA['ability'], basicability_sawgerrera={}))
        with self.assertRaisesRegex(inputs.UnsupportedLoanedInput, 'ability definition changed'):
            project(data=data)

    def test_relic_contribution_and_placeholder_equipment_remain_explicit(self):
        definition = dict(LEVELS[18], currentRelicTier=3)
        with self.assertRaisesRegex(inputs.UnsupportedLoanedInput, 'relic stat-group'):
            project(definition=definition)
        definition = dict(LEVELS[18], currentGearTier=13, currentGearPieces=1)
        with self.assertRaisesRegex(inputs.UnsupportedLoanedInput, 'equipment contribution'):
            project(definition=definition)

    def test_input_catalogue_and_held_definition_are_not_mutated(self):
        definition = deepcopy(LEVELS[18])
        expected = deepcopy(definition)
        result = project(definition=definition)
        result['nativeDefinition']['rarity'] = 1
        self.assertEqual(definition, expected)
        self.assertEqual(inputs.catalogue()['units']['SAWGERRERA:LOANED']['rarity'], 7)


if __name__ == '__main__':
    unittest.main()
