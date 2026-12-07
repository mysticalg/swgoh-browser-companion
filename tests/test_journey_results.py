import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_results as results
from journey_damage import f32
from types import SimpleNamespace


class JourneyResultTests(unittest.TestCase):
    def unit(self, key, owner=0, categories=('all',)):
        return results.StatisticsUnit(key, 'native-' + key, owner, categories)

    def scalars(self):
        return results.ScalarStatistics(5, 5, 20, 3, 0, 1, 0, 2.5, 2, 4, 1, 50.5)

    def serialize(self, **changes):
        args = dict(effects={'THERMAL_DETONATOR': 4}, abilities={'basic': 2},
                    categories={'all': results.CategoryStatistics(10.9, 20.1, 5.5, 2, 1, 3, 5)},
                    scalars=self.scalars(), unit_turns={'native-a': 3},
                    category_turn_streaks={'rebel': 2}, category_streaks_before_enemy={},
                    ultimate_charges={})
        args.update(changes)
        return results.serialize_statistics(**args)

    def test_record_domain_then_subscriber_before_index_increment(self):
        controller = results.RecordController(100, 8); seen = []
        def domain(record):
            seen.append(('domain', controller.record_index, record))
        def subscriber(record):
            seen.append(('subscriber', controller.record_index, record))
            self.assertEqual(controller.local_records, [record])
        record = controller.encounter_ended('2:3', 'PLAYER_VICTORY', log_enabled=True,
            current_timestamp=lambda: 110, record_battle_record=domain, record_added=subscriber)
        self.assertEqual(record, results.EncounterEndedRecord('2:3', 'PLAYER_VICTORY', 10, 8))
        self.assertEqual([(row[0], row[1]) for row in seen], [('domain', 8), ('subscriber', 8)])
        self.assertEqual(controller.record_index, 9)

    def test_disabled_record_still_increments_index_without_clock_or_callbacks(self):
        controller = results.RecordController(100, (1 << 31) - 1)
        record = controller.encounter_ended('1', 'PLAYER_DEFEAT', log_enabled=False,
            current_timestamp=None, record_battle_record=None)
        self.assertIsNone(record); self.assertEqual(controller.local_records, [])
        self.assertEqual(controller.record_index, -(1 << 31))

    def test_relative_clock_signed_wrap_differs_from_adjusted_duration(self):
        self.assertEqual(results.duration_seconds(110, 100, 5, 2), 17)
        self.assertEqual(results.duration_seconds(90, 100, 0, 0), 0)
        controller = results.RecordController(100)
        record = controller.encounter_ended('1', 'PLAYER_DEFEAT', log_enabled=True,
            current_timestamp=lambda: 90, record_battle_record=lambda record: None)
        self.assertEqual(record.timestamp, -10)

    def test_native_outcome_mapping_uses_actual_status_override(self):
        self.assertEqual(results.native_outcome(2, 0), 0)
        self.assertEqual(results.native_outcome(2, 3), 1)
        self.assertEqual(results.native_outcome(3, 4), 3)
        self.assertEqual(results.native_outcome(2, 5), 2)
        self.assertEqual(results.native_outcome(1, 0), 2)

    def test_actual_damage_source_player_gate_and_attributed_statistics(self):
        player = self.unit('player'); enemy = self.unit('enemy', 1)
        stats = results.BattleStatistics()
        stats.damage_applied(enemy, player, 30, True)
        self.assertEqual(stats.unit_stats, {})
        stats.damage_applied(player, enemy, 10.25, True)
        stats.damage_applied(player, enemy, 5, False)
        self.assertEqual(list(stats.unit_stats), ['enemy', 'player'])
        self.assertEqual(stats.unit_stats['player'], results.UnitStatistics(15.25, 0, 0, 0, 0, 1))
        self.assertEqual(stats.unit_stats['enemy'].damage_received, 15.25)
        self.assertEqual(stats.most_damage_per_hit, 10.25)

    def test_real_heal_kill_death_and_player_turn_checkpoints(self):
        player = self.unit('player'); enemy = self.unit('enemy', 1)
        stats = results.BattleStatistics()
        stats.healing_applied(player, -10, 15.25)
        stats.healing_applied(enemy, 50, 50)
        stats.unit_killed(player); stats.unit_died(enemy)
        stats.unit_killed(enemy); stats.unit_died(player)
        stats.turn_started(enemy); stats.turn_started(player); stats.turn_started(player)
        self.assertEqual(stats.unit_stats['player'], results.UnitStatistics(0, 0, 15.25, 1, 0, 0))
        self.assertEqual(stats.unit_stats['enemy'].deaths, 1)
        self.assertEqual((stats.player_turn_count, stats.turn_counts), (2, {'native-player': 2}))
        self.assertEqual(stats.current_enemy_deaths_per_turn, 1)
        stats.finalize_enemy_deaths()
        self.assertEqual((stats.current_enemy_deaths_per_turn, stats.most_enemy_deaths_per_turn), (0, 1))

    def test_current_categories_and_original_squad_unit_counts_are_independent(self):
        units = {'a': self.unit('a', categories=('all', 'rebel')),
                 'b': self.unit('b', categories=('all',)), 'e': self.unit('e', 1)}
        stats = {'a': results.UnitStatistics(10, 0, 2, 1, 0, 1),
                 'e': results.UnitStatistics(0, 10, 0, 0, 1, 0)}
        categories = results.aggregate_categories(stats, units, [units['a'], units['b']])
        self.assertEqual(categories['all'], results.CategoryStatistics(10, 10, 2, 1, 1, 1, 2))
        self.assertEqual(categories['rebel'].unit_count, 1)
        self.assertEqual(list(categories), ['all', 'rebel'])

    def test_category_accumulation_uses_float32_and_signed_int32(self):
        units = {'a': self.unit('a'), 'b': self.unit('b')}
        stats = {'a': results.UnitStatistics(16777216, 0, 0, (1 << 31) - 1),
                 'b': results.UnitStatistics(1, 0, 0, 1)}
        row = results.aggregate_categories(stats, units, [])['all']
        self.assertEqual(row.damage_dealt, f32(16777216))
        self.assertEqual(row.kills, -(1 << 31))

    def test_protocol_statistics_preserve_real_attempts_and_category_zero_rows(self):
        proto = self.serialize()
        self.assertEqual(proto['effectStat'], [dict(effectDescriptiveTag='THERMAL_DETONATOR', executionCount=4)])
        self.assertEqual(proto['damageFromStat'], [dict(unitCategory='all', cumulativeDamageAmount=10)])
        self.assertEqual(proto['damageToStat'], [dict(unitCategory='all', cumulativeDamageAmount=20)])
        self.assertEqual(proto['playerCritCountStat'], [dict(unitCategory='all', critCount=3)])
        self.assertEqual(proto['unitStat'], [dict(unitCategory='all', unitCount=5)])
        self.assertEqual((proto['playerTurnMeterRemoval'], proto['playerMostDamagePerHit']), (3, 51))
        zero = self.serialize(categories={'unused': results.CategoryStatistics()})
        self.assertEqual(zero['killStat'], [dict(unitCategory='unused', killCount=0)])

    def test_incomplete_metrics_and_unimplemented_ultimate_tracking_cannot_serialize(self):
        for changes in (dict(missing_operations=('crit streak checkpoint',)),
                        dict(ultimate_charges={'unit': {100: 1}}), dict(scalars=None)):
            with self.assertRaises(results.UnsupportedResult):
                self.serialize(**changes)

    def test_signed_counter_overflow_is_not_replaced_with_requested_quest_goal(self):
        proto = self.serialize(effects={'THERMAL_DETONATOR': -(1 << 31)})
        self.assertEqual(proto['effectStat'][0]['executionCount'], -(1 << 31))
        self.assertNotIn('battleOutcome', proto); self.assertNotIn('submitResults', proto)

    def test_final_observation_retains_actual_damage_protection_and_carryover(self):
        unit = SimpleNamespace(id='a', health=33, protection=0, speed_fill=90,
            speed_overflow=100, fled=False, death_required_for_encounter=True,
            cooldowns={'special': 2})
        snapshots = results.capture_final_units([unit], {'a': 'native-a'},
            stat=lambda u, key: {1: 100.9, 28: 80.9}[key], unscathed=lambda u: False)
        self.assertEqual(snapshots[0].current_health, 33)
        self.assertEqual((snapshots[0].current_permanent_shield, snapshots[0].maximum_permanent_shield), (0, 80))
        self.assertEqual((snapshots[0].speed_fill, snapshots[0].speed_overflow), (90, 100))
        unit.health = 100; unit.cooldowns['special'] = 0
        self.assertEqual((snapshots[0].current_health, snapshots[0].cooldowns), (33, {'special': 2}))
        self.assertFalse(snapshots[0].unscathed)

    def test_final_observation_cannot_skip_pending_callbacks_or_guess_damage_latch(self):
        unit = SimpleNamespace(id='a', health=1, protection=0, speed_fill=0,
            speed_overflow=0, fled=False, death_required_for_encounter=True, cooldowns={})
        with self.assertRaises(results.UnsupportedResult):
            results.capture_final_units([unit], {'a': 'native-a'}, stat=lambda u, key: 100,
                unscathed=lambda u: True, pending_operations=('death-finished',))
        with self.assertRaises(results.UnsupportedResult):
            results.capture_final_units([unit], {'a': 'native-a'}, stat=lambda u, key: 100,
                unscathed=lambda u: None)


if __name__ == '__main__':
    unittest.main()
