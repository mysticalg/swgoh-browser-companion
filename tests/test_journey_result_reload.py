"""Retained concrete native capture objects stay valid across idle reloads."""
from dataclasses import FrozenInstanceError, replace
import importlib
from types import SimpleNamespace
import unittest

from test_coliseum_upgrades import setUpModule
import test_journey_encounter_route_runtime as route_fixture
import test_journey_final_state as state_fixture
import journey_encounter_end_runtime as ending
import journey_encounter_route_runtime as routing
import journey_final_state as state
import journey_finish_request as finish
import journey_quit_runtime as quitting
import journey_results as results
import journey_statistics_capture as capture


class NativeResultReload(unittest.TestCase):
    def test_result_owners_keep_concrete_instances_inheritance_and_error_aliases(self):
        names = ('EncounterEndedRecord', 'RecordController', 'StatisticsUnit',
            'UnitStatistics', 'CategoryStatistics', 'BattleStatistics',
            'FinalUnitObservation', 'ScalarStatistics')
        original = {name: getattr(results, name) for name in names}
        error = results.UnsupportedResult
        player = results.StatisticsUnit('a', 'native-a', 0, ('rebel',))
        enemy = results.StatisticsUnit('b', 'native-b', 1, ())
        statistics = results.BattleStatistics()
        old_method = type(statistics).damage_applied
        importlib.reload(results)
        self.assertIs(results.UnsupportedResult, error)
        for name, retained in original.items():
            self.assertIs(getattr(results, name), retained)
        self.assertIsNot(results.BattleStatistics.damage_applied, old_method)
        statistics.damage_applied(player, enemy, 12.5, True)
        self.assertEqual(statistics.unit_stats['a'].damage_dealt, 12.5)
        self.assertIsInstance(results.CategoryStatistics(), original['UnitStatistics'])
        self.assertEqual(replace(player, categories=()).categories, ())
        with self.assertRaises(FrozenInstanceError):player.extra = True
        with self.assertRaises(error):results.native_outcome(True, 0)

    def test_actual_feature_reload_keeps_capture_state_and_finish_profiles_concrete(self):
        unit = state_fixture.FinalBattleStateTests().unit()
        battle = state.NativeBattleState('1', '1', 123, (), (unit,), (unit,))
        before = battle.proto(battle_type=1, won=False, pending_operations=())
        inputs = capture.CaptureInputs(('a',), 1, 0, 0, {}, ())
        profile = ending.PveFinishProfile('BattleControllerPveModule', 'NoOpBattleView', 1, False)
        quit_profile = quitting.PveQuitProfile('BattleControllerPveModule', 'BattlePauseNoOpController',
            'NguiTransitionController', 'DG.Tweening.Core.TweenManager', 0, False, True, False)
        modules = ((state, ('NativeUnitState', 'NativeBattleState', 'UnscathedLatch', 'FactoryEntry', 'StateQueries')),
            (capture, ('CaptureInputs',)), (ending, ('PveFinishProfile',)),
            (quitting, ('PveQuitProfile', 'QuitSubmission')),
            (finish, ('RetreatInputs', 'TerminalFinishInputs', 'TerminalFinishPreview')))
        identities = [(module, name, getattr(module, name)) for module, names in modules for name in names]
        error = results.UnsupportedResult
        import actions
        importlib.reload(actions)
        for module, name, retained in identities:self.assertIs(getattr(module, name), retained)
        self.assertIsInstance(inputs, capture.CaptureInputs)
        self.assertEqual(battle.proto(battle_type=1, won=False, pending_operations=()), before)
        profile.validate();quit_profile.validate()
        with self.assertRaises(FrozenInstanceError):unit.extra = True
        with self.assertRaises(error):capture.capture_statistics(None, SimpleNamespace())
        fixture = route_fixture.EncounterRouteRuntimeTests()
        runtime = fixture.runtime(); options = fixture.options(1)
        options['finish_profile'] = profile
        routed = routing.advance_encounter_route(runtime, **options)
        self.assertEqual((routed['nextState'], routed['encounterId']), (50, '2'))


if __name__ == '__main__':unittest.main()
