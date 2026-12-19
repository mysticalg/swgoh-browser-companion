from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_lifecycle as lifecycle
import journey_speed_stage as speed


class SpeedStageTests(unittest.TestCase):
    def profile(self, **changes):
        data = dict(view_type='NoOpBattleView', event_dispatch_type='NoOpGameEventDispatch',
                    domain_type='BattleDomainSimulationController',
                    combat_module_type='BattleControllerCombatTypeCharacterModule',
                    spotlight_type='BattleSpotlightNoOpController', unit_go_type='GameObjectHeadless',
                    timer_never_started=True, turn_order_feature_locked=False, is_pvp=False)
        return speed.SpeedStageProfile(**(data | changes))

    def run_stage(self, machine, players, selected, *, profile=None, evaluate=None, order=None):
        seen = []
        if order is None:
            order = speed.NativeTurnOrder(['old'], 7)
        def evaluate_callback(m):
            seen.append(('evaluate', m.current_unit, list(order.items or [])))
            if evaluate:
                evaluate(m)
        def select(items):
            seen.append(('select', list(items), machine.current_unit))
            items.extend(['a', 'b'])
            return selected
        def request(m, state):
            seen.append(('request', state, m.current_unit))
            m.next_state = state
        result = speed.process_unit_speed(profile or self.profile(), machine, players, order,
            evaluate=evaluate_callback, process_speed=select,
            set_turn_order=lambda items: seen.append(('view', list(items), machine.current_unit)),
            send_game_event=lambda event: seen.append(('event', event, machine.current_unit)),
            show_current_messaging=lambda u: seen.append(('message', u.id, machine.current_unit)),
            notify_speed_processed=lambda: seen.append(('domain', machine.current_unit)),
            request_state=request)
        return result, seen, order

    def test_source_callback_order_and_current_unit_write(self):
        m = lifecycle.TurnMachine('previous', status=1)
        u = speed.SpeedStageUnit('actor', 1, False, 0)
        result, seen, order = self.run_stage(m, [u], u)
        self.assertEqual(seen, [('evaluate', 'previous', ['old']), ('select', [], 'previous'),
                               ('view', ['a', 'b'], 'actor'), ('event', 10, 'actor'),
                               ('event', 335, 'actor'), ('message', 'actor', 'actor'),
                               ('domain', 'actor'), ('request', 31, 'actor')])
        self.assertEqual((order.version, m.next_state), (8, 31))
        self.assertFalse(result['resolution'])

    def test_no_living_nonfled_player_forces_defeat_after_evaluation(self):
        m = lifecycle.TurnMachine('previous', status=1)
        units = [speed.SpeedStageUnit('dead', 0, False, 0), speed.SpeedStageUnit('fled', 20, True, 0)]
        result, seen, order = self.run_stage(m, units, None)
        self.assertTrue(result['resolution'])
        self.assertEqual(m.status, 3)
        self.assertEqual(seen, [('evaluate', 'previous', ['old']), ('request', 42, 'previous')])
        self.assertEqual((order.items, order.version), (['old'], 7))

    def test_original_alive_scan_is_not_repeated_after_evaluator(self):
        m = lifecycle.TurnMachine(None, status=1)
        u = speed.SpeedStageUnit('revived', 0, False, 0)
        self.run_stage(m, [u], None, evaluate=lambda machine: setattr(u, 'health', 20))
        self.assertEqual(m.status, 3)

    def test_evaluator_resolution_preserves_current_unit_and_list(self):
        m = lifecycle.TurnMachine('previous', status=1)
        result, seen, order = self.run_stage(m, [], None, evaluate=lambda m: setattr(m, 'status', 2))
        self.assertEqual((m.status, m.current_unit, m.next_state), (2, 'previous', 42))
        self.assertEqual(order.items, ['old'])
        self.assertEqual(len(seen), 2)

    def test_opponent_and_null_selection_keep_domain_boundary(self):
        p = speed.SpeedStageUnit('player', 20, False, 0)
        for selected, expected_events in ((speed.SpeedStageUnit('enemy', 20, False, 1), [11]),
                                          (None, [10, 335])):
            m = lifecycle.TurnMachine('previous', status=1)
            result, seen, order = self.run_stage(m, [p], selected,
                profile=self.profile(turn_order_feature_locked=True), order=speed.NativeTurnOrder())
            self.assertEqual([x[1] for x in seen if x[0] == 'event'], expected_events)
            self.assertFalse(any(x[0] == 'view' for x in seen))
            self.assertEqual(seen[-2], ('domain', result['selected']))
            self.assertEqual(order.version, 1)

    def test_unverified_observer_and_presentation_profiles_are_rejected(self):
        changes = [dict(domain_type='BattleDomainController'), dict(view_type='BattleCharacterView'),
                   dict(spotlight_type='BattleSpotlightController'), dict(timer_never_started=False),
                   dict(extra_speed_observers=('unknown',)), dict(is_pvp=True)]
        for change in changes:
            with self.subTest(change=change), self.assertRaises(speed.UnsupportedSpeedStage):
                self.run_stage(lifecycle.TurnMachine(None, status=1), [], None, profile=self.profile(**change))

    def test_real_headless_domain_requires_explicit_empty_speed_subscribers(self):
        profile = self.profile(domain_type='BattleDomainController', domain_speed_subscribers=())
        actor = speed.SpeedStageUnit('actor', 1, False, 0)
        result, seen, order = self.run_stage(lifecycle.TurnMachine(None, status=1), [actor], actor, profile=profile)
        self.assertTrue(any(row[0] == 'domain' for row in seen))
        with self.assertRaises(speed.UnsupportedSpeedStage):
            self.run_stage(lifecycle.TurnMachine(None, status=1), [], None,
                profile=self.profile(domain_type='BattleDomainController', domain_speed_subscribers=('unknown',)))


if __name__ == '__main__':
    unittest.main()
