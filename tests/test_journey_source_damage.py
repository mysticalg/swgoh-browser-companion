"""Native ProcessSourceDamage branches, table searches and float32 order."""
from test_coliseum_upgrades import setUpModule
from dataclasses import replace
import unittest

import journey_source_damage as source
from journey_damage import f32


def settings(**changes):
    baseline = source.SourceDamageSettings(source.VERSION, source.VERSION,
        1, 0, 0, 1, 0, 0, False, 'era-level-delta', False, 'relic-level-delta')
    return replace(baseline, **changes)


def actor(*, era=False, level=50, era_level=0, relic=0, owner=0):
    return source.UnitInputs(era, level, era_level, relic, owner)


def table(values, *, era=True, version=source.VERSION, segment=None):
    return source.DeltaTable('era-level-delta' if era else 'relic-level-delta', version, values, segment)


OFF = source.ControllerDeltas(False, None, False, None)


class SourceDamage(unittest.TestCase):
    def calculate(self, left=None, right=None, config=None, controller=OFF, **inputs):
        return source.process_source_damage(inputs.get('stat', 1000), inputs.get('multiplier', 1),
            inputs.get('additive', 0), has_source_stat=inputs.get('has_stat', True),
            attacker=left or actor(), target=right or actor(owner=1), settings=config or settings(),
            controller_deltas=controller)

    def test_ordinary_source_applies_level_then_relic_modifier_to_stat_scaled_base(self):
        config = settings(per_level_delta=.1, level_delta_max=.4, relic_level_delta_enabled=True)
        controller = source.ControllerDeltas(True, table({4: .25}, era=False), False, None)
        value = self.calculate(actor(level=85, relic=6), actor(level=80, relic=2, owner=1), config, controller,
                               multiplier=2, additive=7)
        self.assertEqual(value, f32(f32(f32(f32(1000 * 2) + 7) * f32(1.4)) * f32(1.25)))
        self.assertGreater(value, 3000)

    def test_era_zero_in_era_battle_uses_era_branch_and_never_ordinary_levels_or_relics(self):
        config = settings(per_level_delta=1, per_era_level_delta=.1, era_level_delta_min=-.5)
        left = actor(era=True, level=None, era_level=0, relic=None, owner=None)
        right = actor(era=True, level=None, era_level=3, relic=None, owner=None)
        self.assertEqual(self.calculate(left, right, config, None), 700)

    def test_ordinary_era_zero_flag_does_not_select_era_scaling(self):
        config = settings(per_level_delta=.1, per_era_level_delta=1)
        self.assertEqual(self.calculate(actor(level=51), actor(level=50, owner=1), config), 1100)

    def test_era_table_search_uses_exact_delta_then_nearest_key_toward_zero(self):
        config = settings(era_level_delta_table_enabled=True)
        rows = {8: .5, 6: .25, 1: .125, -8: -.5, -6: -.25, 0: 99}
        controller = source.ControllerDeltas(False, None, True, table(rows))
        for delta, expected in ((8, 1500), (7, 1250), (-7, 750), (0, 1000)):
            with self.subTest(delta=delta):
                self.assertEqual(self.calculate(actor(era=True, era_level=20 + delta),
                    actor(era=True, era_level=20, owner=1), config, controller), expected)

    def test_table_key_zero_is_never_used_and_missing_sign_returns_zero_modifier(self):
        config = settings(era_level_delta_table_enabled=True)
        controller = source.ControllerDeltas(False, None, True, table({0: 99, 2: .25}))
        self.assertEqual(self.calculate(actor(era=True, era_level=5), actor(era=True, era_level=10, owner=1), config, controller), 1000)
        self.assertEqual(self.calculate(actor(era=True, era_level=11), actor(era=True, era_level=10, owner=1), config, controller), 1000)

    def test_locked_relic_and_native_relic_zero_are_both_zero_for_delta(self):
        config = settings(relic_level_delta_enabled=True)
        controller = source.ControllerDeltas(True, table({0: 99, -1: -.25}, era=False), False, None)
        self.assertEqual(self.calculate(actor(relic=0), actor(relic=1, owner=1), config, controller), 1000)
        self.assertEqual(self.calculate(actor(relic=0), actor(relic=2, owner=1), config, controller), 750)

    def test_controller_flags_are_separate_and_disabled_or_same_owner_does_not_read_table(self):
        config = settings(era_level_delta_table_enabled=True)
        left = actor(era=True, level=None, era_level=None, owner=None)
        right = actor(era=True, level=None, era_level=None, owner=None)
        self.assertEqual(self.calculate(left, right, config, OFF), 1000)
        left = replace(left, owner=0); right = replace(right, owner=0)
        controller = source.ControllerDeltas(False, None, True, None)
        self.assertEqual(self.calculate(left, right, config, controller), 1000)

    def test_unknown_enabled_table_or_content_version_is_not_a_zero_modifier(self):
        config = settings(era_level_delta_table_enabled=True)
        left, right = actor(era=True, era_level=15), actor(era=True, era_level=10, owner=1)
        for data in (None, table({5: .5}, version='different'), table({5: .5}, segment='different')):
            with self.subTest(table=data), self.assertRaises(source.UnsupportedSourceDamage):
                self.calculate(left, right, config, source.ControllerDeltas(False, None, True, data))

    def test_verified_effect_stat_byte_zero_ignores_additive_but_not_unknown_branch_inputs(self):
        self.assertEqual(self.calculate(stat=None, multiplier=None, additive=5000, has_stat=False), 0)
        with self.assertRaises(source.UnsupportedSourceDamage):
            self.calculate(stat=None, has_stat=True)
        with self.assertRaises(source.UnsupportedSourceDamage):
            self.calculate(actor(era=None), stat=None, has_stat=False)

    def test_missing_settings_levels_controller_flags_and_nonfinite_inputs_fail(self):
        with self.assertRaises(source.UnsupportedSourceDamage):
            self.calculate(actor(level=None))
        with self.assertRaises(source.UnsupportedSourceDamage):
            self.calculate(controller=None)
        with self.assertRaises(source.UnsupportedSourceDamage):
            self.calculate(controller=source.ControllerDeltas(None, None, False, None))
        for config in (settings(per_level_delta=float('nan')), settings(level_delta_min=2),
                       settings(era_level_delta_table_enabled=None), settings(version='unknown')):
            with self.subTest(config=config), self.assertRaises(source.UnsupportedSourceDamage):
                self.calculate(config=config)

    def test_large_signed_era_delta_uses_equivalent_bounded_lookup(self):
        config = settings(era_level_delta_table_enabled=True)
        controller = source.ControllerDeltas(False, None, True, table({-1: -.25, 0: 99}))
        self.assertEqual(self.calculate(actor(era=True, era_level=(1 << 31) - 1),
            actor(era=True, era_level=-1, owner=1), config, controller), 750)


if __name__ == '__main__':
    unittest.main()
