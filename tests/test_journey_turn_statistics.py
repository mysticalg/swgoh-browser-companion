import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_results as results
import journey_turn_statistics as tracking


def unit(key, owner=0, categories=()):
    return results.StatisticsUnit(key, 'native-' + key, owner, categories)


class TrackingStateTests(unittest.TestCase):
    def test_consecutive_player_category_streaks_require_every_intervening_player(self):
        state = tracking.TrackingState()
        rebel = unit('rebel', categories=('rebel', 'attacker'))
        support = unit('support', categories=('rebel', 'support'))
        other = unit('other', categories=('droid',))
        state.turn_started(rebel); state.turn_started(support)
        self.assertEqual(state.current_category_turn_streaks, {'rebel': 2, 'support': 1})
        self.assertEqual(state.best_category_turn_streaks, {'rebel': 2, 'attacker': 1, 'support': 1})
        state.turn_started(other); state.turn_started(rebel)
        self.assertEqual(state.current_category_turn_streaks, {'rebel': 1, 'attacker': 1})
        self.assertEqual(state.best_category_turn_streaks['rebel'], 2)

    def test_first_enemy_turn_snapshots_best_only_once(self):
        state = tracking.TrackingState(); rebel = unit('r', categories=('rebel',))
        enemy = unit('e', 1, ('enemy',))
        state.turn_started(rebel); state.turn_started(enemy)
        self.assertEqual(state.best_category_streaks_before_enemy_turn, {'rebel': 1})
        self.assertEqual(state.current_category_turn_streaks, {})
        state.turn_started(rebel); state.turn_started(rebel); state.turn_started(enemy)
        self.assertEqual(state.best_category_turn_streaks['rebel'], 2)
        self.assertEqual(state.best_category_streaks_before_enemy_turn, {'rebel': 1})

    def test_death_batch_is_finalized_at_next_turn_including_enemy_turn(self):
        state = tracking.TrackingState()
        state.opponent_unit_died(); state.opponent_unit_died()
        state.turn_started(unit('enemy', 1))
        self.assertEqual((state.most_enemy_deaths_per_turn, state.current_enemy_deaths_per_turn), (2, 0))
        state.opponent_unit_died(); state.finalize_stats()
        self.assertEqual((state.most_enemy_deaths_per_turn, state.current_enemy_deaths_per_turn), (2, 0))

    def test_critical_batch_updates_best_before_partial_aoe_resets_current(self):
        state = tracking.TrackingState(); enemy = unit('enemy', 1)
        state.player_dealt_critical_hits(2, (enemy, enemy))
        state.player_dealt_critical_hits(1, (enemy, enemy))
        self.assertEqual(state.longest_player_crit_streak, 3)
        self.assertEqual(state.current_player_crit_streak, 0)

    def test_allied_targets_do_not_break_critical_streak(self):
        state = tracking.TrackingState(); enemy = unit('enemy', 1)
        state.player_dealt_critical_hits(1, (unit('ally'), enemy))
        state.player_dealt_critical_hits(0, (unit('ally'),))
        self.assertEqual(state.current_player_crit_streak, 1)
        state.player_dealt_critical_hits(0, (enemy,))
        self.assertEqual(state.current_player_crit_streak, 0)

    def test_turn_started_and_finalize_do_not_reset_critical_streak(self):
        state = tracking.TrackingState(); enemy = unit('enemy', 1)
        state.player_dealt_critical_hits(1, (enemy,))
        state.turn_started(enemy); state.finalize_stats()
        self.assertEqual((state.current_player_crit_streak, state.longest_player_crit_streak), (1, 1))

    def test_critical_tracking_requires_both_player_turn_and_player_attacker(self):
        state = tracking.TrackingState(); player = unit('p'); enemy = unit('e', 1)
        self.assertFalse(state.damage_effect_completed(None, player, 1, (enemy,)))
        self.assertFalse(state.damage_effect_completed(enemy, player, 1, (enemy,)))
        self.assertFalse(state.damage_effect_completed(player, enemy, 1, (player,)))
        self.assertTrue(state.damage_effect_completed(player, player, 1, (enemy,)))
        self.assertEqual((state.current_player_crit_streak, state.longest_player_crit_streak), (1, 1))

    def test_empty_player_categories_clear_current_without_erasing_best(self):
        state = tracking.TrackingState(); state.turn_started(unit('a', categories=('rebel',)))
        state.turn_started(unit('b'))
        self.assertEqual(state.current_category_turn_streaks, {})
        self.assertEqual(state.best_category_turn_streaks, {'rebel': 1})

    def test_category_dictionary_order_is_real_first_insertion_order(self):
        state = tracking.TrackingState(); state.turn_started(unit('a', categories=('z', 'a')))
        state.turn_started(unit('b', categories=('a', 'z', 'new')))
        self.assertEqual(list(state.current_category_turn_streaks), ['z', 'a', 'new'])
        self.assertEqual(list(state.best_category_turn_streaks), ['z', 'a', 'new'])

    def test_native_int32_overflow_does_not_create_large_positive_counts(self):
        state = tracking.TrackingState(current_enemy_deaths_per_turn=(1 << 31) - 1,
            current_player_crit_streak=(1 << 31) - 1,
            current_category_turn_streaks={'rebel': (1 << 31) - 1})
        state.opponent_unit_died(); state.player_dealt_critical_hits(1, ())
        state.turn_started(unit('r', categories=('rebel',)))
        self.assertEqual(state.most_enemy_deaths_per_turn, 0)
        self.assertEqual(state.current_player_crit_streak, -(1 << 31))
        self.assertEqual(state.current_category_turn_streaks['rebel'], -(1 << 31))

    def test_invented_categories_and_non_native_targets_are_rejected(self):
        state = tracking.TrackingState()
        with self.assertRaises(results.UnsupportedResult):
            state.turn_started(unit('a', categories={'rebel'}))
        with self.assertRaises(results.UnsupportedResult):
            state.player_dealt_critical_hits(1, ['enemy'])
        with self.assertRaises(results.UnsupportedResult):
            state.player_dealt_critical_hits(1, (None,))


