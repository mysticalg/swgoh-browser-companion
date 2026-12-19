"""Original Coliseum recovery leaves execute without resistance draws."""
from copy import deepcopy
import unittest

from test_coliseum_upgrades import setUpModule
import test_native_healing_runtime as healing_fixture
from test_seeded_thermal_ability import configure, raw_rng
import journey_combat as combat


HEALTH = 'uniqueability_coliseumboss_heroability01_era10_health_recovery_10pct'
SHIELD = 'uniqueability_coliseumboss_heroability01_era10_protection_recovery_10pct'


class RecoveryFlags(unittest.TestCase):
    def runtime(self):
        runtime = configure(healing_fixture.NativeHealingRuntimeTests().runtime())
        runtime.units['a'].categories.add('affiliation_newrepublic')
        runtime.units['a'].stats['18'] = 10  # Hostile recovery would resist if incorrectly queried.
        return runtime

    def snapshot(self, runtime):
        return deepcopy((runtime.units, runtime.trace, runtime.criteria,
                         runtime.battle_statistics, runtime.native_rng.seed))

    def test_actual_generic_hero_health_and_protection_leaves_are_admitted(self):
        data = combat.catalogue()
        for identity in (HEALTH, SHIELD):
            with self.subTest(effect=identity):
                self.assertIn('UNRESISTABLE', data['effect'][identity]['param'])
                combat.validate_effect(data['effect'], identity)

    def test_actual_health_and_protection_change_pools_without_resistance_draw(self):
        for identity, expected_health, expected_shield in ((HEALTH, 2000, 50), (SHIELD, 1000, 150)):
            with self.subTest(effect=identity):
                runtime = self.runtime()
                reference = raw_rng(runtime.native_rng.seed)
                reference.next_int(100)  # One original base effect chance draw, even at100%.
                context = runtime.replay_seeded_effect_checkpoint(identity, 'b', 'a', qualified_targets=['a'])
                self.assertEqual((runtime.units['a'].health, runtime.units['a'].protection),
                                 (expected_health, expected_shield))
                self.assertEqual(runtime.native_rng.seed, reference.seed)
                self.assertEqual([row['kind'] for row in runtime.trace if row.get('action') == 'native random draw'],
                                 ['chanceRoll'])
                self.assertFalse(any(row.get('event') in (33, 34) for row in runtime.trace))
                self.assertTrue(any(row.get('action') == 'native recovery effect' for row in runtime.trace))
                self.assertEqual(context[0]['a'], 1000 if identity == HEALTH else 100)

    def test_health_and_shield_do_not_consult_application_type_for_resistance(self):
        for identity in (HEALTH, SHIELD):
            for application in (2, 3):
                with self.subTest(effect=identity, application=application):
                    runtime = self.runtime()
                    effects = dict(runtime.data['effect'])
                    effects[identity] = dict(effects[identity], applyType=application)
                    runtime.data = dict(runtime.data, effect=effects)
                    runtime.replay_seeded_effect_checkpoint(identity, 'b', 'a', qualified_targets=['a'])
                    self.assertFalse(any(row.get('kind') == 'resistanceRoll' for row in runtime.trace))
                    self.assertGreater(runtime.units['a'].health if identity == HEALTH else runtime.units['a'].protection,
                                       1000 if identity == HEALTH else 50)

    def test_unknown_healing_modifier_remains_guarded_and_atomic(self):
        runtime = self.runtime()
        runtime.units['b'].effects.append(combat.Persistent('unknown-modifier', set(), kind=33))
        before = self.snapshot(runtime)
        with self.assertRaisesRegex(combat.UnsupportedCombat, 'recovery[- ]modifier'):
            runtime.replay_seeded_effect_checkpoint(HEALTH, 'b', 'a', qualified_targets=['a'])
        self.assertEqual(self.snapshot(runtime), before)

    def test_unknown_recovery_immunity_remains_guarded_and_atomic(self):
        for identity, tag in ((HEALTH, 'health_recovery'), (SHIELD, 'protection_recovery')):
            with self.subTest(effect=identity):
                runtime = self.runtime()
                runtime.units['a'].effects.append(combat.Persistent('unknown-immunity', set(), affected={tag}, kind=6))
                before = self.snapshot(runtime)
                with self.assertRaisesRegex(combat.UnsupportedCombat, 'recovery-immunity'):
                    runtime.replay_seeded_effect_checkpoint(identity, 'b', 'a', qualified_targets=['a'])
                self.assertEqual(self.snapshot(runtime), before)

    def test_actual_terentatek_cooldown_flags_are_admitted(self):
        data = combat.catalogue()
        for identity in ('specialability_terentatek02_coliseum_reduce_cooldown_after_use',
                         'recover_terentatek_special02_cooldown'):
            combat.validate_effect(data['effect'], identity)


if __name__ == '__main__':
    unittest.main()
