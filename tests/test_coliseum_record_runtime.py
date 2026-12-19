"""Actual callbacks create records; final pool/outcome data cannot supply them."""
from test_coliseum_upgrades import setUpModule
from copy import deepcopy
import unittest

import coliseum_records as records
import coliseum_settings as settings
import journey_record_translation as translation
import journey_combat as combat
import journey_results as results
import test_native_healing_runtime as fixture
import test_coliseum_damage_runtime as damage_fixture
from test_journey_combat import hit
from test_coliseum_settings import metadata


class RecordRuntime(unittest.TestCase):
    def attach(self, runtime):
        flags = settings.resolve_finish_settings(metadata(), {}).values
        runtime.native_recording = records.NativeRecorder(translation.VERSION, translation.VERSION,
            None, flags, 100, 103)
        return runtime

    def test_damage_uses_precallback_excess_and_records_after_receive_before_stat_observer(self):
        class Observe(combat.CombatRuntime):
            def _emit(self, event, recipient=None, *args, **kwargs):
                if event == 13:self.trace.append(dict(recordsAtReceive=len(self.native_recording.records)))
                return super()._emit(event, recipient, *args, **kwargs)
        owner = fixture.NativeHealingRuntimeTests()
        runtime = self.attach(owner.runtime(Observe))
        owner.damage_only(runtime)
        runtime.units['b'].health = 1000
        runtime.units['b'].death_required_for_encounter = True
        runtime.execute('a', 'health-steal-native-shape', -1, 'b', [hit(fixture.DAMAGE, 'b')])
        actual = next(row for row in records.records(runtime) if isinstance(row, translation.DamageRecord))
        self.assertEqual((actual.damage, actual.excess_damage, actual.timestamp), (1600, 600, 3))
        self.assertEqual((actual.source_unit_id, actual.target_unit_id), ('native-a', 'native-b'))
        self.assertEqual((actual.source_owner, actual.target_owner), (0, 1))
        self.assertTrue(actual.target_death_required_for_encounter)
        self.assertEqual(next(row['recordsAtReceive'] for row in runtime.trace if 'recordsAtReceive' in row), 0)
        self.assertEqual(runtime.battle_statistics.unit_stats['a'].damage_dealt, 1600)

    def test_recovery_records_requested_float_and_precallback_excess_not_actual_gain(self):
        owner = fixture.NativeHealingRuntimeTests()
        runtime = self.attach(owner.runtime(maximum=101.9, health=101))
        owner.fixture(runtime)
        runtime.execute('a', 'recovery-fixture')
        actual = next(row for row in records.records(runtime) if isinstance(row, translation.RecoveryRecord))
        self.assertEqual((actual.recovery_type, actual.amount, actual.excess_amount), (0, 50.5, 50.5))
        self.assertEqual(runtime.units['a'].health, 101)
        self.assertEqual(runtime.battle_statistics.unit_stats, {})

    def test_direct_unit_applyheal_and_health_steal_do_not_invent_recovery_module_records(self):
        owner = fixture.NativeHealingRuntimeTests()
        runtime = self.attach(owner.runtime())
        runtime.apply_native_heal('a', 'a', 100, 0, track_healing_stat=False, resolve_heal_triggers=True)
        self.assertFalse(any(isinstance(row, translation.RecoveryRecord) for row in records.records(runtime)))
        owner.damage_only(runtime);runtime.units['a'].stats['27'] = .25
        runtime.execute('a', 'health-steal-native-shape', -1, 'b', [hit(fixture.DAMAGE, 'b')])
        self.assertFalse(any(isinstance(row, translation.RecoveryRecord) for row in records.records(runtime)))

    def test_module_filter_consumes_index_before_actual_damage_record(self):
        owner = fixture.NativeHealingRuntimeTests()
        runtime = self.attach(owner.runtime());owner.damage_only(runtime)
        runtime.execute('a', 'health-steal-native-shape', -1, 'b', [hit(fixture.DAMAGE, 'b')])
        actual = records.records(runtime)
        self.assertEqual(len(actual), 1)
        self.assertEqual(actual[0].record_index, 1)
        self.assertEqual([row[0] for row in runtime.native_recording.invocations],
                         ['BattleEffectRecordDO', 'BattleDamageRecordDO'])

    def test_applied_call_precedes_persistent_tag_callbacks(self):
        class Observe(combat.CombatRuntime):
            def _emit(self, event, recipient=None, *args, **kwargs):
                if event == 50:
                    self.trace.append(dict(lastLogAtAppliedTag=self.native_recording.invocations[-1][0]))
                return super()._emit(event, recipient, *args, **kwargs)
        owner = fixture.NativeHealingRuntimeTests(); runtime = self.attach(owner.runtime(Observe))
        owner.fixture(runtime)
        runtime.data['effect']['native-shape-recovery'].update(type=8, param=['ATTACK_DAMAGE'],
            additiveAmountDecimal=10000, multiplierAmountDecimal=0,
            descriptiveTag=[dict(tag='counterfactual_attack_up')])
        runtime.execute('a', 'recovery-fixture')
        self.assertEqual(next(row['lastLogAtAppliedTag'] for row in runtime.trace
                              if 'lastLogAtAppliedTag' in row), 'BattleEffectAppliedRecordDO')
        self.assertEqual([row[0] for row in runtime.native_recording.invocations],
                         ['BattleEffectRecordDO', 'BattleEffectAppliedRecordDO'])

    def test_zero_damage_modifier_has_effect_call_but_no_applied_call_or_stacking_line(self):
        owner = damage_fixture.DamageRuntime(); runtime = self.attach(owner.fixture())
        definition = deepcopy(runtime.data['effect'][damage_fixture.INCOMING])
        definition.update(id='zero-context-record-fixture', param=['INCOMING'])
        runtime.data = dict(runtime.data, effect=dict(runtime.data['effect'], **{definition['id']: definition}))
        self.assertEqual(owner.apply(runtime, definition['id'], 'boss', 0), {'boss': 0})
        self.assertEqual([row[0] for row in runtime.native_recording.invocations], ['BattleEffectRecordDO'])
        self.assertEqual(runtime._distinct_line, 0)

    def test_late_failure_rolls_back_records_shared_index_and_gameplay(self):
        class Fail(combat.CombatRuntime):
            def _emit(self, event, recipient=None, *args, **kwargs):
                if event == 11:raise combat.UnsupportedCombat('late record rollback')
                return super()._emit(event, recipient, *args, **kwargs)
        owner = fixture.NativeHealingRuntimeTests()
        runtime = self.attach(owner.runtime(Fail));owner.damage_only(runtime)
        before = deepcopy((runtime.native_recording, runtime.units, runtime.battle_statistics, runtime.trace))
        with self.assertRaisesRegex(ValueError, 'late record rollback'):
            runtime.execute('a', 'health-steal-native-shape', -1, 'b', [hit(fixture.DAMAGE, 'b')])
        self.assertEqual((runtime.native_recording, runtime.units, runtime.battle_statistics, runtime.trace), before)


if __name__ == '__main__':unittest.main()
