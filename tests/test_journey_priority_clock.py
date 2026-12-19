"""Native priority membership, reverse iteration and ordinary clock fallback."""
from copy import deepcopy
import unittest

from test_coliseum_upgrades import setUpModule
from test_journey_combat import unit
import journey_clock as clock


def actor(identity, *, speed=100, fill=1000, overflow=1000):
    result = unit(identity, **{'5': speed})
    result.speed_fill = fill
    result.speed_overflow = overflow
    return result


class PriorityClock(unittest.TestCase):
    def test_regrant_removes_all_matches_before_appending_without_mutation(self):
        original = ['a', 'b', 'a', 'c']
        self.assertEqual(clock.grant_priority(original, 'a'), ['b', 'c', 'a'])
        self.assertEqual(original, ['a', 'b', 'a', 'c'])

    def test_reverse_priority_order_is_the_native_tie_draw_order(self):
        actors = [actor('a'), actor('b'), actor('normal', overflow=9000)]
        calls = []
        result = clock.choose_next(actors, priority=['a', 'b'], next_int=lambda bound: calls.append(bound) or 0)
        self.assertEqual(result['tieCandidates'], ['b', 'a'])
        self.assertEqual(result['unit'], 'b')
        self.assertEqual(result['remainingPriority'], ['a'])
        self.assertEqual(calls, [2])

    def test_priority_beats_normal_overflow_but_not_normal_minimum_ticks(self):
        actors = [actor('queued', fill=500, overflow=500), actor('ready', overflow=9000)]
        queue = ['queued']
        result = clock.choose_next(actors, priority=queue)
        self.assertEqual((result['unit'], result['ticks']), ('ready', 0))
        self.assertEqual(result['remainingPriority'], [])
        self.assertFalse(result['prioritySelected'])
        self.assertEqual(queue, ['queued'])
        actors[0].speed_fill = 1000
        result = clock.choose_next(actors, priority=queue)
        self.assertEqual(result['unit'], 'queued')
        self.assertTrue(result['prioritySelected'])

    def test_eligible_priority_uses_projected_overflow_then_speed(self):
        # Both units reach a full meter in one tick. Projected overflow uses
        # the pending tick advance before priority/speed comparison.
        a, b = actor('a', speed=100, fill=900, overflow=0), actor('b', speed=200, fill=800, overflow=0)
        result = clock.choose_next([a, b], priority=['a', 'b'])
        self.assertEqual((result['unit'], result['ticks']), ('b', 1))
        self.assertEqual(result['projectedOverflow'], {'a': 100, 'b': 200})
        b.speed_overflow = 0
        a.speed_overflow = 100
        result = clock.choose_next([a, b], priority=['a', 'b'])
        self.assertEqual(result['unit'], 'b')  # Equal projected overflow, higher speed.

    def test_unselected_eligible_priorities_remain_but_dead_and_stale_are_pruned(self):
        a, b, dead = actor('a', overflow=1200), actor('b'), actor('dead')
        dead.alive = False
        result = clock.choose_next([a, b, dead], priority=['dead', 'b', 'removed-controller', 'a'])
        self.assertEqual(result['unit'], 'a')
        self.assertEqual(result['remainingPriority'], ['b'])

    def test_unique_priority_candidate_consumes_no_tie_draw(self):
        result = clock.choose_next([actor('a'), actor('b')], priority=['a'],
                                   next_int=lambda _: self.fail('Unique priority consumes no random draw'))
        self.assertEqual(result['unit'], 'a')
        self.assertEqual(result['remainingPriority'], [])

    def test_empty_priority_fallback_preserves_normal_tie_order(self):
        actors = [actor('a'), actor('b'), actor('stale', fill=10)]
        baseline = clock.choose_next(actors, tie_index=1)
        result = clock.choose_next(actors, tie_index=1, priority=['stale'])
        self.assertEqual({k: v for k, v in result.items() if k not in ('remainingPriority', 'prioritySelected')}, baseline)
        self.assertEqual(result['tieCandidates'], ['a', 'b'])
        self.assertEqual(result['remainingPriority'], [])
        self.assertFalse(result['prioritySelected'])

    def test_ordinary_empty_queue_result_is_unchanged(self):
        actors = [actor('a', speed=100, fill=500, overflow=500), actor('b', speed=50, fill=0, overflow=0)]
        result = clock.choose_next(actors)
        self.assertEqual((result['unit'], result['ticks'], result['tieCandidates']), ('a', 5, ['a']))
        self.assertNotIn('remainingPriority', result)
        self.assertEqual(clock.choose_next(actors, priority=[]), result)

    def test_invalid_queue_or_unused_tie_does_not_mutate_inputs(self):
        actors = [actor('a'), actor('b')]
        before = deepcopy(actors)
        with self.assertRaises(clock.UnsupportedClock):
            clock.choose_next(actors, priority=['a', 'a'])
        with self.assertRaises(clock.UnsupportedClock):
            clock.choose_next(actors, tie_index=0, priority=['a'])
        self.assertEqual(actors, before)

    def test_regrant_changes_order_before_an_equal_native_tie(self):
        queue = clock.grant_priority(['a', 'b'], 'a')
        self.assertEqual(queue, ['b', 'a'])
        result = clock.choose_next([actor('a'), actor('b')], priority=queue, tie_index=0)
        self.assertEqual(result['unit'], 'a')
        self.assertEqual(result['remainingPriority'], ['b'])


if __name__ == '__main__':
    unittest.main()
