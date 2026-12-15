"""Native record filters preserve actual enabled logging and shared cache."""
from test_coliseum_upgrades import setUpModule
from copy import deepcopy
import importlib
import unittest
from unittest.mock import patch

import coliseum_settings as settings
from test_coliseum_settings import metadata, entry, Session, VERSION


class FinishSettings(unittest.TestCase):
    def test_packed_constructor_store_defaults_include_enabled_server_records(self):
        actual = settings.resolve_finish_settings(metadata(), {}).values
        enabled = {key for key, value in actual.items() if value}
        self.assertEqual(len(actual), 19)
        self.assertEqual(enabled, {'LogDamageRecordsToServer', 'LogDestroyRecordsToServer',
            'LogOpeningMoveRecordsToServer', 'LogSelectReinforcementRecordsToServer',
            'LogSummonRecordsToServer', 'LogPlayerAutoToggleRecordsToServer',
            'LogPlayerManualAbilityRecordsToServer', 'LogPlayerManualSelectRecordsToServer',
            'LogRecoveryRecordsToServer'})
        self.assertTrue(all(type(value) is bool for value in actual.values()))

    def test_global_filters_then_account_filters_preserve_actual_provenance(self):
        source = metadata(entry('log-damage-records-to-server', 'false'),
                          entry('LogDestroyRecordsToServer', 'false'),
                          entry('log-condition-records-to-server', 'true'))
        source[23] = [b'actual_segment']
        result = settings.resolve_finish_settings(source,
            {4: [entry('log-damage-records-to-server', 'true')]})
        self.assertTrue(result.values['LogDamageRecordsToServer'])
        self.assertFalse(result.values['LogDestroyRecordsToServer'])
        self.assertTrue(result.values['LogConditionRecordsToServer'])
        self.assertEqual((result.version, result.metadata_version, result.segmented_content_version),
                         (VERSION, VERSION, 'actual_segment'))

    def test_finish_and_all_existing_readers_share_one_consolidated_rpc(self):
        session = Session(metadata(entry('log-damage-records-to-server', 'false'),
            entry('unit-speed-fill-max', '1000'), entry('reduce-coliseum-random', 'true')))
        with patch.object(settings.time, 'monotonic', return_value=100):
            settings.read(session); settings.read_source_damage_settings(session)
            settings.read_combat_settings(session)
            first = settings.read_finish_settings(session)
            session._initial = {4: [entry('log-damage-records-to-server', 'true')]}
            second = settings.read_finish_settings(session)
        self.assertFalse(first.values['LogDamageRecordsToServer'])
        self.assertTrue(second.values['LogDamageRecordsToServer'])
        self.assertEqual(len(session.calls), 1)

    def test_unresolved_or_malformed_filter_cannot_disable_required_native_records(self):
        for raw in ('0', '1', 'no', ''):
            source = metadata(entry('log-damage-records-to-server', raw))
            settings.resolve(source, {}); settings.resolve_combat_settings(source, {})
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                settings.resolve_finish_settings(source, {})
        with self.assertRaises(ValueError):settings.resolve_finish_settings({}, {})

    def test_retained_filters_are_stable_and_immutable_across_idle_reload(self):
        retained = settings.resolve_finish_settings(metadata(), {})
        cls = settings.FinishSettings
        values = retained.values; values['LogDamageRecordsToServer'] = False
        self.assertTrue(retained.values['LogDamageRecordsToServer'])
        importlib.reload(settings)
        self.assertIs(settings.FinishSettings, cls)
        self.assertIsInstance(retained, settings.FinishSettings)
        self.assertEqual(deepcopy(retained), retained)
        self.assertEqual(settings.resolve_finish_settings(metadata(), {}), retained)


if __name__ == '__main__':unittest.main()
