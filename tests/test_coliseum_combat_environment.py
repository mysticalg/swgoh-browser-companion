"""Qualified actual-settings preflight before consuming a free attempt."""
from dataclasses import replace
import json
from pathlib import Path
import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch

from test_coliseum_upgrades import setUpModule
from test_coliseum_combat_plan import held, NOW, DATA
import coliseum_combat_plan as plans
import coliseum_combat_environment as environment
import coliseum_configuration as configuration
import coliseum_settings as settings
import journey_source_damage as damage

OBSERVED = json.loads((Path(__file__).parent / 'fixtures' / 'coliseum-current-combat-settings.json').read_text())


def actual():
    row = OBSERVED
    version = configuration.DATA_VERSION
    return dict(targeting=configuration.NativeConstants(version, row['playerTargeting'],
            row['playerWeightSet'], row['reduceRandomness']),
        source=damage.SourceDamageSettings(**row['sourceDamage']),
        combat_settings=settings.CombatSettings(version, row['metadataVersion'], row['combatSettings'],
                                                row['segmentedContentVersion']),
        finish=settings.FinishSettings(version, row['metadataVersion'], row['finishSettings'],
                                        row['segmentedContentVersion']), data=DATA)


class CombatEnvironmentTests(unittest.TestCase):
    def test_actual_native_pack_binds_era_delta_and_exact_review_window(self):
        planned = plans.plan(held(), NOW)
        result = environment.bind(planned, **actual())
        self.assertTrue(result.qualification['qualified'])
        self.assertFalse(result.qualification['combatReady'])
        self.assertTrue(result.runtime.is_era_battle)
        self.assertTrue(result.runtime.controller_deltas.era_enabled)
        self.assertFalse(result.runtime.controller_deltas.relic_enabled)
        self.assertIsNone(result.runtime.controller_deltas.relic_table)
        table = result.runtime.controller_deltas.era_table
        self.assertEqual(table.table_id, 'era-level-delta')
        self.assertEqual(table.segmented_content_version, OBSERVED['segmentedContentVersion'])
        self.assertTrue(table.values)
        self.assertEqual(result.window.review_time, planned['closesAt'])
        self.assertEqual(result.window.server_time, NOW)
        self.assertEqual(result.runtime.values['HealthRecoveryImmunityTag'], 'health_steal_recovery')
        self.assertTrue(result.finish.values['LogDamageRecordsToServer'])
        self.assertEqual(set(result.run_options()),
                         {'targeting_constants', 'settings', 'event_window', 'finish_settings', 'data'})

    def test_mixed_metadata_settings_cannot_preflight(self):
        arguments = actual()
        arguments['source'] = replace(arguments['source'], metadata_version='0.41.1:other')
        with self.assertRaisesRegex(environment.UnsupportedEnvironment, 'different metadata'):
            environment.bind(plans.plan(held(), NOW), **arguments)

    def test_unknown_content_segment_cannot_reuse_a_qualified_table(self):
        arguments = actual()
        source = arguments['source']
        arguments.update(source=replace(source, segmented_content_version='unqualified'),
            combat_settings=settings.CombatSettings(source.version, source.metadata_version,
                arguments['combat_settings'].values, 'unqualified'),
            finish=settings.FinishSettings(source.version, source.metadata_version,
                arguments['finish'].values, 'unqualified'))
        with self.assertRaisesRegex(ValueError, 'segment'):
            environment.bind(plans.plan(held(), NOW), **arguments)

    def test_unsupported_primitive_blocks_before_entry(self):
        arguments = actual()
        current = arguments['combat_settings']
        values = current.values
        values['UnitSpeedFillMax'] = 2000.0
        arguments['combat_settings'] = settings.CombatSettings(current.version, current.metadata_version,
                                                               values, current.segmented_content_version)
        with self.assertRaisesRegex(ValueError, 'UnitSpeedFillMax'):
            environment.bind(plans.plan(held(), NOW), **arguments)

    def test_missing_or_changed_actual_decimal_scale_blocks_before_entry(self):
        for name in ('DecimalScale', 'StatDecimalScale'):
            arguments = actual(); current = arguments['combat_settings']; values = current.values
            values[name] = 0
            arguments['combat_settings'] = settings.CombatSettings(current.version, current.metadata_version,
                values, current.segmented_content_version)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                environment.bind(plans.plan(held(), NOW), **arguments)

    def test_true_unique_stacking_line_blocks_before_entry(self):
        arguments = actual(); current = arguments['combat_settings']; values = current.values
        values['UseUniqueAbilityStackingLine'] = True
        arguments['combat_settings'] = settings.CombatSettings(current.version, current.metadata_version,
            values, current.segmented_content_version)
        with self.assertRaisesRegex(environment.UnsupportedEnvironment, 'stacking-line'):
            environment.bind(plans.plan(held(), NOW), **arguments)

    def test_changed_actual_ai_or_default_condition_priority_blocks_before_entry(self):
        for name in ('OpponentPveAbilityAINodeChance', 'OpponentColiseumAbilityAINodeChance',
                     'ConditionPriorityDefaultExpirationValue', 'ConditionPriorityDefaultTriggerValue'):
            arguments = actual(); current = arguments['combat_settings']; values = current.values
            values[name] += 1
            arguments['combat_settings'] = settings.CombatSettings(current.version, current.metadata_version,
                values, current.segmented_content_version)
            with self.subTest(name=name), self.assertRaisesRegex(environment.UnsupportedEnvironment, name):
                environment.bind(plans.plan(held(), NOW), **arguments)

    def test_near_review_cutoff_requires_real_timer_adapter(self):
        planned = plans.plan(held(), NOW)
        planned['eventWindow'] = dict(planned['eventWindow'], review_time=NOW + 899)
        with self.assertRaisesRegex(ValueError, 'near-event-end'):
            environment.bind(planned, **actual())

    def test_read_binds_all_four_settings_to_one_metadata_and_post_lookup_account(self):
        planned = plans.plan(held(), NOW)
        arguments = actual()
        session = SimpleNamespace(_initial=held())
        updated = held()
        selected = object()
        seen = []

        def metadata(account):
            self.assertIs(account, session)
            account._initial = updated
            return selected

        def resolve(label, result):
            def call(metadata, initial):
                self.assertIs(metadata, selected)
                self.assertIs(initial, updated)
                seen.append(label)
                return result
            return call

        with ExitStack() as stack:
            lookup = stack.enter_context(patch.object(settings, '_read_metadata', side_effect=metadata))
            actors = stack.enter_context(patch.object(environment.era_inputs, 'resolve',
                return_value=dict(nativeKnown=True, blockers=[])))
            for method, label, value in (
                ('resolve', 'targeting', arguments['targeting']),
                ('resolve_source_damage_settings', 'source', arguments['source']),
                ('resolve_combat_settings', 'combat', arguments['combat_settings']),
                ('resolve_finish_settings', 'finish', arguments['finish'])):
                stack.enter_context(patch.object(settings, method, side_effect=resolve(label, value)))
            result = environment.read(session, planned, data=DATA)
        lookup.assert_called_once_with(session)
        actors.assert_called_once_with(updated, planned['squad'], planned['server_time'], data=result.data,
            era_overcharge_enabled=True)
        self.assertEqual(seen, ['targeting', 'source', 'combat', 'finish'])
        self.assertTrue(result.qualification['qualified'])

    def test_actual_true_overcharge_flag_reaches_qualified_actor_preflight(self):
        from test_coliseum_current_data import held_boss
        initial, now = held_boss()
        planned = plans.plan(initial, now)
        arguments = actual(); current = arguments['combat_settings']; values = current.values
        values['EraOverchargeEnabled'] = True
        arguments['combat_settings'] = settings.CombatSettings(current.version, current.metadata_version,
            values, current.segmented_content_version)
        with ExitStack() as stack:
            stack.enter_context(patch.object(settings, '_read_metadata', return_value=object()))
            for method, value in (('resolve', arguments['targeting']),
                    ('resolve_source_damage_settings', arguments['source']),
                    ('resolve_combat_settings', arguments['combat_settings']),
                    ('resolve_finish_settings', arguments['finish'])):
                stack.enter_context(patch.object(settings, method, return_value=value))
            actors = stack.enter_context(patch.object(environment.era_inputs, 'resolve',
                return_value=dict(nativeKnown=False, blockers=['current Overcharge contribution unavailable'])))
            with self.assertRaisesRegex(environment.UnsupportedEnvironment, 'Overcharge contribution'):
                environment.read(SimpleNamespace(_initial=initial), planned, data=DATA)
        self.assertIs(actors.call_args.kwargs['era_overcharge_enabled'], True)
        self.assertEqual(actors.call_args.kwargs['data']['coliseumCurrentData']['metadataVersion'],
                         current.metadata_version)

    def test_entry_rebinding_rechecks_real_accepted_time_without_mutating_source_window(self):
        planned = plans.plan(held(), NOW)
        original = environment.bind(planned, **actual())
        later = original.at_time(NOW + 1)
        self.assertEqual(original.window.server_time, NOW)
        self.assertEqual(later.window.server_time, NOW + 1)
        self.assertEqual(later.qualification, original.qualification)
        self.assertIs(later.runtime, original.runtime)
        for timestamp, reason in ((NOW - 1, 'predates'),
                                  (original.window.review_time - 1, 'near-event-end'),
                                  (original.window.review_time, 'active event')):
            with self.subTest(timestamp=timestamp), self.assertRaisesRegex(ValueError, reason):
                original.at_time(timestamp)


if __name__ == '__main__':
    unittest.main()
