"""Final capture reads actual observers without admitting a battle result."""
from dataclasses import replace
import unittest

from test_coliseum_upgrades import setUpModule
import test_coliseum_combat_runtime as runtime_fixture
from test_coliseum_combat_plan import NOW
from test_coliseum_combat_environment import actual
from test_coliseum_runtime_inputs import native_battle
import coliseum_combat_capture as capture
import coliseum_combat_environment as environment
import coliseum_combat_plan as plans
import coliseum_combat_runtime as runner
import journey_runtime_state as states
import journey_statistics_capture as statistics
from protocol import decode, field, first


def prepared():
    initial, _ = runtime_fixture.fixture()
    planned = plans.plan(initial, NOW)
    if planned is None:
        raise AssertionError(plans.status(initial, NOW))
    context = environment.bind(planned, **actual())
    result = runner.prepare(native_battle(), planned['squad'], initial, NOW,
                            planned['mission'], **context.run_options())
    if not result['prepared']:
        raise AssertionError(result['blockers'])
    return initial, planned, context, result['runtime']


class ColiseumCaptures(unittest.TestCase):
    def test_initial_leaf_capture_preserves_all_controllers_and_signed_seed(self):
        initial, planned, context, runtime = prepared()
        providers = capture.providers(context, planned, initial)
        state = states.capture_runtime_state(runtime, **providers['capture_state_inputs'](runtime))
        self.assertEqual(len(state.players), 5)
        self.assertEqual(len(state.opponents), 2)
        self.assertEqual(state.battle_seed, -866683315)
        encoded = decode(state.proto(battle_type=11, won=False, pending_operations=()))
        self.assertEqual(first(decode(first(encoded, 4)), 1), 18446744072842868301)
        self.assertFalse(runtime.full_encounter_ready)

    def test_statistics_maximum_uses_entry_restriction_five_not_deployed_six(self):
        initial, planned, context, runtime = prepared()
        providers = capture.providers(context, planned, initial)
        inputs = providers['capture_statistics_inputs'](runtime)
        self.assertEqual(inputs.maximum_squad_size, 5)
        self.assertEqual(runtime.native_coliseum_configuration.max_deployed_squad_size, 6)
        self.assertEqual(inputs.duration_seconds, 0)
        value = statistics.capture_statistics(runtime, inputs)
        self.assertIsInstance(value, dict)
        runtime.native_coliseum_current_timestamp += 7
        self.assertEqual(providers['capture_statistics_inputs'](runtime).duration_seconds, 7)

    def test_metadata_is_the_actual_ordered_record_capture(self):
        initial, planned, context, runtime = prepared()
        providers = capture.providers(context, planned, initial)
        value = providers['capture_metadata'](runtime)
        self.assertEqual(value['star_override_count'], 0)
        self.assertEqual(value['rounds'], ())
        self.assertEqual(value['records'], tuple(runtime.native_recording.records))
        self.assertFalse(value['timed_out'])
        self.assertFalse(value['is_editor'])
        self.assertFalse(value['crash_recovery'])

    def test_changed_membership_or_settings_cannot_supply_capture(self):
        initial, planned, context, runtime = prepared()
        providers = capture.providers(context, planned, initial)
        runtime.native_coliseum_settings = replace(runtime.native_coliseum_settings,
                                                  metadata_version='different')
        with self.assertRaisesRegex(capture.UnsupportedCapture, 'settings'):
            providers['capture_state_inputs'](runtime)

    def test_saved_current_mission_stars_use_native_progress_translation(self):
        identifier = field(1, 'ERA') + field(2, 'COLISEUM') + field(3, 'DRYAX') + field(4, 4) + field(5, 'DIFF01')
        mission = dict(campaign='ERA', map='COLISEUM', node='DRYAX', difficulty=4, mission='DIFF01')
        for progress, stars in ((1, 0), (2, 0), (3, 0), (4, 0), (5, 1), (6, 2), (7, 3)):
            with self.subTest(progress=progress):
                self.assertEqual(capture._prior_stars({62: [field(1, identifier) + field(2, progress)]}, mission), stars)
        self.assertEqual(capture._prior_stars({62: [field(1, identifier)]}, mission), 0)
        self.assertEqual(capture._prior_stars({}, mission), 0)

    def test_completed_parent_or_other_tier_never_overrides_existing_mission(self):
        mission = dict(campaign='ERA', map='COLISEUM', node='DRYAX', difficulty=4, mission='DIFF01')
        parent = field(1, 'ERA') + field(2, 'COLISEUM') + field(3, 'DRYAX') + field(4, 4)
        current = parent + field(5, 'DIFF01')
        other = parent + field(5, 'DIFF02')
        statuses = [field(1, field(1, 'ERA')) + field(2, 7),
                    field(1, parent) + field(2, 7), field(1, other) + field(2, 7)]
        self.assertEqual(capture._prior_stars({62: statuses}, mission), 0)
        self.assertEqual(capture._prior_stars({62: statuses + [field(1, current) + field(2, 5)]}, mission), 1)

    def test_unknown_or_ambiguous_current_progress_and_unqualified_path_are_blocked(self):
        mission = dict(campaign='ERA', map='COLISEUM', node='DRYAX', difficulty=4, mission='DIFF01')
        identifier = field(1, 'ERA') + field(2, 'COLISEUM') + field(3, 'DRYAX') + field(4, 4) + field(5, 'DIFF01')
        for rows in ([field(1, identifier) + field(2, 8)],
                     [field(1, identifier) + field(2, 5) + field(2, 6)],
                     [field(1, identifier) + field(2, 5)] * 2,
                     [field(1, identifier + field(5, 'DIFF02')) + field(2, 5)]):
            with self.subTest(rows=rows), self.assertRaises(capture.UnsupportedCapture):
                capture._prior_stars({62: rows}, mission)
        with self.assertRaisesRegex(capture.UnsupportedCapture, 'qualified'):
            capture._prior_stars({}, dict(mission, node='ANOTHER_BOSS'))

    def test_provider_retains_current_mission_stars_for_repeat_attempt(self):
        initial, planned, context, runtime = prepared()
        identifier = field(1, 'ERA') + field(2, 'COLISEUM') + field(3, 'DRYAX') + field(4, 4) + field(5, planned['mission']['mission'])
        initial[62] = [field(1, identifier) + field(2, 7)]
        providers = capture.providers(context, planned, initial)
        self.assertEqual(providers['capture_metadata'](runtime)['star_override_count'], 3)


if __name__ == '__main__':
    unittest.main()
