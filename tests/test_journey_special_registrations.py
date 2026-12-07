import sys
from pathlib import Path
import unittest
from dataclasses import replace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_move_finish as finish
import journey_turns as turns


class SpecialRegistrationsTests(unittest.TestCase):
    def state(self):
        return finish.OrdinaryPveSpecials(finish.OrdinaryPveSpecialProfile(
            'BattleUnitControllerPvePlayerModule', 'BattleUnitControllerPveOpponentModule', 'NoOpAudioSystem'))

    def test_duplicate_registration_and_first_matching_removal(self):
        state = self.state()
        state.register('a'); state.register('b'); state.register('a')
        self.assertEqual(state.performing, ['a', 'b', 'a'])
        self.assertEqual(state.version, 3)
        self.assertTrue(state.deregister('a'))
        self.assertEqual(state.performing, ['b', 'a'])
        self.assertEqual(state.version, 4)
        self.assertEqual(len(state.audio_calls), 1)

    def test_audio_is_count_based_and_observes_completed_list_mutation(self):
        state = self.state(); observed = []
        callback = lambda event: observed.append((event['operation'], tuple(state.performing), state.version))
        state.register('a', audio_observer=callback)
        state.register('b', audio_observer=callback)
        state.deregister('a', audio_observer=callback)
        state.deregister('b', audio_observer=callback)
        self.assertEqual(observed, [('first special registration', ('a',), 1),
                                    ('zero special registrations', (), 4)])
        self.assertTrue(all(row['returnValue'] == 0 for row in state.audio_calls))

    def test_remove_missing_from_nonempty_does_not_change_version_or_audio(self):
        state = self.state(); state.register('a')
        self.assertFalse(state.deregister('missing'))
        self.assertEqual((state.performing, state.version, len(state.audio_calls)), (['a'], 1, 1))

    def test_remove_missing_from_already_empty_still_runs_zero_count_audio(self):
        state = self.state()
        self.assertFalse(state.deregister('missing'))
        self.assertFalse(state.deregister('missing'))
        self.assertEqual(state.version, 0)
        self.assertEqual([row['operation'] for row in state.audio_calls], ['zero special registrations'] * 2)

    def test_pve_opponent_module_callbacks_do_not_register_or_deregister(self):
        state = self.state(); state.module_started('enemy', 1)
        state.module_finished('enemy', 1)
        self.assertEqual((state.performing, state.version, state.audio_calls), ([], 0, []))

    def test_start_requires_context_but_finish_after_context_shutdown_returns(self):
        state = self.state()
        with self.assertRaises(finish.UnsupportedMoveFinish):
            state.module_started('player', 0, context_present=False)
        state.module_started('player', 0)
        state.module_finished('player', 0, context_present=False)
        self.assertEqual(state.performing, ['player'])
        state.module_finished('player', 0)
        self.assertEqual(state.performing, [])

    def test_targets_and_ability_are_not_read_by_registration(self):
        class Untouchable:
            def __iter__(self):
                raise AssertionError('Native body never enumerates targets')
            def __getattr__(self, name):
                raise AssertionError('Native body never queries ability')
        state = self.state(); state.module_started('player', 0, Untouchable(), Untouchable())
        self.assertEqual(state.performing, ['player'])

    def test_source_on_finish_state_write_then_real_deregistration_then_evaluator(self):
        state = self.state(); state.module_started('a', 0)
        actions = {'a': turns.ActionState('a', actions=1, maximum=1, move_state=1)}
        observations = []
        def write(actor, value):
            actions[actor] = replace(actions[actor], move_state=value)
            observations.append(('state', value, tuple(state.performing)))
        def special(actor):
            state.module_finished(actor, 0)
            observations.append(('special-finished', actions[actor].move_state, tuple(state.performing)))
        def evaluate():
            observations.append(('evaluate', actions['a'].move_state, tuple(state.performing)))
            return 35
        result = finish.finish_empty_queue_move('a', 1, finish.FreshAbilityObservers(True, 0, 0),
            set_move_state=write, read_actions=actions.__getitem__, special_finished=special, evaluate=evaluate)
        self.assertEqual(result, 35)
        self.assertEqual(observations, [('state', 2, ('a',)), ('special-finished', 2, ()), ('evaluate', 2, ())])

    def test_unknown_audio_or_module_profile_rejected_before_registration(self):
        state = self.state()
        state.profile = replace(state.profile, audio_system='AudioSystem')
        with self.assertRaises(finish.UnsupportedMoveFinish):
            state.register('a')
        self.assertEqual(state.performing, [])


if __name__ == '__main__':
    unittest.main()