class MoveStatisticsTests(unittest.TestCase):
    def test_only_explicit_executed_leaf_calls_increment(self):
        stats = tracking.MoveStatistics()
        stats.performed_special_ability(); stats.moved_out_of_turn(); stats.evasion_successful()
        self.assertEqual((stats.special_abilities, stats.out_of_turn_moves, stats.successful_evasions), (1, 1, 1))

    def test_integer_counter_wraps_like_native(self):
        stats = tracking.MoveStatistics(special_abilities=(1 << 31) - 1)
        stats.performed_special_ability()
        self.assertEqual(stats.special_abilities, -(1 << 31))

    def test_special_count_compares_definition_ids_at_admitted_move_boundary(self):
        stats = tracking.MoveStatistics(); player = unit('p'); enemy = unit('e', 1)
        stats.admitted_move(player, 'basic', 'basic')
        stats.admitted_move(enemy, 'special', 'basic')
        self.assertEqual(stats.special_abilities, 0)
        stats.admitted_move(player, 'granted-nonbasic', 'basic')
        self.assertEqual(stats.special_abilities, 1)

    def test_bonus_count_follows_initial_health_paralysis_and_flee_gates(self):
        stats = tracking.MoveStatistics(); player = unit('p'); enemy = unit('e', 1)
        for change in (dict(current_health=0), dict(paralyzed=True), dict(fled=True)):
            args = dict(current_health=1, paralyzed=False, fled=False); args.update(change)
            self.assertFalse(stats.admitted_bonus_move(player, **args))
        self.assertEqual(stats.out_of_turn_moves, 0)
        self.assertTrue(stats.admitted_bonus_move(enemy, current_health=1, paralyzed=False, fled=False))
        self.assertEqual(stats.out_of_turn_moves, 0)
        self.assertTrue(stats.admitted_bonus_move(player, current_health=1, paralyzed=False, fled=False))
        self.assertEqual(stats.out_of_turn_moves, 1)

    def test_turn_meter_argument_is_single_then_accumulated_double(self):
        stats = tracking.MoveStatistics()
        for _ in range(10):
            stats.removed_turn_meter_from_enemy(0.1)
        self.assertEqual(stats.turn_meter_removed, 1.0000000149011612)
        stats.removed_turn_meter_from_enemy(-0.5)
        self.assertEqual(stats.turn_meter_removed, 0.5000000149011612)


if __name__ == '__main__':
    unittest.main()
