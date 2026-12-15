"""Live time cannot be fabricated by fixed simulation-frame counts."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from test_coliseum_upgrades import setUpModule
import coliseum_live_clock as clocks
from journey_damage import f32


class LiveClockTests(unittest.TestCase):
    def test_samples_retain_real_elapsed_time_instead_of_frame_over_sixty(self):
        with patch.object(clocks.time, 'monotonic', side_effect=[10, 10.25, 10.40, 14.5]):
            clock = clocks.RealtimeClock(1000)
            self.assertEqual(clock.sample(0), (.25, f32(.25), 1000))
            elapsed, delta, timestamp = clock.sample(1)
            self.assertAlmostEqual(elapsed, .4)
            self.assertAlmostEqual(delta, .15)
            self.assertEqual(timestamp, 1000)
            self.assertEqual(clock.current_timestamp(), 1004)
            self.assertEqual(clock.last_frame, 1)

    def test_idle_frame_wait_is_short_and_cancellation_is_checked(self):
        with patch.object(clocks.time, 'monotonic', side_effect=[10, 10.25, 10.251, 10.27]), \
                patch.object(clocks.time, 'sleep') as sleep, \
                patch.object(clocks.job_control, 'checkpoint') as checkpoint:
            clock = clocks.RealtimeClock(1000)
            clock.sample(0)
            clock.sample(1)
        sleep.assert_called_once()
        self.assertGreater(sleep.call_args.args[0], 0)
        self.assertLessEqual(sleep.call_args.args[0], 1 / 60)
        self.assertEqual(checkpoint.call_count, 3)

    def test_skipped_frames_and_backward_clock_are_rejected(self):
        with patch.object(clocks.time, 'monotonic', side_effect=[10, 9]):
            clock = clocks.RealtimeClock(1000)
            with self.assertRaisesRegex(clocks.UnsupportedLiveClock, 'execution order'):
                clock.sample(1)
            with self.assertRaisesRegex(clocks.UnsupportedLiveClock, 'backwards'):
                clock.sample(0)

    def test_session_admission_clock_advances_the_observed_rpc_timestamp(self):
        account = SimpleNamespace(_server_clock_anchor=(1000.25, 10.0))
        with patch.object(clocks.time, 'monotonic', return_value=15.5):
            self.assertEqual(clocks.session_timestamp(account), 1005)
        with self.assertRaisesRegex(clocks.UnsupportedLiveClock, 'observed server-clock'):
            clocks.session_timestamp(SimpleNamespace(server_time=1000))

    def test_fresh_validation_requires_actual_provider_identity_and_exact_executed_sample(self):
        with patch.object(clocks.time, 'monotonic', side_effect=[10, 10.25, 11, 12]):
            clock = clocks.RealtimeClock(1000)
            sample = clock.sample(0)
            runtime = SimpleNamespace(native_coliseum_clock_provenance=clock.provenance,
                native_coliseum_clock_identity=clock.identity, native_coliseum_clock_frame=clock.last_frame,
                native_coliseum_clock_sample=sample, native_coliseum_start_timestamp=1000,
                native_coliseum_current_timestamp=sample[2], native_coliseum_elapsed_seconds=sample[0],
                native_coliseum_event_window=SimpleNamespace(review_time=1002))
            self.assertEqual(clocks.validate_runtime(clock, runtime), 1001)
            with self.assertRaisesRegex(clocks.UnsupportedLiveClock, 'closed'):
                clocks.validate_runtime(clock, runtime)
            runtime.native_coliseum_clock_identity = 'another-clock'
            with self.assertRaisesRegex(clocks.UnsupportedLiveClock, 'differs'):
                clocks.validate_runtime(clock, runtime)
        with self.assertRaisesRegex(clocks.UnsupportedLiveClock, 'actual live clock'):
            clocks.validate_runtime(SimpleNamespace(provenance=clock.provenance), runtime)


if __name__ == '__main__':
    unittest.main()
