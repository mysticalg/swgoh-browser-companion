import sys, unittest
from dataclasses import dataclass
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_target_selection as targeting
from journey_rng import JavaRandom


@dataclass
class Target:
    id: str
    priority: float = 0
    health: int = 1
    fled: bool = False


class NativeTargetPriorityTests(unittest.TestCase):
    def stat(self, unit, stat):
        self.assertEqual(stat, 59)
        return unit.priority

    def test_equal_priorities_preserve_input_order(self):
        units = [Target('b'), Target('a'), Target('c')]
        self.assertEqual(targeting.highest_priority(units, self.stat), units)

    def test_higher_priority_replaces_previous_list_and_lower_values_skip(self):
        units = [Target('a', 0), Target('b', 2), Target('c', 1), Target('d', 2)]
        self.assertEqual(targeting.highest_priority(units, self.stat), [units[1], units[3]])

    def test_negative_stealth_values_are_not_dropped_against_an_invented_zero_anchor(self):
        units = [Target('a', -4), Target('b', -3), Target('c', -5), Target('d', -3)]
        self.assertEqual(targeting.highest_priority(units, self.stat), [units[1], units[3]])
        self.assertEqual(targeting.highest_priority([units[0]], self.stat), [units[0]])

    def test_absolute_epsilon_not_relative_mathf_approximately(self):
        units = [Target('a', 100), Target('b', 100.00005)]
        self.assertEqual(targeting.highest_priority(units, self.stat), [units[1]])

    def test_close_higher_value_is_tied_without_updating_anchor(self):
        units = [Target('a', 0), Target('b', .5e-6), Target('c', 1.1e-6)]
        self.assertEqual(targeting.highest_priority(units, self.stat), [units[2]])

    def test_close_lower_and_exact_epsilon_strict_boundary(self):
        units = [Target('a', 0), Target('b', -.5e-6)]
        self.assertEqual(targeting.highest_priority(units, self.stat), units)
        units.append(Target('c', 1e-6))
        self.assertEqual(targeting.highest_priority(units, self.stat), [units[2]])

    def test_validity_filters_raw_hp_and_fled_before_stat_query(self):
        units = [None, Target('dead', 100, health=0), Target('fled', 100, fled=True), Target('alive', -1)]
        seen = []
        def stat(unit, key):
            seen.append(unit.id)
            return self.stat(unit, key)
        self.assertEqual(targeting.valid_targets(units, tactic=0, stat=stat), [units[-1]])
        self.assertEqual(seen, ['alive'])

    def test_preferred_requires_reference_membership_and_highest_priority(self):
        lower = Target('low', 0); a = Target('a', 1); b = Target('b', 1)
        self.assertEqual(targeting.valid_targets((lower, a, b), tactic=3, stat=self.stat, preferred=b), [b])
        self.assertEqual(targeting.valid_targets((lower, a, b), tactic=3, stat=self.stat, preferred=lower), [a, b])
        clone = Target('a', 1)
        self.assertEqual(targeting.valid_targets((a, b), tactic=4, stat=self.stat, preferred=clone), [a, b])

    def test_empty_and_invalid_inputs_are_explicit(self):
        self.assertEqual(targeting.highest_priority((), self.stat), [])
        for tactic in (1, 2, None):
            with self.assertRaises(targeting.UnsupportedTargetSelection):
                targeting.valid_targets((), tactic=tactic, stat=self.stat)
        with self.assertRaises(targeting.UnsupportedTargetSelection):
            targeting.highest_priority((Target('nan', float('nan')),), self.stat)


