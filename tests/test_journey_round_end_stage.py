from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_round_end_stage as end


class RoundEndStageTests(unittest.TestCase):
    def profile(self, **changes):
        data = dict(was_shutdown=False, timer_never_started=True, combat_type=1,
                    round_ended_subscribers=('BattleConditionPriorityController.OnRoundEnded',))
        return end.RoundEndProfile(**(data | changes))

    def run_end(self, state, context, *, profile=None, logging=False, now=200,
                condition=None, on_record=None, on_unload=None, on_remove=None):
        seen = []
        def filter_record():
            seen.append(('filter', state.turn_count, state.record_index))
            return logging
        def add_record(record):
            seen.append(('record', record))
            if on_record:
                on_record(record)
        def dispatch(event, associated):
            seen.append(('condition', event, associated, state.move_started, state.record_index))
            if condition:
                condition(event)
        def unload(unit):
            seen.append(('unload', unit.id, state.move_started))
            if on_unload:
                on_unload(unit)
        def remove(unit):
            seen.append(('remove', unit.id, state.move_started))
            if on_remove:
                on_remove(unit)
        result = end.end_round(profile or self.profile(), state, context,
            should_log_round=filter_record, read_timestamp=lambda: now,
            add_round_record=add_record, dispatch_condition=dispatch,
            unload_unit=unload, remove_unit=remove)
        return result, seen

    def state(self):
        return end.RoundEndState(4, 2, 2, True, 10, 50)

    def test_nullable_current_counts_player_and_still_dispatches_conditions(self):
        state = self.state()
        context = end.RoundEndContext(None, [])
        result, seen = self.run_end(state, context)
        self.assertEqual((state.turn_count, state.player_turn_count, state.opponent_turn_count), (5, 3, 2))
        self.assertEqual(state.record_index, 10)
        self.assertEqual(seen, [('condition', 2, None, True, 10), ('condition', 1, None, True, 10)])
        self.assertIsNone(context.current_unit)
        self.assertFalse(state.move_started)

    def test_opponent_record_index_advances_even_if_filter_excludes_record(self):
        state = self.state()
        unit = end.RoundEndUnit('dead-enemy', 1, True, False)
        context = end.RoundEndContext(unit, [unit])
        result, seen = self.run_end(state, context)
        self.assertEqual((state.turn_count, state.player_turn_count, state.opponent_turn_count), (5, 2, 3))
        self.assertEqual(state.record_index, 11)
        self.assertEqual([x[0] for x in seen], ['filter', 'condition', 'condition'])
        self.assertIs(context.current_unit, unit)

    def test_logged_record_has_native_prior_index_new_count_and_elapsed_time(self):
        state = self.state()
        unit = end.RoundEndUnit('actor', 0, False, False)
        result, seen = self.run_end(state, end.RoundEndContext(unit, [unit]), logging=True)
        record = seen[1][1]
        self.assertEqual(record, end.RoundIncrementRecord('actor', 0, 5, 10, 150, False))
        self.assertEqual(state.record_index, 11)
        self.assertEqual(seen[2], ('condition', 2, None, True, 11))

    def test_round_end_dispatch_finishes_before_new_round_count_trackers_are_read(self):
        state = self.state()
        trackers = []
        visits = []
        def condition(event):
            if event == 2:
                trackers.append('new counter tracker')
            else:
                visits.extend(trackers)
        self.run_end(state, end.RoundEndContext(None, []), condition=condition)
        self.assertEqual(visits, ['new counter tracker'])

    def test_cleanup_rechecks_current_after_conditions_and_ship_unloads(self):
        state = self.state()
        original = end.RoundEndUnit('old', 0, False, False)
        replacement = end.RoundEndUnit('new', 1, True, True)
        context = end.RoundEndContext(original, [original, replacement])
        def condition(event):
            if event == 1:
                context.current_unit = replacement
        result, seen = self.run_end(state, context, profile=self.profile(combat_type=2), condition=condition)
        self.assertEqual(seen[-2:], [('unload', 'new', False), ('remove', 'new', False)])
        self.assertEqual((state.player_turn_count, state.opponent_turn_count), (3, 2))

    def test_character_ignores_unload_flags_and_noncurrent_remove_flags(self):
        state = self.state()
        current = end.RoundEndUnit('current', 0, None, False)
        other = end.RoundEndUnit('other', None, None, True)
        result, seen = self.run_end(state, end.RoundEndContext(current, [current, other]))
        self.assertFalse(any(x[0] in ('unload', 'remove') for x in seen))

    def test_all_native_int32_counters_wrap_and_record_add_reentry_is_preserved(self):
        state = end.RoundEndState(2147483647, 2147483647, 9, True, 2147483647)
        unit = end.RoundEndUnit('actor', 0, False, False)
        self.run_end(state, end.RoundEndContext(unit, []))
        self.assertEqual((state.turn_count, state.player_turn_count, state.record_index),
                         (-2147483648, -2147483648, -2147483648))
        state = self.state()
        self.run_end(state, end.RoundEndContext(unit, []), logging=True,
                     on_record=lambda record: setattr(state, 'record_index', 30))
        self.assertEqual(state.record_index, 31)

    def test_unknown_observers_shutdown_and_ship_list_mutation_are_guarded(self):
        for change in (dict(was_shutdown=True), dict(timer_never_started=False),
                       dict(round_ended_subscribers=('unknown',))):
            with self.subTest(change=change), self.assertRaises(end.UnsupportedRoundEnd):
                self.run_end(self.state(), end.RoundEndContext(None, []), profile=self.profile(**change))
        unit = end.RoundEndUnit('ship', 0, True, False)
        context = end.RoundEndContext(unit, [unit])
        with self.assertRaises(end.UnsupportedRoundEnd):
            self.run_end(self.state(), context, profile=self.profile(combat_type=2),
                         on_unload=lambda unit: context.main_units.clear())


if __name__ == '__main__':
    unittest.main()
