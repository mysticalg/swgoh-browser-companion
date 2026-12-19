"""Real State36 readiness/continuation and queued State37; no account calls."""
from copy import deepcopy
from dataclasses import replace
import unittest
from unittest.mock import patch

from test_coliseum_upgrades import setUpModule
import test_journey_opening_runtime as opening_fixture
import test_native_death_runtime as death_fixture
import journey_lifecycle as lifecycle
import journey_reactions as reactions
import journey_opening_runtime as opening
import journey_update_runtime as update


class DeathWaitStates(unittest.TestCase):
    def fixture(self):
        fixture = opening_fixture.OpeningRuntimeTests()
        runtime = fixture.fixture(36)
        runtime._counter_frame = reactions.CounterFrame('a', {},
            runtime.native_targeting.enemy_order(runtime.units, 'a'),
            window=True, targeting=runtime.native_targeting)
        runtime.native_opening_targets['a'] = 'b'
        runtime.round_state.turn_owner = 'a'
        runtime.round_state.counter_pending = True
        runtime.action_states['a'] = replace(runtime.action_states['a'],
            awaiting_opening=True, maximum=1, actions=0, queued=0)
        return fixture, runtime

    def observed(self, runtime, *, ready=True):
        return dict(views={key: lifecycle.ViewState(True, ready, False) for key in runtime.units},
            shutdown=False, module='pve', time_ran_out=False, portrait_animating=False,
            encounter_over=False, is_pvp=False, prevent_before_move=False, check_queues=True)

    def test_state36_wait_yields_without_new_turn_draw_or_sot(self):
        fixture, runtime = self.fixture()
        before = fixture.snapshot(runtime)
        frame = deepcopy(runtime._counter_frame)
        receipt = fixture.advance(runtime, evaluation=lambda current: self.observed(current, ready=False))
        self.assertEqual(receipt['state'], 36)
        self.assertEqual(runtime.turn_machine.next_state, 36)
        self.assertTrue(runtime.turn_machine.skip_frame_on_next_update)
        self.assertEqual(runtime.native_rng.seed, before[5])
        self.assertEqual(runtime.action_states, before[1])
        self.assertEqual(runtime.battle_statistics, before[7])
        self.assertEqual(runtime._counter_frame, frame)
        self.assertFalse(any(row.get('event') == 25 for row in runtime.trace))

    def test_state36_resumes_existing_target_and_actual_basic_without_replaying_sot(self):
        fixture, runtime = self.fixture()
        before_health = runtime.units['b'].health
        turns = runtime.battle_statistics.player_turn_count
        with patch.object(fixture, 'choose', side_effect=AssertionError('Target was already selected')):
            receipt = fixture.advance(runtime, evaluation=self.observed)
        self.assertEqual(receipt['state'], 36)
        self.assertLess(runtime.units['b'].health, before_health)
        self.assertEqual(runtime.battle_statistics.player_turn_count, turns)
        self.assertFalse(runtime.action_states['a'].awaiting_opening)
        self.assertEqual(runtime.action_states['a'].actions, 1)
        self.assertFalse(any(row.get('event') == 25 for row in runtime.trace))

    def test_missing_wait_observation_rolls_back_all_gameplay(self):
        fixture, runtime = self.fixture()
        before = fixture.snapshot(runtime)
        with self.assertRaises(opening.UnsupportedOpeningRuntime):
            fixture.advance(runtime, evaluation={})
        self.assertEqual(fixture.snapshot(runtime), before)

    def test_state37_runs_inside_real_queued_dispatch_scope(self):
        fixture = death_fixture.NativeDeathRuntimeTests()
        runtime = fixture.runtime()
        fixture.finish(runtime)
        runtime.configure_native_random_state(12345)
        def dispatch(current, state):
            self.assertEqual(state, 37)
            current.continue_death_finished_turn(evaluation=fixture.frame, native_rolls=True)
        result = update.advance_update(runtime, loop_suspended=False, diagnostics_enabled=False,
            process_state=dispatch, stop_before_states=(38,))
        self.assertEqual(result['states'], [37])
        self.assertEqual(runtime.turn_machine.next_state, 38)
        self.assertIsNone(runtime.turn_machine.processing_state)
        self.assertTrue(runtime.round_state.end_reached)
        self.assertFalse(runtime.action_states['b'].awaiting_opening)


if __name__ == '__main__':
    unittest.main()