class NativeTargetChoiceTests(unittest.TestCase):
    def hooks(self, current=None, setter=None):
        state = dict(current=current, reads=0, writes=[])
        def get_current():
            state['reads'] += 1
            return state['current']
        def set_current(target):
            state['current'] = target; state['writes'].append(target)
            if setter:
                setter(state, target)
        hooks = targeting.TargetHooks(lambda u, stat: u.priority, get_current, set_current)
        return state, hooks

    def test_random_retains_current_without_draw_and_reacquires_with_native_next_int(self):
        a = Target('a'); b = Target('b'); rng = JavaRandom(42)
        result = targeting.choose_target((a, b), tactic=0, current=b, targeting_rng=rng)
        self.assertIs(result, b); self.assertEqual(rng.calls, 0)
        expected_rng = JavaRandom(42); expected = (a, b)[expected_rng.next_int(2)]
        result = targeting.choose_target((a, b), tactic=0, current=Target('other'), targeting_rng=rng)
        self.assertIs(result, expected); self.assertEqual(rng.seed, expected_rng.seed)

    def test_fixed_slot_retains_same_reference_then_uses_first_passed_pool_slot(self):
        a = Target('a'); b = Target('b')
        self.assertIs(targeting.choose_target((b, a), tactic=3, current=a), a)
        self.assertIs(targeting.choose_target((b, a), tactic=3, current=Target('a')), b)
        a.health = 0
        self.assertIs(targeting.choose_target((b, a), tactic=3, current=a), b)

    def test_singleton_controller_bypasses_random_tactic_while_direct_tactic_draws(self):
        a = Target('a'); rng = JavaRandom(42); state, hooks = self.hooks()
        result = targeting.calculate_and_set((a,), tactic=0, hooks=hooks, targeting_rng=rng)
        self.assertIs(result, a); self.assertEqual(rng.calls, 0)
        self.assertEqual(state['writes'], [a]); self.assertEqual(state['reads'], 1)
        self.assertIs(targeting.choose_target((a,), tactic=0, current=None, targeting_rng=rng), a)
        self.assertEqual(rng.calls, 1)

    def test_supplied_intersection_order_used_only_if_nonempty(self):
        a = Target('a'); b = Target('b'); c = Target('c'); state, hooks = self.hooks()
        self.assertIs(targeting.calculate_and_set((a, b, c), targets=(c, a), tactic=3, hooks=hooks), c)
        state['current'] = None
        self.assertIs(targeting.calculate_and_set((a, b, c), targets=(), tactic=3, hooks=hooks), a)
        state['current'] = None
        self.assertIs(targeting.calculate_and_set((a, b, c), targets=(Target('foreign'),), tactic=3, hooks=hooks), a)

    def test_preferred_priority_reduction_precedes_supplied_intersection(self):
        a = Target('a'); b = Target('b'); state, hooks = self.hooks()
        self.assertIs(targeting.calculate_and_set((a, b), targets=(a,), preferred=b, tactic=3, hooks=hooks), b)

    def test_empty_pool_retains_living_current_without_retarget_or_rng(self):
        old = Target('old'); state, hooks = self.hooks(old); rng = JavaRandom(42)
        self.assertIs(targeting.calculate_and_set((), tactic=0, hooks=hooks, targeting_rng=rng), old)
        self.assertEqual((state['writes'], state['reads'], rng.calls), ([], 3, 0))

    def test_empty_pool_dead_current_sets_null_instead_of_fabricating_live_target(self):
        old = Target('old', health=0); state, hooks = self.hooks(old); rng = JavaRandom(42)
        self.assertIsNone(targeting.calculate_and_set((), tactic=0, hooks=hooks, targeting_rng=rng))
        self.assertEqual(state['writes'], [None]); self.assertEqual(rng.calls, 0)

    def test_return_value_requeries_current_after_functional_setter_callback(self):
        a = Target('a'); redirect = Target('redirect')
        state, hooks = self.hooks(setter=lambda s, target: s.update(current=redirect))
        result = targeting.calculate_and_set((a,), tactic=3, hooks=hooks)
        self.assertIs(result, redirect); self.assertEqual(state['writes'], [a])

    def test_unsupported_tactic_or_missing_rng_is_guarded(self):
        a = Target('a'); b = Target('b'); state, hooks = self.hooks()
        for tactic in (1, 2, 4, None):
            with self.assertRaises(targeting.UnsupportedTargetSelection):
                targeting.calculate_and_set((a, b), tactic=tactic, hooks=hooks)
        self.assertEqual((state['reads'], state['writes']), (0, []))
        with self.assertRaises(targeting.UnsupportedTargetSelection):
            targeting.calculate_and_set((a, b), tactic=0, hooks=hooks)


