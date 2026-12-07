import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_death_scheduler as death_scheduler
from journey_death_scheduler import CharacterWaitScheduler, WaitProfile
from journey_damage import f32


class DeathSchedulerTests(unittest.TestCase):
    def test_overshoot_does_not_update_new_fade_wait_in_same_frame(self):
        scheduler = CharacterWaitScheduler(WaitProfile(.15, .7, True, 0))
        seen = []
        scheduler.start(0, on_started=lambda: seen.append('start'),
                        on_finished=lambda: seen.append('finish'))
        scheduler.frame(1, 1, on_finished=lambda: seen.append('finish'))
        self.assertEqual(scheduler.state, 'Play Death Fade')
        self.assertEqual(scheduler.wait.timer, 0)
        self.assertEqual(seen, ['start'])
        scheduler.frame(1.7, .7, on_finished=lambda: seen.append('finish'))
        self.assertTrue(scheduler.finished)
        self.assertEqual(seen, ['start', 'finish'])

    def test_callback_observes_dead_idle_and_completion_is_after_callback(self):
        scheduler = CharacterWaitScheduler(WaitProfile(0, 0, True, 0))
        seen = []
        scheduler.start(3, on_started=lambda: seen.append(scheduler.state),
                        on_finished=lambda: seen.append((scheduler.state, scheduler.finished)))
        self.assertEqual(seen, ['Start Death', ('Dead Idle', False)])
        self.assertTrue(scheduler.finished)

    def test_template_scaled_float32_accumulation_and_pause(self):
        scheduler = CharacterWaitScheduler(WaitProfile(.15, .7, True, 0))
        scheduler.start(10, on_started=lambda: None, on_finished=lambda: None)
        scheduler.frame(11, 0, on_finished=lambda: None)
        self.assertEqual(scheduler.wait.timer, 0)
        scheduler.frame(12, .1, on_finished=lambda: None)
        self.assertEqual(scheduler.wait.timer, f32(.1))
        scheduler.frame(13, .05, on_finished=lambda: None)
        self.assertEqual(scheduler.state, 'Play Death Fade')

    def test_unsupported_tween_jobs_and_missing_bindings_stay_guarded(self):
        for profile in (WaitProfile(.15, .7, True, 1), WaitProfile(.15, .7, True, None),
                        WaitProfile(.15, .7, None, 0), WaitProfile(float('nan'), .7, True, 0)):
            with self.subTest(profile=profile), self.assertRaises(death_scheduler.UnsupportedDeathScheduler):
                CharacterWaitScheduler(profile).start(0, on_started=lambda: None, on_finished=lambda: None)

    def test_suppressed_sequence_runs_no_wait_and_cannot_restart(self):
        scheduler = CharacterWaitScheduler(WaitProfile(.15, .7, False, 0))
        seen = []
        scheduler.start(0, on_started=lambda: seen.append('start'), on_finished=lambda: seen.append('finish'))
        self.assertEqual(seen, ['start', 'finish'])
        self.assertIsNone(scheduler.wait)
        with self.assertRaises(death_scheduler.UnsupportedDeathScheduler):
            scheduler.start(0, on_started=lambda: None, on_finished=lambda: None)

    def test_native_playdeath_request_ignores_dying_and_dead_idle(self):
        scheduler = CharacterWaitScheduler(WaitProfile(.15, .7, True, 0))
        seen = []
        self.assertTrue(scheduler.request(0, on_started=lambda: seen.append('start'), on_finished=lambda: None))
        self.assertFalse(scheduler.request(0, on_started=lambda: seen.append('duplicate'), on_finished=lambda: None))
        scheduler.frame(1, 1, on_finished=lambda: None)
        self.assertFalse(scheduler.request(1, on_started=lambda: seen.append('duplicate'), on_finished=lambda: None))
        scheduler.frame(2, 1, on_finished=lambda: seen.append('finish'))
        self.assertFalse(scheduler.request(2, on_started=lambda: seen.append('duplicate'), on_finished=lambda: None))
        self.assertEqual(seen, ['start', 'finish'])
        self.assertFalse(death_scheduler.is_playing_death('Idle-Battle'))
        for state in death_scheduler.NATIVE_DEATH_STATES:
            self.assertTrue(death_scheduler.is_playing_death(state))

    def test_intentional_empty_owner_uses_authentic_materialize_no_job_branch(self):
        values = dict(owner_present=False, owner_native_loaded=False,
                      prior_particle_states=0, prior_line_states=0)
        profile = death_scheduler.renderer_free_wait_profile(.15, .7, True, **values)
        self.assertEqual(profile.successful_tween_jobs, 0)
        for changes in (dict(owner_present=True, owner_native_loaded=True), dict(prior_particle_states=1)):
            with self.assertRaises(death_scheduler.UnsupportedDeathScheduler):
                death_scheduler.renderer_free_wait_profile(.15, .7, True, **(values | changes))


if __name__ == '__main__':
    unittest.main()
