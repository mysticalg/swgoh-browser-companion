"""Native record filtering, timestamps, disabled-call indices and rollback."""
from test_coliseum_upgrades import setUpModule
from copy import deepcopy
import importlib
from types import SimpleNamespace
import unittest

import coliseum_records as records
import coliseum_settings as settings
import journey_record_translation as translation
from test_coliseum_settings import metadata, entry


class NativeRecords(unittest.TestCase):
    def recorder(self):
        flags = settings.resolve_finish_settings(metadata(), {}).values
        return records.NativeRecorder(translation.VERSION, translation.VERSION, None, flags, 100, 103)

    def test_disabled_calls_increment_shared_index_without_inspecting_missing_fields(self):
        value = self.recorder()
        self.assertIsNone(value.invoke('BattleConditionRecordDO'))
        self.assertIsNone(value.invoke('BattleEffectRecordDO'))
        result = value.invoke('BattleDamageRecordDO', lambda timestamp, index: translation.DamageRecord(
            'actor', 0, 'victim', 1, 12.5, 2.5, False, None, timestamp, index, True))
        self.assertEqual((result.timestamp, result.record_index), (3, 2))
        self.assertEqual(value.record_index, 3)
        self.assertEqual(len(value.records), 1)
        self.assertIs(value.records[0], result)

    def test_enabled_missing_producer_fails_without_consuming_index(self):
        value = self.recorder()
        with self.assertRaisesRegex(ValueError, 'producer is not connected'):
            value.invoke('BattleRecoveryRecordDO')
        self.assertEqual((value.record_index, value.records, value.invocations), (0, [], []))

    def test_explicit_account_disabled_damage_does_not_demand_fake_damage_object(self):
        native = settings.resolve_finish_settings(metadata(), {4: [entry('log-damage-records-to-server', 'false')]})
        value = records.NativeRecorder(native.version, native.metadata_version, None, native.values, 20, 20)
        self.assertIsNone(value.invoke('BattleDamageRecordDO'))
        self.assertEqual(value.record_index, 1)

    def test_record_type_substitution_and_unknown_types_remain_guarded(self):
        value = self.recorder()
        with self.assertRaisesRegex(ValueError, 'another native concrete type'):
            value.invoke('BattleDamageRecordDO', lambda timestamp, index: translation.ConditionRecord(timestamp, index))
        with self.assertRaises(ValueError):value.invoke('UnknownRecordDO')
        self.assertEqual(value.record_index, 0)

    def test_native_index_wrap_and_signed_relative_seconds_are_preserved(self):
        value = self.recorder(); value.record_index = (1 << 31) - 1
        value.current_timestamp = 99
        value.invoke('BattleConditionRecordDO')
        self.assertEqual(value.record_index, -(1 << 31))
        self.assertEqual(value.invocations[0][2], -1)

    def test_retained_recorder_identity_survives_idle_reload_and_transaction_copy(self):
        value = self.recorder(); cls = records.NativeRecorder
        value.invoke('BattleConditionRecordDO')
        copy = deepcopy(value)
        copy.invoke('BattleEffectRecordDO')
        self.assertEqual((value.record_index, copy.record_index), (1, 2))
        importlib.reload(records)
        self.assertIs(records.NativeRecorder, cls)
        self.assertIsInstance(value, records.NativeRecorder)
        value.validate()

    def test_configuration_requires_explicit_fresh_real_domain_listener_set(self):
        native = settings.resolve_finish_settings(metadata(), {})
        def runtime(**fields):
            return SimpleNamespace(native_input_connected=True, native_input_battle_type=11,
                trace=[], opening_applied=set(), **fields)
        for domain, listeners in ((None, ()), ('BattleDomainSimulationController', ()),
                                  ('BattleDomainController', None), ('BattleDomainController', ('observer',))):
            value = runtime(native_coliseum_domain_type=domain,
                native_coliseum_domain_record_subscribers=listeners)
            with self.subTest(domain=domain, listeners=listeners), self.assertRaisesRegex(ValueError, 'real native domain'):
                records.configure_native_recording(value, native, start_timestamp=10, current_timestamp=10)
            self.assertFalse(hasattr(value, 'native_recording'))
        value = runtime(native_coliseum_domain_type='BattleDomainController',
            native_coliseum_domain_record_subscribers=())
        recorder = records.configure_native_recording(value, native, start_timestamp=10, current_timestamp=10)
        self.assertIs(value.native_recording, recorder)

    def test_copy_shares_only_scalar_tuple_history_and_keeps_mutable_owners_independent(self):
        value = self.recorder(); value.invoke('BattleConditionRecordDO')
        cloned = deepcopy(value)
        self.assertIsNot(cloned.invocations, value.invocations)
        self.assertIs(cloned.invocations[0], value.invocations[0])
        self.assertIsNot(cloned.records, value.records)
        self.assertIsNot(cloned.logging_flags, value.logging_flags)
        cloned.invoke('BattleEffectRecordDO')
        self.assertEqual((len(value.invocations), len(cloned.invocations)), (1, 2))
        cloned.logging_flags['LogDamageRecordsToServer'] = False
        self.assertTrue(value.logging_flags['LogDamageRecordsToServer'])
        value.invocations.append(('BattleConditionRecordDO', [1], 3, False))
        cloned = deepcopy(value)
        self.assertIsNot(cloned.invocations[-1], value.invocations[-1])
        self.assertIsNot(cloned.invocations[-1][1], value.invocations[-1][1])
        cloned.invocations[-1][1].append(2)
        self.assertEqual(value.invocations[-1][1], [1])
        with self.assertRaisesRegex(ValueError, 'invocation is invalid'):cloned.validate()


if __name__ == '__main__':unittest.main()