class NativeWeightedTargetTests(unittest.TestCase):
    class Rolls:
        def __init__(self, values):
            self.values = list(values); self.bounds = []
        def next_int(self, bound):
            self.bounds.append(bound)
            return self.values.pop(0)

    def weights(self, *rows):
        return targeting.TargetWeightSet('actual-native-set', tuple(targeting.TargetWeight(*row) for row in rows))

    def queries(self, categories=None, health=None):
        categories = categories or {}; health = health or {}
        return targeting.WeightQueries(lambda unit, category: category in categories.get(unit.id, ()),
            lambda unit: health.get(unit.id, 100))

    def test_exclusion_categories_remove_targets_and_singleton_skips_weight_queries_and_draw(self):
        a = Target('a'); b = Target('b'); rng = self.Rolls([])
        weights = self.weights((3, 'excluded', 1), (2, '100', 10))
        queries = self.queries({'b': ('excluded',)})
        queries = targeting.WeightQueries(queries.has_category, lambda unit: self.fail('Singleton must not query HP'))
        result = targeting.choose_weighted_target((a, b), weight_set=weights, queries=queries, targeting_rng=rng)
        self.assertIs(result, a); self.assertEqual(rng.bounds, [])

    def test_all_excluded_returns_null_without_rng(self):
        a = Target('a'); rng = self.Rolls([])
        result = targeting.choose_weighted_target((a,), weight_set=self.weights((3, 'excluded', 1)),
            queries=self.queries({'a': ('excluded',)}), targeting_rng=rng)
        self.assertIsNone(result); self.assertEqual(rng.bounds, [])

    def test_weight_math_category_and_two_actual_health_reads(self):
        a = Target('a'); calls = []; values = iter((20, 25))
        def health(unit):
            calls.append(unit.id); return next(values)
        weights = self.weights((1, 'rebel', 10.9), (2, '50', .5), (0, None, 999))
        value = targeting.target_weight(a, weights, targeting.WeightQueries(lambda u, category: category == 'rebel', health))
        self.assertEqual(value, 23); self.assertEqual(calls, ['a', 'a'])

    def test_unparsed_threshold_does_not_query_health_and_negative_sum_clamps_zero(self):
        a = Target('a')
        queries = targeting.WeightQueries(lambda u, cat: True, lambda u: self.fail('Invalid threshold queried HP'))
        self.assertEqual(targeting.target_weight(a, self.weights((2, 'not-int', 100), (1, 'all', -5)), queries), 0)

    def test_uniform_fallback_draw_precedes_positive_total_weight_draw(self):
        a = Target('a'); b = Target('b'); rng = self.Rolls((1, 2))
        weights = self.weights((1, 'a', 1), (1, 'b', 3))
        result = targeting.choose_weighted_target((a, b), weight_set=weights,
            queries=self.queries({'a': ('a',), 'b': ('b',)}), targeting_rng=rng)
        self.assertIs(result, b); self.assertEqual(rng.bounds, [2, 4])

    def test_inclusive_boundary_and_zero_weight_roll_zero_match_source(self):
        a = Target('a'); b = Target('b'); queries = self.queries({'a': ('a',), 'b': ('b',)})
        weights = self.weights((1, 'a', 1), (1, 'b', 3))
        self.assertIs(targeting.choose_weighted_target((a, b), weight_set=weights,
            queries=queries, targeting_rng=self.Rolls((1, 1))), a)
        weights = self.weights((1, 'b', 3))
        self.assertIs(targeting.choose_weighted_target((a, b), weight_set=weights,
            queries=queries, targeting_rng=self.Rolls((1, 0))), a)

    def test_zero_total_uses_uniform_draw_only_and_does_not_retain_current(self):
        a = Target('a'); b = Target('b'); rng = self.Rolls((1,))
        weights = self.weights()
        result = targeting.choose_weighted_target((a, b), weight_set=weights,
            queries=self.queries(), targeting_rng=rng)
        self.assertIs(result, b); self.assertEqual(rng.bounds, [2])

    def test_controller_weighted_mode_ignores_current_and_has_separate_target_rng(self):
        a = Target('a'); b = Target('b'); current = [a]; writes = []
        def setter(unit):
            current[0] = unit; writes.append(unit)
        hooks = targeting.TargetHooks(lambda u, stat: 0, lambda: current[0], setter)
        rng = self.Rolls((1,))
        result = targeting.calculate_and_set((a, b), tactic=4, hooks=hooks,
            targeting_rng=rng, weight_set=self.weights(), weight_queries=self.queries())
        self.assertIs(result, b); self.assertEqual(writes, [b]); self.assertEqual(rng.bounds, [2])

    def test_signed_weight_sum_overflow_uses_native_nonpositive_total_fallback(self):
        a = Target('a'); b = Target('b'); rng = self.Rolls((1,))
        weights = self.weights((1, 'all', 1500000000))
        result = targeting.choose_weighted_target((a, b), weight_set=weights,
            queries=self.queries({'a': ('all',), 'b': ('all',)}), targeting_rng=rng)
        self.assertIs(result, b); self.assertEqual(rng.bounds, [2])

    def test_weighted_real_java_random_stream_advances_twice_for_two_positive_weights(self):
        a = Target('a'); b = Target('b'); rng = JavaRandom(19); expected = JavaRandom(19)
        expected.next_int(2); roll = expected.next_int(4)
        result = targeting.choose_weighted_target((a, b), weight_set=self.weights((1, 'all', 2)),
            queries=self.queries({'a': ('all',), 'b': ('all',)}), targeting_rng=rng)
        self.assertIs(result, a if roll <= 2 else b)
        self.assertEqual((rng.seed, rng.calls), (expected.seed, expected.calls))


if __name__ == '__main__':
    unittest.main()
