import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_health_limits as limits
from journey_damage import f32

EPSILON = 2 ** -149


class HealthLimitTests(unittest.TestCase):
    def test_native_percentage_and_integer_amount_encoding(self):
        self.assertEqual(limits.encode_amount(0, .5, epsilon=EPSILON), .5)
        self.assertEqual(limits.encode_amount(10, .5, epsilon=EPSILON), 10.5)
        self.assertEqual(limits.encode_amount(0, 1, epsilon=EPSILON), f32(EPSILON))
        self.assertEqual(limits.encode_amount(0, 2, epsilon=EPSILON), f32(EPSILON))

    def test_context_multiplier_or_truncated_additive_are_distinct(self):
        self.assertEqual(limits.encode_amount(10, .25, .5, epsilon=EPSILON), 10.75)
        self.assertEqual(limits.encode_amount(10, .25, 2.9, context_additive=True, epsilon=EPSILON), 12.25)
        self.assertEqual(limits.encode_amount(10, .25, -2.9, context_additive=True, epsilon=EPSILON), 8.25)

    def test_fractional_tracker_decode_and_crossing_integer_boundary(self):
        row = limits.LimitTracker(10.5, 1 << 25)
        self.assertEqual(limits.health_limit(100, [row], upper=True, epsilon=EPSILON), 60)
        # This intentionally differs from add+percentage*max. The actual
        # encoded float loses a subnormal fraction when added to integer10.
        integer = limits.LimitTracker(limits.encode_amount(10, 1, epsilon=EPSILON), 1 << 25)
        self.assertEqual(limits.health_limit(100, [integer], upper=True, epsilon=EPSILON), 100)

    def test_upper_min_and_lower_max_reductions_use_native_initial_bounds(self):
        rows = [limits.LimitTracker(.5, (1 << 24) | (1 << 25)),
                limits.LimitTracker(.25, (1 << 24) | (1 << 25))]
        self.assertEqual(limits.health_limit(200, rows, upper=True, epsilon=EPSILON), 50)
        self.assertEqual(limits.health_limit(200, rows, upper=False, epsilon=EPSILON), 100)
        above_max = limits.LimitTracker(200.5, 1 << 25)
        self.assertEqual(limits.health_limit(100, [above_max], upper=True, epsilon=EPSILON), 100)

    def test_integer_tracker_fraction_zero_becomes_full_percentage(self):
        row = limits.LimitTracker(5, 1 << 24)
        self.assertEqual(limits.health_limit(100, [row], upper=False, epsilon=EPSILON), 105)
        zero = limits.LimitTracker(0, 1 << 24)
        self.assertEqual(limits.health_limit(100, [zero], upper=False, epsilon=EPSILON), 100)

    def test_effect_type_stat_and_parameter_filtering(self):
        rows = [limits.LimitTracker(.5, 1 << 24),
                limits.LimitTracker(.1, 1 << 25, effect_type=4),
                limits.LimitTracker(.1, 1 << 25, stat=5)]
        result = limits.query(100, rows, upper=True, epsilon=EPSILON)
        self.assertEqual(result, limits.LimitResult(False, 100))
        self.assertIsNone(limits.health_limit(100, rows, upper=True, epsilon=EPSILON))

    def test_shutdown_and_no_match_have_distinct_output_values(self):
        self.assertEqual(limits.query(100, [], upper=False, epsilon=EPSILON), limits.LimitResult(False, 100))
        self.assertEqual(limits.query(100, [], upper=False, shutdown=True, epsilon=EPSILON), limits.LimitResult(False, f32(-(1 << 31))))
        self.assertEqual(limits.query(100, [], upper=True, shutdown=True, epsilon=EPSILON), limits.LimitResult(False, 100))

    def test_explicit_epsilon_and_tracker_metadata_are_required(self):
        for epsilon in (0, .000001):
            with self.assertRaises(limits.UnsupportedHealthLimit):
                limits.query(100, [], upper=True, epsilon=epsilon)
        for row in ({}, limits.LimitTracker(.5, -1), limits.LimitTracker(.5, 1 << 25, stat=256)):
            with self.assertRaises(limits.UnsupportedHealthLimit):
                limits.query(100, [row], upper=True, epsilon=EPSILON)


if __name__ == '__main__':
    unittest.main()
