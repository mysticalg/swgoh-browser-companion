import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'helper'))
import gac_buff_counter_tags as catalogue


def provider(counter, ability):
    return next(row for row in catalogue.DATA[counter] if row['ability'] == ability)


class NativeBuffCounterTags(unittest.TestCase):
    def test_live_ezra_tier_two_has_exact_same_grant_tags(self):
        row = provider('featcounter_shield_buff', 'specialability_ezrabridgers302')
        expected = {'shield_buff', 'featcounter_shield_buff', 'shield_buff_20pct', 'clearable_buff', 'countable_buff', 'buff'}
        self.assertEqual(set(catalogue.tags_for(row, 2)), expected)
        unit = dict(definition='EZRABRIDGERS3:SEVEN_STAR', skills={'specialskill_EZRABRIDGERS302': 2})
        resolved = catalogue.resolve('featcounter_shield_buff', row['ability'], unit)
        self.assertEqual(set(resolved['tags']), expected)
        self.assertEqual(resolved['nativeTier'], 2)

    def test_special_variants_do_not_invent_global_paired_tags(self):
        wampa = provider('featcounter_shield_buff', 'specialability_wampa01')
        stranger = provider('featcounter_retribution', 'specialability_stranger02')
        self.assertIn('special_shield_buff', catalogue.tags_for(wampa, 0))
        self.assertNotIn('shield_buff', catalogue.tags_for(wampa, 0))
        self.assertIn('special_retribution', catalogue.tags_for(stranger, 0))
        self.assertNotIn('retribution', catalogue.tags_for(stranger, 0))

    def test_every_supported_tier_is_an_intersection_not_a_union(self):
        for rows in catalogue.DATA.values():
            for row in rows:
                for tier in row['tierEvidence']:
                    expected = set.intersection(*(set(grant['tags']) for grant in tier['grants'])) if tier['grants'] and not tier['unresolvedReferences'] else set()
                    self.assertEqual(set(tier['commonTags']), expected)
                    if tier['tier'] in row['supportedTiers']:
                        self.assertIn(row['counter'], expected)

    def test_unknown_locked_skills_tiers_or_units_fail_admission(self):
        row = provider('featcounter_shield_buff', 'specialability_ezrabridgers302')
        unit = dict(base=row['unit'], skills={row['skill']: 2})
        self.assertTrue(catalogue.eligible(row, unit))
        for value in (None, True, '2', -1, 99):
            self.assertFalse(catalogue.eligible(row, dict(unit, skills={row['skill']: value})))
        self.assertFalse(catalogue.eligible(row, dict(unit, skills={})))
        self.assertFalse(catalogue.eligible(row, dict(unit, base='JUHANI')))
        self.assertIsNone(catalogue.resolve('unknown', row['ability'], unit))
        self.assertIsNone(catalogue.resolve(row['counter'], 'unknown', unit))
        hidden = [row for rows in catalogue.DATA.values() for row in rows if row['skill'] is None]
        self.assertTrue(hidden)
        self.assertTrue(all(not catalogue.eligible(row, dict(base=row['unit'], skills={})) for row in hidden))

    def test_native_sources_and_compiled_provider_coverage_are_pinned(self):
        self.assertEqual({key: len(rows) for key, rows in catalogue.DATA.items()},
                         {'featcounter_shield_buff': 34, 'featcounter_retribution': 25})
        self.assertEqual(set(catalogue.PROVENANCE['sourceSha256']),
                         {'ability.json', 'effect.json', 'skill.json', 'quest-combat-catalogue.json.gz', 'questcombat-effect-abilities.json.gz'})
        self.assertTrue(all(len(value) == 64 for value in catalogue.PROVENANCE['sourceSha256'].values()))

    def test_branch_intersection_param_references_and_cycles(self):
        spec = importlib.util.spec_from_file_location('buff_tag_builder', ROOT / 'tools/build_gac_buff_counter_tags.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        tag = 'featcounter_shield_buff'
        effect = lambda identity, tags, **more: dict(id=identity, descriptiveTag=[dict(tag=value) for value in tags], **more)
        effects = {'branch': effect('branch', [], effectReference=[dict(id='left')], param=['right']),
                   'left': effect('left', [tag, 'shared', 'left-only'], effectReference=[dict(id='branch')]),
                   'right': effect('right', [tag, 'shared', 'right-only'])}
        ability = dict(id='ability', effectReference=[dict(id='branch')], tier=[dict(effectReference=[])])
        result = builder.analyse_tier(ability, effects, tag, 0)
        self.assertEqual(set(result['commonTags']), {tag, 'shared'})
        self.assertEqual(len(result['grants']), 2)
        self.assertEqual(result['reachableEffects'], 3)
        self.assertEqual(builder.analyse_tier(ability, effects, tag, 1)['commonTags'], [])
        effects['branch']['effectReference'].append(dict(id='missing-native-effect'))
        unknown = builder.analyse_tier(ability, effects, tag, 0)
        self.assertEqual(unknown['commonTags'], [])
        self.assertEqual(unknown['unresolvedReferences'], ['missing-native-effect'])


if __name__ == '__main__':
    unittest.main()
