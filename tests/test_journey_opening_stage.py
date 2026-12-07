from dataclasses import replace
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_opening_stage as opening
import journey_lifecycle as lifecycle
import journey_turns as turns


class OpeningStageTests(unittest.TestCase):
    def profile(self, **changes):
        data = dict(layout_type='BattleLayout', view_type='NoOpBattleView',
            event_dispatch_type='NoOpGameEventDispatch', timer_never_started=True,
            combat_module_type='BattleControllerCombatTypeCharacterModule', combat_type=1,
            quality_level_count=1, render_actor_turn=True,
            multi_marker_logging=False, relic_delta_enabled=False,
            era_delta_enabled=False, attempted_to_reset_lock=False)
        return opening.OpeningStageProfile(**(data | changes))

    def unit(self, key='actor', **changes):
        data = dict(id=key, owner=0, unit_class=0, health=10, fled=False,
            action_min=1, action_max=1, suppress_death_sequence=False,
            bonus_moves_given={'basic': 7}, queued_moves=['old'],
            speed_fill=1000.0, speed_overflow=4.0)
        return opening.OpeningUnit(**(data | changes))

    def fixture(self, **changes):
        unit = self.unit(**changes)
        machine = lifecycle.TurnMachine(unit.id, status=1)
        context = opening.OpeningContext(unit, [unit])
        actions = {unit.id: turns.ActionState(unit.id, actions=4, maximum=7,
            move_state=2, queued=1, awaiting_opening=False)}
        return machine, context, actions

    def test_standard_pan_is_synchronous_but_leader_phase_retains_actual_callback(self):
        machine, context, _ = self.fixture()
        seen = []
        callbacks = []
        def leader(delay, finish):
            seen.append(('leader', delay))
            callbacks.append(finish)
        def request(state, next_state):
            seen.append(('request', next_state))
            state.next_state = next_state
        kwargs = dict(encounter_start_leader_delay=.2, perform_leader_phase=leader,
            send_game_event=lambda n: seen.append(('event', n)), request_state=request)
        first = opening.prelude_state(self.profile(), machine, context, 31, 0, **kwargs)
        self.assertFalse(first.pending)
        phase = opening.prelude_state(self.profile(), machine, context, 32, 0, **kwargs)
        self.assertTrue(phase.pending)
        self.assertEqual(machine.next_state, 32)
        self.assertEqual(seen[1], ('leader', 0.20000000298023224))
        # A callback captures the source state, not the machine's later value.
        machine.next_state = 99
        callbacks[0]()
        self.assertFalse(phase.pending)
        self.assertEqual(machine.next_state, 33)
        opening.prelude_state(self.profile(), machine, context, 33, 0, **kwargs)
        self.assertEqual(seen[-2:], [('event', 7), ('request', 34)])

    def test_later_leader_phase_passes_zero_without_using_missing_first_delay(self):
        machine, context, _ = self.fixture()
        seen = []
        result = opening.prelude_state(self.profile(), machine, context, 32, 12,
            encounter_start_leader_delay=None,
            perform_leader_phase=lambda delay, finish: (seen.append(delay), finish()),
            send_game_event=lambda _: None,
            request_state=lambda state, n: seen.append(n))
        self.assertEqual(seen, [0.0, 33])
        self.assertFalse(result.pending)

    def run_start(self, machine, context, actions, *, on_condition=None,
                  on_target=None, on_active=None, on_auto=None, draw=0):
        seen = []
        round_state = turns.RoundState(counter_pending=False, end_reached=True)
        def active(value):
            seen.append(('active', value, round_state.end_reached))
            if on_active:
                on_active()
        def auto():
            seen.append(('auto', round_state.end_reached, round_state.counter_pending))
            if on_auto:
                on_auto()
            return 1
        def statistics(actor):
            seen.append(('stats', actor.id,
                [dict(unit.bonus_moves_given) for unit in context.all_units],
                actions[actor.id].actions))
        def rng(bound):
            actor = context.current_unit
            seen.append(('rng', bound, actions[actor.id].actions,
                actions[actor.id].move_state, actions[actor.id].awaiting_opening,
                list(actor.queued_moves)))
            return draw
        def condition(event, actor):
            seen.append(('condition', event, actor.id, actions[actor.id].maximum))
            if on_condition:
                on_condition(actor, machine)
        def target(actor):
            seen.append(('target', actor.id, actor.health))
            if on_target:
                return on_target(actor)
            return 'enemy'
        def trigger():
            seen.append(('trigger', context.current_unit.id, context.current_unit.enemy_target))
        def request(state, value):
            seen.append(('request', value))
            state.next_state = value
        receipt = opening.start_unit_turn(self.profile(), machine, round_state,
            context, actions, set_active_unit_stunned=active, read_auto_status=auto,
            show_actor_turn=lambda actor, manual: seen.append(('view', actor.id, manual)),
            record_turn_statistics=statistics, next_int=rng,
            dispatch_condition=condition, calculate_current_target=target,
            trigger_turn_started=trigger, request_state=request)
        return receipt, seen, round_state

    def test_ready_draw_and_real_sot_precede_targeting_and_move_boundary(self):
        machine, context, actions = self.fixture(action_min=2, action_max=4)
        dead = self.unit('dead', health=0, queued_moves=[], bonus_moves_given={'x': 8})
        context.all_units.append(dead)
        receipt, seen, state = self.run_start(machine, context, actions, draw=2)
        self.assertEqual([row[0] for row in seen],
            ['active', 'auto', 'view', 'stats', 'rng', 'condition', 'target', 'trigger'])
        self.assertEqual(seen[0], ('active', False, True))
        self.assertEqual(seen[1], ('auto', False, True))
        self.assertEqual(seen[3], ('stats', 'actor', [{}, {}], 4))
        self.assertEqual(seen[4], ('rng', 3, 0, 0, True, []))
        self.assertEqual(seen[5], ('condition', 25, 'actor', 4))
        self.assertEqual(context.current_unit.enemy_target, 'enemy')
        self.assertEqual(receipt['maximum'], 4)
        self.assertEqual(receipt['boundary'], 'TriggerTurnStarted')
        self.assertEqual(machine.next_state, 0)  # No fabricated State35.
        self.assertFalse(state.end_reached)
        self.assertTrue(state.counter_pending)

    def test_bound_one_still_draws_and_sot_death_requests_real_wait_or_suppression(self):
        for suppressed, expected in ((False, 36), (True, 37)):
            with self.subTest(suppressed=suppressed):
                machine, context, actions = self.fixture(suppress_death_sequence=suppressed)
                def kill(actor, state):
                    actor.health = 0
                receipt, seen, _ = self.run_start(machine, context, actions, on_condition=kill)
                self.assertEqual(seen[4], ('rng', 1, 0, 0, True, []))
                self.assertIn(('target', 'actor', 0), seen)
                self.assertEqual(seen[-1], ('request', expected))
                self.assertEqual(receipt['requestedState'], expected)
                self.assertFalse(any(row[0] == 'trigger' for row in seen))

    def test_terminal_sot_death_keeps_no_new_wait_request(self):
        for status, override in ((2, 0), (3, 0), (4, 0), (1, 2), (1, 3), (1, 4)):
            machine, context, actions = self.fixture()
            def kill(actor, state):
                actor.health = 0
                state.status, state.override = status, override
            receipt, seen, _ = self.run_start(machine, context, actions, on_condition=kill)
            self.assertEqual(receipt['boundary'], 'terminal-death')
            self.assertFalse(any(row[0] in ('trigger', 'request') for row in seen))

    def test_actor_capture_occurs_after_auto_before_sot_and_target_callback(self):
        machine, context, actions = self.fixture()
        second = self.unit('second')
        context.all_units.append(second)
        actions['second'] = turns.ActionState('second')
        def select_second():
            context.current_unit = second
            machine.current_unit = second.id
        receipt, seen, _ = self.run_start(machine, context, actions, on_auto=select_second)
        self.assertEqual(seen[2], ('view', 'second', False))
        self.assertIn(('condition', 25, 'second', 1), seen)
        self.assertEqual(second.enemy_target, 'enemy')
        self.assertIsNone(context.all_units[0].enemy_target)

    def test_automatic_trigger_still_queries_manual_eligibility_and_resets_before_move(self):
        machine, context, _ = self.fixture()
        seen = []
        def notify(actor):
            seen.append(('notify', actor.speed_fill, actor.speed_overflow))
        def move():
            seen.append(('move', context.current_unit.speed_fill, context.current_unit.speed_overflow))
        result = opening.trigger_opening_turn(self.profile(), machine, context,
            read_auto_status=lambda: (seen.append('auto') or 1),
            manual_turn_eligible=lambda: (seen.append('eligible') or True),
            is_stunned=lambda _: self.fail('auto branch must not query paralysis here'),
            start_ability_select=lambda: self.fail('not manual'),
            notify_speed=notify, start_player_move=move)
        self.assertEqual(seen, ['auto', 'eligible', ('notify', 0.0, 4.0), ('move', 0.0, 0.0)])
        self.assertEqual(result, 'opening-move')

    def test_manual_living_unstunned_branch_keeps_fill_and_waits_for_real_selection(self):
        machine, context, _ = self.fixture()
        seen = []
        result = opening.trigger_opening_turn(self.profile(), machine, context,
            read_auto_status=lambda: 0, manual_turn_eligible=lambda: True,
            is_stunned=lambda actor: (seen.append(('stun', actor.id)) or False),
            start_ability_select=lambda: seen.append('select'),
            notify_speed=lambda _: self.fail('manual selection must not reset fill'),
            start_player_move=lambda: self.fail('manual selection is pending'))
        self.assertEqual(seen, [('stun', 'actor'), 'select'])
        self.assertEqual(result, 'manual-selection')
        self.assertEqual(context.current_unit.speed_fill, 1000.0)

    def test_speed_notification_reloads_actual_current_before_overflow_reset(self):
        machine, context, _ = self.fixture()
        old = context.current_unit
        second = self.unit('second', speed_fill=8.0, speed_overflow=9.0)
        context.all_units.append(second)
        def replace_current(actor):
            context.current_unit = second
            machine.current_unit = second.id
        opening.trigger_opening_turn(self.profile(), machine, context,
            read_auto_status=lambda: 1, manual_turn_eligible=lambda: False,
            is_stunned=lambda _: False, start_ability_select=lambda: None,
            notify_speed=replace_current, start_player_move=lambda: None)
        self.assertEqual((old.speed_fill, old.speed_overflow), (0.0, 4.0))
        self.assertEqual((second.speed_fill, second.speed_overflow), (8.0, 0.0))

    def test_dead_opening_clears_awaiting_before_actual_evaluator(self):
        machine, context, actions = self.fixture(health=0)
        actions['actor'] = replace(actions['actor'], awaiting_opening=True)
        state = turns.RoundState()
        seen = []
        def evaluate():
            seen.append(('evaluate', state.move_started, machine.last_unit,
                actions['actor'].awaiting_opening))
            return 'real evaluator receipt'
        result = opening.start_player_opening_move(self.profile(), machine, state,
            context, actions, hide_current_messaging=lambda: seen.append(('hide', state.move_started)),
            start_ability_view=lambda: seen.append(('view', machine.last_unit)),
            is_stunned=lambda _: self.fail('dead actor never queries paralysis'),
            do_move=lambda *_: self.fail('dead actor cannot execute an ability'),
            send_game_event=lambda _: self.fail('dead actor does not emit performed-move event'),
            evaluate_turn=evaluate)
        self.assertEqual(seen, [('hide', True), ('view', None), ('evaluate', True, 'actor', False)])
        self.assertEqual(result, 'real evaluator receipt')

    def test_real_input_provider_owns_move_and_perform_opening_latch(self):
        for owner, move_type, expected in ((0, 0, [5]), (0, 1, [6]), (1, 1, [])):
            machine, context, actions = self.fixture(owner=owner)
            actions['actor'] = replace(actions['actor'], awaiting_opening=True)
            state, events, calls = turns.RoundState(), [], []
            def do_move(actor, notify):
                calls.append((actor.id, actions['actor'].awaiting_opening))
                # A genuine provider executes PerformOpeningMove, including
                # its latch write; the wrapper must not do this prematurely.
                actions['actor'] = replace(actions['actor'], awaiting_opening=False)
                notify(move_type)
                return 'actual ability receipt'
            receipt = opening.start_player_opening_move(self.profile(), machine, state,
                context, actions, hide_current_messaging=lambda: None,
                start_ability_view=lambda: None, is_stunned=lambda _: False,
                do_move=do_move, send_game_event=events.append,
                evaluate_turn=lambda: self.fail('provider owns normal move completion'))
            self.assertEqual(calls, [('actor', True)])
            self.assertEqual(events, expected)
            self.assertEqual(receipt, 'actual ability receipt')

    def test_actual_profile_and_functional_callbacks_are_mandatory(self):
        machine, context, _ = self.fixture()
        for changes in (dict(layout_type='inferred'), dict(view_type='renderer absent'),
                dict(combat_type=2), dict(combat_module_type='inferred'),
                dict(timer_never_started=False), dict(quality_level_count=2),
                dict(relic_delta_enabled=True), dict(multi_marker_logging=True),
                dict(attempted_to_reset_lock=True)):
            with self.subTest(changes=changes):
                with self.assertRaises(opening.UnsupportedOpeningStage):
                    opening.prelude_state(self.profile(**changes), machine, context, 31, 0,
                        encounter_start_leader_delay=0, perform_leader_phase=lambda *_: None,
                        send_game_event=lambda _: None, request_state=lambda *_: None)
        context.current_unit.unit_class = 1
        with self.assertRaises(opening.UnsupportedOpeningStage):
            opening.prelude_state(self.profile(), machine, context, 31, 0,
                encounter_start_leader_delay=0, perform_leader_phase=lambda *_: None,
                send_game_event=lambda _: None, request_state=lambda *_: None)


if __name__ == '__main__':
    unittest.main()
