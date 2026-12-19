"""Native BattleTranslator field projections needed by real Coliseum combat."""
import sys
import importlib
from copy import deepcopy
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
from test_coliseum_upgrades import setUpModule
import journey_record_translation as records
import journey_round_end_stage as rounds
from journey_final_state import invariant_single, invariant_percent
from journey_results import UnsupportedResult
from journey_wire import encode
from protocol import decode, first, text


class ColiseumRecordTranslationTests(unittest.TestCase):
    def translate(self, *rows, enabled=True):
        return records.translate_records(tuple(rows),
            logging_flags={flag: enabled for flag in records.FLAGS.values()}, version=records.VERSION)

    def test_damage_retains_precise_producer_amounts_and_excess(self):
        row = records.DamageRecord('source', 0, 'target', 1, 1234.5678, 31.25,
            True, object(), -3, 19, True, True)
        result, = self.translate(row)
        self.assertEqual(result, dict(recordType=3, timestamp=-3, recordIndex=19,
            sourceUnitId='source', targetUnitIds=('target',), damageAmount='1234.568',
            excessDamageAmount='31.25', isCrit=True))
        wire = decode(encode('BattleRecord', result))
        self.assertEqual(text(wire, 7), '1234.568')
        self.assertEqual(text(wire, 13), '31.25')
        self.assertEqual(first(wire, 10), 1)

    def test_destroy_omits_unsupported_owner_parent_and_crit_fields(self):
        result, = self.translate(records.DestroyRecord('attacker', 1, 'victim', 1000,
                                                      object(), 8, 27))
        self.assertEqual(result, dict(recordType=15, timestamp=8, recordIndex=27,
            sourceUnitId='attacker', targetUnitIds=('victim',), damageAmount='1000'))

    def test_recovery_keeps_native_enum_name_and_both_amounts(self):
        for kind, name in ((0, 'HEALTH'), (1, 'SPEED_FILL'), (3, 'SHIELD'),
                           (6, 'COUNT'), (7, '7'), (255, 'UNDEFINED')):
            with self.subTest(kind=kind):
                result, = self.translate(records.RecoveryRecord('healer', 0, 'ally', 0,
                    kind, -125.75, 300.125, None, 11, 30))
                self.assertEqual(result['recoveryType'], name)
                self.assertEqual(result['recoveryAmount'], '-125.75')
                self.assertEqual(result['excessRecoveryAmount'], '300.125')
                wire = decode(encode('BattleRecord', result))
                self.assertEqual(text(wire, 8), name)
                self.assertEqual(text(wire, 14), '300.125')

    def test_opening_targets_are_independent_and_nullable(self):
        for enemy, ally in ((None, None), ('enemy', None), (None, 'ally'), ('enemy', 'ally')):
            with self.subTest(enemy=enemy, ally=ally):
                result, = self.translate(records.OpeningMoveRecord('actor', 0, enemy,
                                                                  ally, 'basic', 5, 18))
                self.assertEqual(result['recordType'], 13)
                self.assertEqual(result.get('targetUnitIds'), None if enemy is None else (enemy,))
                self.assertEqual(result.get('allyUnitId'), ally)
                wire = decode(encode('BattleRecord', result))
                self.assertEqual(text(wire, 15), ally or '')

    def test_disabled_filter_does_not_read_unsupported_values(self):
        row = records.DamageRecord(None, None, None, None, None, None, None,
                                   None, None, None, None)
        self.assertEqual(self.translate(row, enabled=False), ())
        with self.assertRaises(UnsupportedResult):
            self.translate(row)

    def test_amount_format_has_no_health_percentage_clamp(self):
        for value, expected in ((12345.67, '12345.67'), (-125.75, '-125.75'),
                                (1e7, '1E+07'), (1e-5, '1E-05'),
                                (1234566.5, '1234567'), (-0.0, '0')):
            with self.subTest(value=value):
                self.assertEqual(invariant_single(value), expected)
        self.assertEqual(invariant_percent(12345), '100')
        self.assertEqual(invariant_percent(-125), '0')

    def test_enabled_malformed_values_do_not_become_zero_or_guessed_records(self):
        rows = (
            records.DamageRecord('a', 0, 'b', 1, float('nan'), 0, False, None, 0, 0, True),
            records.DamageRecord('a', 0, 'b', 1, 3, 0, 1, None, 0, 0, True),
            records.RecoveryRecord('a', 0, 'b', 1, 256, 3, 0, None, 0, 0),
            records.OpeningMoveRecord('a', 0, None, '', 'basic', 0, 0))
        for row in rows:
            with self.subTest(row=row), self.assertRaises(UnsupportedResult):
                self.translate(row)

    def test_retained_native_record_keeps_concrete_identity_after_idle_reload(self):
        row = records.DamageRecord('source', 0, 'target', 1, 123.5, 0, False, None, 5, 3, True)
        kind = records.DamageRecord
        importlib.reload(records)
        self.assertIs(records.DamageRecord, kind)
        result, = self.translate(row)
        self.assertEqual(result['damageAmount'], '123.5')

    def test_frozen_scalar_records_share_safely_but_unknown_parent_is_isolated(self):
        row = records.DamageRecord('source', 0, 'target', 1, 123.5, 0, False, None, 5, 3, True)
        self.assertIs(deepcopy(row), row)
        parent = {'actual-local-parent': [1]}
        nested = records.DestroyRecord('source', 0, 'target', 3, parent, 5, 4)
        clone = deepcopy(nested)
        clone.parent_record['actual-local-parent'].append(2)
        self.assertEqual(parent, {'actual-local-parent': [1]})

    def test_retained_round_and_condition_records_keep_exact_concrete_wire_types(self):
        row = rounds.RoundIncrementRecord('unit', 1, 12, 9, 7)
        condition = records.ConditionRecord(5, 8)
        kind = rounds.RoundIncrementRecord
        importlib.reload(rounds)
        importlib.reload(records)
        self.assertIs(rounds.RoundIncrementRecord, kind)
        result = self.translate(row, condition)
        self.assertEqual([item['recordType'] for item in result], [16, 2])
        self.assertEqual(result[0]['timestamp'], 7)


if __name__ == '__main__':
    unittest.main()
