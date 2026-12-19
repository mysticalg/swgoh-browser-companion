"""Offline Era construction tests. Every persistence path is isolated."""
from copy import deepcopy
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_coliseum_upgrades import setUpModule
import coliseum_era_inputs as inputs
from protocol import decode, field, first

ERA, NOW = 'ERA11_ROGUEONE', 1797200000
BASE, ID, DEF = 'MOROFF', 'owned-fixture', 'MOROFF:THREE_STAR'
SKILL, ABILITY = 'native-fixture-skill', 'native-fixture-ability'

def raw_unit(extra=b''):
    return (field(1, ID)+field(2, DEF)+field(8, 3)+field(9, 1)+field(19, 1)
            +field(16, field(1, SKILL)+field(2, 0))+extra)

def fixture(level=1, extra_status=b'', raw=None):
    return {1: [b'fixture-player'], 5: [field(1, raw_unit() if raw is None else raw)],
            84: [field(1, ERA)+field(3, field(1, BASE)+field(2, level)+extra_status)]}

def squad(identity=ID, definition=DEF):
    return field(1, field(1, identity)+field(2, definition)+field(3, 0)+field(12, 2))+field(4, 62)

def catalogue():
    return dict(version=inputs.journey_stats.DATA['version'], unit={DEF: dict(rarity=3, skillReferences=[dict(id=SKILL)],
                    abilityReferences=[dict(id=ABILITY, kind='basic', requiredTier=1, requiredRarity=3,
                                             requiredSkillTier=0, requiredRelicTier=1)])},
                skill={SKILL: dict(abilityReference=ABILITY)},
                ability={ABILITY: dict(tier=[dict()])})


