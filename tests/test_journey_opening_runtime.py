import sys
import unittest
from pathlib import Path
from copy import deepcopy
from dataclasses import replace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_combat as combat
import journey_lifecycle as lifecycle
import journey_opening_stage as stage
import journey_opening_runtime as opening
import journey_reactions as reactions
import journey_target_selection as targets
import journey_move_finish as move_finish
from journey_rng import JavaRandom
import test_native_statistics_runtime as statistics_fixture


class OpeningRuntimeTests(unittest.TestCase):
    def profile(self):
        return stage.OpeningStageProfile('BattleLayout', 'NoOpBattleView',
            'NoOpGameEventDispatch', 'BattleControllerCombatTypeCharacterModule',
            1, True, 1, True, False, False, False, False)

    def fixture(self, state=34):
        runtime = statistics_fixture.NativeStatisticsRuntimeTests().runtime()
        runtime.configure_native_move_callbacks(move_finish.OrdinaryPveSpecialProfile(
            'BattleUnitControllerPvePlayerModule', 'BattleUnitControllerPveOpponentModule', 'NoOpAudioSystem'),
            move_finish.FreshAbilityObservers(True, 0, 0))
        for unit in runtime.units.values():
            unit.unit_class = 0
            unit.death_required_for_encounter = True
        runtime.units['a'].speed_fill = 1000
        runtime.units['a'].speed_overflow = 7
        runtime.configure_native_turn_state(lifecycle.TurnMachine('a', status=1, next_state=state))
        opening.configure_opening_runtime(runtime, targets={key: None for key in runtime.units},
            queues={key: [] for key in runtime.units}, all_unit_version=2)
        runtime.round_state.started = True
        return runtime

    def evaluation(self, runtime):
        return dict(views={key: lifecycle.ViewState(False) for key in runtime.units},
            module='pve', time_ran_out=False, portrait_animating=False,
            encounter_over=False, is_pvp=False, prevent_before_move=False, check_queues=True)

    def choose(self, runtime, actor):
        # Genuine supported native RANDOM target algorithm over the actual
        # opposing controllers. Singleton controller path consumes no draw.
        pool = [unit for unit in runtime.units.values() if unit.side != runtime.units[actor].side]
        rng = JavaRandom(11)
        return targets.calculate_and_set(pool, tactic=0, hooks=targets.TargetHooks(
            stat=lambda unit, stat: unit.stat(stat),
            get_current=lambda: runtime.units.get(runtime.native_opening_targets[actor]),
            set_current=lambda value: runtime.native_opening_targets.__setitem__(actor, value.id)),
            targeting_rng=rng).id

    def move(self, runtime, actor, on_move_type):
        # Explicit chosen native basic graph, not a default/fallback AI choice.
        runtime.execute_seeded_native_opening_move(actor, 'basicability_zaalbar', 5,
            runtime.native_opening_targets[actor], evaluation=self.evaluation)
        on_move_type(0)

    def advance(self, runtime, **changes):
        kwargs = dict(auto_status=1, encounter_start_leader_delay=.2,
            suppress_death_by_unit={key: False for key in runtime.units},
            leader_contexts=(), calculate_target=self.choose, move_provider=self.move,
            evaluation=self.evaluation, spotlight_type='BattleSpotlightNoOpController')
        kwargs.update(changes)
        return opening.advance_opening_state(runtime, self.profile(), **kwargs)

    def snapshot(self, runtime):
        return deepcopy((runtime.units, runtime.action_states, runtime.round_state,
            runtime.turn_machine, runtime.trace, runtime.native_rng.seed,
            runtime.criteria, runtime.battle_statistics, runtime.battle_tracking,
            runtime.native_opening_targets, runtime.native_opening_queues))

    def test_real_prelude_states_request_next_and_do_not_skip_any_state(self):
        runtime = self.fixture(31)
        for current, expected in ((31, 32), (32, 33), (33, 34)):
            receipt = self.advance(runtime)
            self.assertEqual((receipt['state'], receipt['nextState']), (current, expected))
            self.assertEqual(runtime.turn_machine.next_state, expected)
        self.assertEqual(runtime.battle_statistics.player_turn_count, 0)
        self.assertTrue(any(row.get('eventId') == 7 for row in runtime.trace))

    def test_ignored_or_unexecuted_active_leader_does_not_become_empty_phase(self):
        runtime = self.fixture(32)
        runtime.initialization_blockers = ['native-unit unverified leader selection: leaderability']
        before = self.snapshot(runtime)
        with self.assertRaisesRegex(opening.UnsupportedOpeningRuntime, 'leader graph'):
            self.advance(runtime)
        self.assertEqual(self.snapshot(runtime), before)
        runtime.initialization_blockers = []
        with self.assertRaisesRegex(opening.UnsupportedOpeningRuntime, 'leader execution'):
            self.advance(runtime, leader_contexts=(('a', 'leaderability', 0),))

    def test_functional_leader_executor_must_complete_exactly_once(self):
        runtime = self.fixture(32)
        def executor(shadow, contexts, delay, done):
            shadow.trace.append(dict(actualLeader=contexts[0][1], delay=delay)); done()
        self.advance(runtime, leader_contexts=(('a', 'leader', 0),), perform_leader_phase=executor)
        self.assertEqual(runtime.turn_machine.next_state, 33)
        runtime = self.fixture(32); before = self.snapshot(runtime)
        with self.assertRaisesRegex(opening.UnsupportedOpeningRuntime, 'asynchronous'):
            self.advance(runtime, leader_contexts=(('a', 'leader', 0),), perform_leader_phase=lambda *args: None)
        self.assertEqual(self.snapshot(runtime), before)

    def test_start_turn_connects_real_rng_statistics_target_and_native_basic_damage(self):
        runtime = self.fixture()
        receipt = self.advance(runtime)
        self.assertEqual(receipt['state'], 34)
        self.assertEqual(receipt['nextState'], 35)
        self.assertEqual(runtime.native_opening_targets['a'], 'b')
        self.assertEqual(runtime.battle_statistics.turn_counts, {'native-unit-a': 1})
        self.assertEqual(runtime.battle_tracking.best_category_turn_streaks, {'native-category-a': 1})
        self.assertEqual(runtime.round_state.turn_owner, 'a')
        self.assertEqual((runtime.units['a'].speed_fill, runtime.units['a'].speed_overflow), (0, 0))
        self.assertLess(runtime.units['b'].health, 10000)
        draws = [row for row in runtime.trace if row.get('kind') == 'actionBudget']
        self.assertEqual([(row['bound'], row['roll']) for row in draws], [(1, 0)])
        self.assertNotEqual(draws[0]['stateBefore'], draws[0]['stateAfter'])
        self.assertFalse(runtime.full_encounter_ready)

    def test_stunned_actor_does_not_call_move_provider_but_runs_real_evaluator(self):
        runtime = self.fixture()
        runtime.units['a'].base_tags.add('paralysis_debuff'); runtime.units['a'].refresh_tags()
        receipt = self.advance(runtime, move_provider=lambda *args: self.fail('stunned actor moved'))
        self.assertEqual(receipt['nextState'], 35)
        self.assertFalse(runtime.action_states['a'].awaiting_opening)
        self.assertTrue(runtime.round_state.move_started)
        self.assertTrue(runtime._counter_frame.window)
        self.assertEqual(runtime._counter_frame.actor, 'a')
        self.assertEqual(runtime.units['b'].health, 10000)

    def test_dead_actor_requests_death_wait_not_an_invented_move_or_counter(self):
        for suppressed, expected in ((False, 36), (True, 37)):
            runtime = self.fixture(); runtime.units['a'].health = 0; runtime.units['a'].alive = False
            receipt = self.advance(runtime, suppress_death_by_unit={'a': suppressed, 'b': False},
                move_provider=lambda *args: self.fail('dead actor moved'))
            self.assertEqual(receipt['requestedState'], expected)
            self.assertEqual(runtime.turn_machine.next_state, expected)
            self.assertEqual(runtime.battle_statistics.player_turn_count, 1)

    def test_late_unsupported_move_rolls_back_rng_stats_fields_and_effects(self):
        runtime = self.fixture(); before = self.snapshot(runtime)
        def unsupported(shadow, actor, notify):
            shadow.units['b'].health = 1
            raise combat.UnsupportedCombat('unsupported actual move')
        with self.assertRaisesRegex(combat.UnsupportedCombat, 'unsupported actual'):
            self.advance(runtime, move_provider=unsupported)
        self.assertEqual(self.snapshot(runtime), before)

    def test_transactional_provider_replacement_does_not_leave_helper_views_stale(self):
        runtime = self.fixture()
        def nested(shadow, actor, notify):
            copied = shadow._copy()
            self.move(copied, actor, notify)
            shadow.__dict__.update(copied.__dict__)
        self.advance(runtime, move_provider=nested)
        self.assertEqual(runtime.turn_machine.next_state, 35)
        self.assertLess(runtime.units['b'].health, 10000)
        self.assertEqual(runtime.action_states['a'].move_state, 2)

    def test_missing_queue_class_and_statistics_evidence_are_guarded(self):
        for change in ('queue', 'class', 'statistics'):
            runtime = self.fixture(); before = self.snapshot(runtime)
            if change == 'queue':
                del runtime.native_opening_queues
            elif change == 'class':
                runtime.units['a'].unit_class = None
            else:
                runtime.battle_tracking = None
            with self.assertRaises((opening.UnsupportedOpeningRuntime, stage.UnsupportedOpeningStage)):
                self.advance(runtime)


if __name__ == '__main__':
    unittest.main()
