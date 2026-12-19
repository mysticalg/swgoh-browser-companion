import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_death_callbacks as death


class DeathCallbacksTests(unittest.TestCase):
    def mode(self, **changes):
        values = dict(factory_flags=1,
                      player_module='BattleUnitControllerPvePlayerModule',
                      opponent_module='BattleUnitControllerPveOpponentModule',
                      combat_type=1, view_type='NoOpBattleView',
                      unit_component_type='HeadlessUnitComponent',
                      unit_go_type='GameObjectHeadless')
        return death.CallbackMode(**(values | changes))

    def unit(self, owner=1):
        return death.UnitCallbacks('enemy', owner, False, False, True)

    def test_native_observers_and_active_write_have_meaningful_order(self):
        unit = self.unit()
        stats = death.DeathStatistics()
        seen = []
        def grouped(u):
            seen.append(('grouped', stats.unit_deaths[u.id], u.active))
        death.death_started(self.mode(), unit, record_statistics=stats.unit_died,
                            grouped_conditions=grouped)
        def own(u):
            seen.append(('own', u.headless_state, u.active))
        def fsm(u):
            seen.append(('fsm', u.finished_complete, u.idle_evaluated))
        def idle(u):
            seen.append(('idle', u.finished_complete, u.idle_evaluated))
        death.death_finished(self.mode(), unit, own_death=own,
                             fsm_finished=fsm, evaluate_idle=idle)
        self.assertEqual(seen, [('grouped', 1, True), ('own', 2, False),
                                ('fsm', False, False), ('idle', False, False)])
        self.assertTrue(death.callbacks_complete(unit))

    def test_native_statistics_are_opponent_only_with_int32_wrap(self):
        stats = death.DeathStatistics(2147483647, {'enemy': 2147483647})
        stats.unit_died(self.unit(0))
        self.assertEqual(stats.current_enemy_deaths_per_turn, 2147483647)
        stats.unit_died(self.unit())
        self.assertEqual(stats.current_enemy_deaths_per_turn, -2147483648)
        self.assertEqual(stats.unit_deaths['enemy'], -2147483648)

    def test_no_missing_functional_callback_or_unverified_mode_is_admitted(self):
        modes = [self.mode(factory_flags=0), self.mode(factory_flags=2), self.mode(factory_flags=17),
                 self.mode(factory_flags=True), self.mode(combat_type=2),
                 self.mode(player_module='BattleUnitControllerRaidPlayerModule'),
                 self.mode(view_type='BattleCharacterView'),
                 self.mode(unit_component_type='UnitComponent'),
                 self.mode(unit_go_type='GameObjectProxy'),
                 self.mode(extra_started_subscribers=('unknown',))]
        for mode in modes:
            with self.subTest(mode=mode), self.assertRaises(death.UnsupportedDeathCallbacks):
                death.death_started(mode, self.unit(), record_statistics=lambda u: None,
                                    grouped_conditions=lambda u: None)
        with self.assertRaises(death.UnsupportedDeathCallbacks):
            death.death_started(self.mode(), self.unit(), record_statistics=None,
                                grouped_conditions=lambda u: None)

    def test_next_turn_and_finalization_record_previous_turn_without_losing_totals(self):
        stats = death.DeathStatistics(4, {'enemy': 9}, 3)
        stats.turn_started()
        self.assertEqual((stats.current_enemy_deaths_per_turn, stats.most_enemy_deaths_per_turn), (0, 4))
        self.assertEqual(stats.unit_deaths, {'enemy': 9})
        stats.current_enemy_deaths_per_turn = 2
        stats.finalize()
        self.assertEqual((stats.current_enemy_deaths_per_turn, stats.most_enemy_deaths_per_turn), (0, 4))

    def test_callback_failure_does_not_mark_completed(self):
        unit = self.unit()
        death.death_started(self.mode(), unit, record_statistics=lambda u: None,
                            grouped_conditions=lambda u: None)
        def fail(u):
            raise RuntimeError('unimplemented reaction')
        with self.assertRaises(RuntimeError):
            death.death_finished(self.mode(), unit, own_death=fail,
                                 fsm_finished=lambda u: None, evaluate_idle=lambda u: None)
        self.assertFalse(death.callbacks_complete(unit))
        self.assertFalse(unit.idle_evaluated)

    def test_cannot_skip_or_duplicate_callback_boundaries(self):
        unit = self.unit()
        noop = lambda u: None
        with self.assertRaises(death.UnsupportedDeathCallbacks):
            death.death_finished(self.mode(), unit, own_death=noop,
                                 fsm_finished=noop, evaluate_idle=noop)
        death.death_started(self.mode(), unit, record_statistics=noop,
                            grouped_conditions=noop)
        with self.assertRaises(death.UnsupportedDeathCallbacks):
            death.death_started(self.mode(), unit, record_statistics=noop,
                                grouped_conditions=noop)

    def test_summon_cleanup_requires_real_implementation(self):
        unit = self.unit()
        unit.summoned = True
        with self.assertRaises(death.UnsupportedDeathCallbacks):
            death.death_started(self.mode(), unit, record_statistics=lambda u: None,
                                grouped_conditions=lambda u: None)


if __name__ == '__main__':
    unittest.main()