class EraInputs(unittest.TestCase):
    def test_owned_moroff_mapping_labels_use_recorded_skill_tier_without_inheritance(self):
        data = inputs._catalogue()
        basic = next(ref for ref in data['unit'][DEF]['abilityReferences']
                     if ref['id'] == 'basicability_moroff')
        self.assertEqual((basic['inheritMappingId'], basic['requiredSkillTier']), ('1', -1))
        raw = (field(1, ID)+field(2, DEF)+field(8, 3)+field(9, 1)+field(19, 1)
               +field(16, field(1, 'basicskill_MOROFF')+field(2, 2)))
        before = deepcopy(data['unit'][DEF])
        result = inputs.resolve(fixture(raw=raw), squad(), NOW, data=data)
        self.assertTrue(result['nativeKnown'], result)
        ability = result['units'][0]['abilities']['basicability_moroff']
        self.assertEqual((ability['mappedSkill'], ability['nativeSkillTier'], ability['tier']),
                         ('basicskill_MOROFF', 2, 2))
        self.assertEqual(data['unit'][DEF], before)

    def test_real_moroff_mapping_label_does_not_allow_an_inherited_source_cell(self):
        cell = field(1, ID)+field(2, DEF)+field(3, 0)+field(12, 2)+field(18, 'other-owned-unit')
        result = inputs.resolve(fixture(), field(1, cell), NOW, data=inputs._catalogue())
        self.assertFalse(result['nativeKnown'])
        self.assertIn('inherited', result['units'][0]['reason'])
        self.assertIsNone(result['units'][0]['abilities'])

    def test_owned_era_transform_uses_native_level_tier_relic_and_float_stats(self):
        initial = fixture()
        before = deepcopy(initial)
        result = inputs.resolve(initial, squad(), NOW, data=catalogue())
        self.assertTrue(result['nativeKnown'], result)
        unit = result['units'][0]
        self.assertEqual((unit['eraLevel'], unit['unitInput']['level'], unit['unitInput']['gear'],
                          unit['unitInput']['relic']), (1, 2, 1, 1))
        self.assertEqual(len(unit['computed']['nativeStats']), 62)
        self.assertEqual(unit['abilities'][ABILITY]['nativeSkillTier'], 0)
        self.assertEqual(initial, before)
        self.assertFalse(result['combatReady'])

    def test_era_zero_retains_owned_normal_inputs_without_inventing_a_level(self):
        result = inputs.resolve(fixture(level=0), squad(), NOW, data=catalogue())
        self.assertTrue(result['nativeKnown'], result)
        self.assertEqual(result['units'][0]['unitInput']['level'], 1)

    def test_era_prefix_adds_exact_current_tier_gear(self):
        result = inputs.resolve(fixture(level=2), squad(), NOW, data=catalogue())
        self.assertTrue(result['nativeKnown'], result)
        expected = inputs.journey_stats.DATA['unitData'][BASE]['gearLvl']['1']['gear'][:2]
        self.assertEqual(result['units'][0]['unitInput']['equipment'], expected)

    def test_existing_same_tier_nonprefix_slot_is_preserved(self):
        gear = inputs.journey_stats.DATA['unitData'][BASE]['gearLvl']['1']['gear']
        raw = raw_unit(field(18, field(1, gear[5])+field(2, 5)))
        result = inputs.resolve(fixture(level=2, raw=raw), squad(), NOW, data=catalogue())
        self.assertTrue(result['nativeKnown'], result)
        self.assertEqual(result['units'][0]['equipmentSlots'], {0: gear[0], 1: gear[1], 5: gear[5]})

    def test_conflicting_or_cross_tier_existing_equipment_is_explicitly_unsupported(self):
        raw = raw_unit(field(18, field(1, 'wrong-piece')+field(2, 0)))
        result = inputs.resolve(fixture(level=2, raw=raw), squad(), NOW, data=catalogue())
        self.assertFalse(result['nativeKnown'])
        self.assertIn('conflicts', result['units'][0]['reason'])
        target = next(r for r in inputs._eras()[ERA]['eraLevel'] if r['currentGearTier'] > 1)
        result = inputs.resolve(fixture(level=target['level'], raw=raw), squad(), NOW, data=catalogue())
        self.assertFalse(result['nativeKnown'])
        self.assertIn('crosses', result['units'][0]['reason'])

    def test_overcharge_inputs_are_retained_and_never_silently_dropped(self):
        groups = field(4, field(1, 'actual-stat-group')+field(3, 4))
        result = inputs.resolve(fixture(extra_status=groups), squad(), NOW, data=catalogue())
        self.assertFalse(result['nativeKnown'])
        self.assertEqual(result['units'][0]['statGroups'], {'actual-stat-group': 4})
        self.assertIn('Overcharge', result['units'][0]['reason'])
        self.assertFalse(result['units'][0]['computed']['completeForEra'])

    def test_loan_shared_level_and_independent_stat_groups_are_retained(self):
        source = fixture()
        group = field(3, field(1, 'loan-stat-group')+field(3, 7))
        source[84][0] += field(5, 30)+field(8, field(1, 'SAWGERRERA')+group)
        result = inputs.resolve(source, squad('SAWGERRERA:LOANED', 'SAWGERRERA:LOANED'), NOW, data=inputs._catalogue())
        unit = result['units'][0]
        self.assertFalse(result['nativeKnown'])
        self.assertEqual(unit['eraLevel'], 30)
        self.assertEqual(unit['statGroups'], {'loan-stat-group': 7})
        self.assertIsNotNone(unit['computed'])
        self.assertFalse(unit['computed']['completeForEra'])
        self.assertIn('Overcharge', unit['reason'])
        self.assertTrue(any('Overcharge' in row for row in unit['blockers']))

    def test_qualified_current_loan_has_native_skills_without_an_executable(self):
        source = fixture();source[84][0] += field(5,18)
        result = inputs.resolve(source,squad('SAWGERRERA:LOANED','SAWGERRERA:LOANED'),NOW,data=inputs._catalogue())
        self.assertTrue(result['nativeKnown'],result)
        unit = result['units'][0]
        self.assertFalse(unit['owned'])
        self.assertEqual(unit['eraLevel'],18)
        self.assertEqual(len(unit['computed']['nativeStats']),62)
        self.assertTrue(unit['abilities'])
        self.assertTrue(unit['computed']['completeForEra'])

    def test_unreleased_owned_and_expired_loan_cannot_initialize(self):
        raw = field(1, ID)+field(2, 'BAILORGANA:THREE_STAR')+field(8, 3)+field(9, 1)+field(19, 1)
        result = inputs.resolve(fixture(raw=raw), squad(ID, 'BAILORGANA:THREE_STAR'), NOW, data=catalogue())
        self.assertFalse(result['nativeKnown'])
        self.assertIn('unreleased', result['units'][0]['reason'])
        schedule = deepcopy(inputs._schedules()[ERA])
        for loan in schedule['loaned']:
            loan['expireTime'] = '1'
        with patch.object(inputs, '_schedules', return_value={ERA: schedule}):
            result = inputs.resolve(fixture(), squad('SAWGERRERA:LOANED', 'SAWGERRERA:LOANED'), NOW, data=catalogue())
        self.assertIn('unexpired', result['units'][0]['reason'])

    def test_duplicate_status_or_mismatched_definition_blocks(self):
        source = fixture()
        source[84][0] += field(3, field(1, BASE)+field(2, 1))
        self.assertFalse(inputs.resolve(source, squad(), NOW, data=catalogue())['nativeKnown'])
        result = inputs.resolve(fixture(), squad(ID, 'MOROFF:FOUR_STAR'), NOW, data=catalogue())
        self.assertIn('exact owned', result['units'][0]['reason'])

    def test_missing_ability_mapping_and_forced_inputs_do_not_use_defaults(self):
        data = catalogue();data['skill'] = {}
        result = inputs.resolve(fixture(), squad(), NOW, data=data)
        self.assertIn('mapping', result['units'][0]['reason'])
        cell = field(1, ID)+field(2, DEF)+field(3, 0)+field(19, 135)
        result = inputs.resolve(fixture(), field(1, cell), NOW, data=catalogue())
        self.assertIn('forced-level', result['units'][0]['reason'])

    def test_catalogue_versions_must_match(self):
        data = catalogue();data['version'] = 'different-version'
        result = inputs.resolve(fixture(), squad(), NOW, data=data)
        self.assertFalse(result['nativeKnown'])
        self.assertIn('versions disagree', result['units'][0]['reason'])


if __name__ == '__main__':
    unittest.main()
