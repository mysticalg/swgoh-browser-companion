import sys
from dataclasses import replace
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_move_finish as finish
import journey_turns as turns


class MoveFinishTests(unittest.TestCase):
    def profile(self):
        return finish.FreshAbilityObservers(True, 0, 0)

    def test_source_special_state_write_precedes_module_and_evaluation(self):
        actions = {'actor': turns.ActionState('actor', actions=1, maximum=1, move_state=1)}
        seen = []
        def write(actor, value):
            actions[actor] = replace(actions[actor], move_state=value)
            seen.append(('write', value))
        def special(actor):
            seen.append(('special', actions[actor].move_state))
        def evaluate():
            seen.append(('evaluate', actions['actor'].move_state))
            return 35
        result = finish.finish_empty_queue_move('actor', 1, self.profile(), set_move_state=write,
            read_actions=actions.__getitem__, special_finished=special, evaluate=evaluate)
        self.assertEqual(result, 35)
        self.assertEqual(seen, [('write', 2), ('special', 2), ('evaluate', 2)])

    def test_basic_does_not_invent_special_callback(self):
        row = turns.ActionState('actor', actions=1, maximum=1, move_state=2)
        seen = []
        finish.finish_empty_queue_move('actor', 0, self.profile(), set_move_state=lambda a, s: None,
            read_actions=lambda a: row, special_finished=lambda a: self.fail('unexpected special'),
            evaluate=lambda: seen.append('evaluate'))
        self.assertEqual(seen, ['evaluate'])

    def test_source_queries_state_after_module_callback(self):
        actions = {'actor': turns.ActionState('actor', actions=1, maximum=1, move_state=2)}
        with self.assertRaises(finish.UnsupportedMoveFinish):
            finish.finish_empty_queue_move('actor', 1, self.profile(), set_move_state=lambda a, s: None,
                read_actions=actions.__getitem__,
                special_finished=lambda a: actions.update(actor=replace(actions[a], queued=1)),
                evaluate=lambda: self.fail('queued work was skipped'))

    def test_unimplemented_queue_extra_action_and_opening_gates_are_not_skipped(self):
        for change in (dict(queued=1), dict(actions=0, maximum=1), dict(awaiting_opening=True)):
            row = replace(turns.ActionState('actor', actions=1, maximum=1, move_state=2), **change)
            with self.subTest(change=change), self.assertRaises(finish.UnsupportedMoveFinish):
                finish.finish_empty_queue_move('actor', 0, self.profile(), set_move_state=lambda a, s: None,
                    read_actions=lambda a: row, special_finished=lambda a: None,
                    evaluate=lambda: self.fail('unsupported state evaluated'))

    def test_real_or_nonempty_observers_require_actual_execution(self):
        for profile in (finish.FreshAbilityObservers(False, 0, 0), finish.FreshAbilityObservers(True, 1, 0),
                        finish.FreshAbilityObservers(True, 0, 1)):
            with self.subTest(profile=profile), self.assertRaises(finish.UnsupportedMoveFinish):
                finish.finish_empty_queue_move('actor', 0, profile,
                    set_move_state=lambda a, s: self.fail('mutated before admission'), read_actions=lambda a: None,
                    special_finished=lambda a: None, evaluate=lambda: None)


if __name__ == '__main__':
    unittest.main()
