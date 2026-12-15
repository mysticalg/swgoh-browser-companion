"""Actual pre-critical source factors are connected without legacy guesses."""
from test_coliseum_upgrades import setUpModule
from copy import deepcopy
from dataclasses import replace
import importlib
import unittest

import journey_combat as combat
import journey_source_damage as source
from journey_damage import f32
from test_journey_combat import unit, allow, hit
from test_journey_source_damage import settings, table, OFF


BASIC = 'basicability_zaalbar'
DAMAGE = 'basicability_zaalbar_damage_u06'


class SourceRuntime(unittest.TestCase):
    def fixture(self, *, connected=False):
        left, right = unit('actor'), unit('boss', 'opponent')
        for actor, era in ((left, 15), (right, 10)):
            actor.native_era_level = era; actor.native_relic_tier = 1
        allow(left, BASIC, 5)
        runtime = combat.CombatRuntime([left, right])
        runtime.native_input_connected = connected
        runtime.native_input_battle_type = 11 if connected else None
        return runtime

    def attack(self, runtime):
        runtime.execute('actor', BASIC, 5, 'boss', [hit(DAMAGE, 'boss')])
        return next(row['damage'] for row in reversed(runtime.trace) if row.get('action') == 'damage')

    def test_legacy_component_path_remains_unchanged_without_source_profile(self):
        baseline = self.attack(self.fixture())
        runtime = self.fixture(); runtime.configure_native_source_damage(settings(), OFF, is_era_battle=False)
        self.assertEqual(self.attack(runtime), baseline)

    def test_connected_coliseum_refuses_unconfigured_source_damage_atomically(self):
        runtime = self.fixture(connected=True)
        before = deepcopy((runtime.units, runtime.trace, runtime.criteria))
        with self.assertRaisesRegex(combat.UnsupportedCombat, 'source settings'):
            self.attack(runtime)
        self.assertEqual((runtime.units, runtime.trace, runtime.criteria), before)

    def test_configured_era_source_factor_applies_before_context_critical_and_mitigation(self):
        baseline = self.attack(self.fixture())
        runtime = self.fixture(connected=True)
        runtime.configure_native_source_damage(settings(per_era_level_delta=.1), OFF, is_era_battle=True)
        self.assertEqual(self.attack(runtime), f32(baseline * 1.5))
        source_row = next(i for i, row in enumerate(runtime.trace) if row.get('action') == 'native source damage calculated')
        damage_row = next(i for i, row in enumerate(runtime.trace) if row.get('action') == 'damage')
        self.assertLess(source_row, damage_row)
        self.assertTrue(runtime.trace[source_row]['isEraUnit'])
        self.assertFalse(runtime.full_encounter_ready)

    def test_ordinary_level_scaling_uses_current_unit_levels(self):
        baseline = self.attack(self.fixture())
        runtime = self.fixture(); runtime.units['actor'].level = 55
        runtime.configure_native_source_damage(settings(per_level_delta=.1), OFF, is_era_battle=False)
        self.assertEqual(self.attack(runtime), f32(baseline * 1.5))

    def test_actual_table_source_and_missing_era_input_rollback(self):
        baseline = self.attack(self.fixture())
        runtime = self.fixture(connected=True)
        controller = source.ControllerDeltas(False, None, True, table({5: .25}))
        runtime.configure_native_source_damage(settings(era_level_delta_table_enabled=True), controller, is_era_battle=True)
        self.assertEqual(self.attack(runtime), f32(baseline * 1.25))
        runtime = self.fixture(connected=True)
        runtime.configure_native_source_damage(settings(era_level_delta_table_enabled=True), controller, is_era_battle=True)
        runtime.units['actor'].native_era_level = None
        before = deepcopy((runtime.units, runtime.trace, runtime.criteria))
        with self.assertRaises(combat.UnsupportedCombat):
            self.attack(runtime)
        self.assertEqual((runtime.units, runtime.trace, runtime.criteria), before)

    def test_cached_initialization_flags_and_global_era_flag_are_required(self):
        runtime = self.fixture()
        for flag, controller in ((None, OFF), (True, source.ControllerDeltas(True, None, False, None)),
                                 (False, source.ControllerDeltas(False, None, True, None))):
            with self.subTest(flag=flag), self.assertRaises(combat.UnsupportedCombat):
                runtime.configure_native_source_damage(settings(), controller, is_era_battle=flag)
            self.assertIsNone(runtime.native_source_damage_settings)
        # Source-proven native initialization disables C0 in Era battles even
        # when the actual global RelicLevelDeltaEnabled setting is true.
        runtime.configure_native_source_damage(settings(relic_level_delta_enabled=True), OFF, is_era_battle=True)

    def test_retained_source_records_keep_concrete_identity_across_idle_reload(self):
        config = settings(per_era_level_delta=.1); controller = OFF
        inputs = source.UnitInputs(True, 50, 15, 1, 0)
        original_types = tuple(type(value) for value in (config, controller, inputs, table({5: .25})))
        importlib.reload(source)
        self.assertEqual(original_types, (source.SourceDamageSettings, source.ControllerDeltas, source.UnitInputs, source.DeltaTable))
        runtime = self.fixture(connected=True)
        runtime.configure_native_source_damage(config, controller, is_era_battle=True)
        self.assertGreater(self.attack(runtime), 0)


if __name__ == '__main__':
    unittest.main()
