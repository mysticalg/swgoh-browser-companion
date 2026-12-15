"""Original Terentatek immediate query, not a fabricated persistent handler."""
from copy import deepcopy
import unittest

import journey_combat as combat
import test_native_healing_runtime as healing
import test_seeded_thermal_ability as seeded


QUERY = 'uniqueability_terentatek01_do_i_have_bleed_or_poison'


class QueryLifetimeTests(unittest.TestCase):
    def runtime(self):
        return seeded.configure(healing.NativeHealingRuntimeTests().runtime())

    def test_original_query_expiry_metadata_does_not_install_a_persistent_effect(self):
        actual = self.runtime()
        without_metadata = self.runtime()
        definition = actual.data['effect'][QUERY]
        self.assertEqual(definition['type'], 11)
        self.assertEqual(definition['expirationCondition'],
                         [dict(conditionType=2, conditionValue='', priority=0)])
        stripped = dict(definition, expirationCondition=[])
        without_metadata.data = dict(without_metadata.data,
            effect=dict(without_metadata.data['effect'], **{QUERY: stripped}))
        without_metadata.scripts.effects = without_metadata.data['effect']
        for runtime in (actual, without_metadata):
            runtime.units['a'].effects.append(combat.Persistent('observed-poison', {'poisoned_debuff'}, kind=3))
            runtime.units['a'].refresh_tags()
        before = deepcopy(actual.units['a'].effects)
        results = [runtime.replay_seeded_effect_checkpoint(QUERY, 'a', qualified_targets=['a'])
                   for runtime in (actual, without_metadata)]
        self.assertEqual(results, [[{'a': 1.0}], [{'a': 1.0}]])
        self.assertEqual(actual.units['a'].effects, before)
        self.assertEqual(actual.units, without_metadata.units)
        self.assertEqual(actual.scripts.bindings, without_metadata.scripts.bindings)
        self.assertEqual(actual.scripts.bindings, [])
        self.assertEqual(actual.native_rng.seed, without_metadata.native_rng.seed)
        self.assertEqual(actual.trace, without_metadata.trace)
        self.assertFalse(actual.full_encounter_ready)

    def test_original_query_preserves_its_poison_or_bleed_self_target_filter(self):
        for tag, expected in ((None, []), ('poisoned_debuff', ['a']),
                              ('bleed_debuff', ['a']), ('unrelated_debuff', [])):
            with self.subTest(tag=tag):
                runtime = self.runtime()
                if tag:
                    runtime.units['a'].effects.append(combat.Persistent('observed-tag', {tag}, kind=3))
                    runtime.units['a'].refresh_tags()
                self.assertEqual(runtime._native_qualify(QUERY, 'a', ['a', 'b'], None), expected)

    def test_query_metadata_does_not_bypass_unknown_condition_or_trigger_guards(self):
        for updates, message in ((dict(expirationCondition=[dict(conditionType=9999)]), 'condition'),
                                 (dict(triggerCondition=[dict(conditionType=2)]), 'trigger handlers')):
            with self.subTest(updates=updates):
                runtime = self.runtime()
                original = runtime.data['effect'][QUERY]
                definition = dict(original, **updates)
                runtime.data = dict(runtime.data,
                    effect=dict(runtime.data['effect'], **{QUERY: definition}))
                runtime.scripts.effects = runtime.data['effect']
                before = deepcopy((runtime.units, runtime.trace, runtime.native_rng.seed))
                with self.assertRaisesRegex(combat.UnsupportedCombat, message):
                    runtime.replay_seeded_effect_checkpoint(QUERY, 'a', qualified_targets=['a'])
                self.assertEqual((runtime.units, runtime.trace, runtime.native_rng.seed), before)

    def test_other_instantaneous_modules_keep_their_lifetime_guard(self):
        runtime = self.runtime()
        definition = dict(runtime.data['effect']['query_armor_self'],
                          expirationCondition=[dict(conditionType=2)])
        with self.assertRaisesRegex(combat.UnsupportedCombat, 'Unexpected persistent lifetime'):
            combat.validate_effect({definition['id']: definition}, definition['id'])


if __name__ == '__main__':
    unittest.main()
