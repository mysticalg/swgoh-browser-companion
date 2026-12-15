import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'helper'))
import gac_unique_buff_providers as providers


class NativeRareBuffProviders(unittest.TestCase):
    def test_actual_native_classifications_and_direct_all_tier_proof(self):
        self.assertEqual(providers.ACTUAL_TAGS, {'special_buff', 'countable_special_buff'})
        self.assertNotIn('featcounter_unique_buffs', providers.ALL_EFFECT_TAGS)
        ackbar = next(row for row in providers.DATA['special_buff'] if row['unit'] == 'ADMIRALACKBAR')
        vader = next(row for row in providers.DATA['countable_special_buff'] if row['unit'] == 'VADER')
        for row in (ackbar, vader):
            self.assertEqual(row['kind'], 'special')
            self.assertEqual(row['supportedTiers'], list(range(8)))
            for tier in row['tierEvidence']:
                self.assertTrue(tier['effects'])
                self.assertTrue(set(row['classifications']) & set(tier['tags']))
                self.assertTrue(all(target['battleSide'] == 2 for effect in tier['effects'] for target in effect['targets']))
        self.assertEqual(ackbar['tierEvidence'][0]['effects'][0]['id'], 'specialability_admiralackbar02_tacticalgenius_BASE')
        self.assertIn('featcounter_vader_merciless_buff', providers.tags_for(vader, 7))

    def test_locked_skill_required_and_unknown_tiers_never_admitted(self):
        ackbar = providers.DATA['special_buff'][0]
        unit = dict(definition='ADMIRALACKBAR:SEVEN_STAR', skills={ackbar['skill']: 0})
        self.assertTrue(providers.eligible(ackbar, unit))
        self.assertEqual(providers.providers_for(unit), [ackbar])
        for tier in (-1, 8, True, '7', None):
            self.assertFalse(providers.eligible(ackbar, dict(unit, skills={ackbar['skill']: tier})))
        self.assertFalse(providers.eligible(ackbar, dict(unit, skills={})))
        self.assertFalse(providers.eligible(ackbar, dict(unit, definition='VADER:SEVEN_STAR')))
        self.assertEqual(providers.tags_for(ackbar, True), ())
        self.assertEqual(providers.tags_for(ackbar, 8), ())

    def test_provenance_and_counter_qualification_are_explicit(self):
        self.assertTrue(providers.PROVENANCE['version'].startswith('0.41.1:'))
        self.assertEqual(set(providers.PROVENANCE['sourceSha256']),
                         {'ability.json', 'effect.json', 'skill.json', 'quest-combat-catalogue.json.gz'})
        self.assertTrue(all(len(value) == 64 for value in providers.PROVENANCE['sourceSha256'].values()))
        self.assertIn('does not establish', providers.PROVENANCE['qualification'])

    def test_generator_rejects_enemy_and_context_dependent_primary_effects(self):
        spec = importlib.util.spec_from_file_location('rare_buff_builder', ROOT / 'tools/build_gac_unique_buff_providers.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        effect = dict(id='primary', type=9, param=['FORCE_BUFF'], descriptiveTag=[dict(tag='special_buff')],
                      target=[dict(battleSide=2, unitSelect=1)])
        ability = dict(effectReference=[dict(id='primary')])
        self.assertEqual(builder.primary_effects(ability, {'primary': effect}, 0)[0]['id'], 'primary')
        for changed in (dict(effect, target=[dict(battleSide=1, unitSelect=1)]),
                        dict(effect, param=['FORCE_BUFF', 'CONTEXTUAL_EXECUTE']),
                        dict(effect, param=['FORCE_DEBUFF'])):
            with self.assertRaises(ValueError):
                builder.primary_effects(ability, {'primary': changed}, 0)


if __name__ == '__main__':
    unittest.main()
