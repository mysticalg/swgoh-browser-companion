"""Actual native wait/finish callbacks, controlled five-player AoE checkpoint."""
import time
import unittest
from unittest.mock import patch

from test_journey_combat import unit
from test_seeded_thermal_ability import configure
import coliseum_combat_runtime as runner
import journey_combat as combat
import journey_death_callbacks as deaths
import journey_death_scheduler as scheduler
import journey_lifecycle as lifecycle
import journey_results as results


class SimultaneousNativeDeathTests(unittest.TestCase):
    def runtime(self):
        actors = tuple('player-' + str(index) for index in range(5))
        units = [unit(actor, health=1) for actor in actors] + [unit('boss', 'opponent')]
        for current in units:
            current.unit_class = 0
            current.death_required_for_encounter = True
            current.action_count_min = current.action_count_max = 1
        runtime = configure(combat.CombatRuntime(units))
        runtime.configure_native_targeting(dict(
            player=[dict(id=actor, slot=index, role=1) for index, actor in enumerate(actors)],
            opponent=[dict(id='boss', slot=0, role=1)]), dict(player=4, opponent=4))
        runtime.configure_native_turn_state(lifecycle.TurnMachine('boss', status=1))
        runtime.configure_native_headless_death_callbacks(deaths.CallbackMode(1,
            'BattleUnitControllerPvePlayerModule', 'BattleUnitControllerPveOpponentModule', 1,
            'NoOpBattleView', 'HeadlessUnitComponent', 'GameObjectHeadless'),
            {identity: dict(summoned=False, transformed=False, active=True) for identity in runtime.units})
        runtime.configure_native_battle_statistics({identity: results.StatisticsUnit(identity, identity,
            0 if current.side == 'player' else 1, tuple(current.categories))
            for identity, current in runtime.units.items()})
        runtime.configure_native_death_wait_profiles({identity: scheduler.WaitProfile(.15, .7, True, 0)
                                                    for identity in runtime.units})
        runtime.configure_native_death_frame(now=0)
        # Supply the actual native all-enemy module's post-qualification
        # checkpoint. No death result, finish callback or scheduler is mocked.
        runtime.replay_seeded_effect_checkpoint('specialability_terentatek01_coliseum_damage_all',
            'boss', qualified_targets=actors)
        self.assertEqual(set(runtime.native_character_schedulers), set(actors))
        self.assertTrue(all(runtime.units[actor].health == 0 for actor in actors))
        return runtime, actors

    def test_five_native_finishes_prove_every_order_before_committing(self):
        runtime, actors = self.runtime()
        real_evaluation = runner.evaluation
        def ordinary(current):
            value = real_evaluation(current)
            # This controlled component owns the source-ported ordinary PvE
            # module; the actual CharacterFsm/functional callbacks are shared.
            value['module'] = 'pve'
            return value
        with patch.object(runner, 'evaluation', side_effect=ordinary):
            runner._death_frame(runtime, actors, 1, 1)
            self.assertTrue(all(not runtime.native_character_schedulers[actor].finished for actor in actors))
            started = time.perf_counter()
            runner._death_frame(runtime, actors, 2, 1)
            elapsed = time.perf_counter() - started
        proof = runtime.trace[-1]
        self.assertEqual((len(proof['actors']), proof['orders']), (5, 120))
        self.assertTrue(all(deaths.callbacks_complete(runtime.native_death_units[actor]) for actor in actors))
        self.assertTrue(all(runtime.native_death_units[actor].active is False for actor in actors))
        self.assertEqual({actor: sum(row.get('event') == 21 and row.get('recipient') == actor
                                   for row in runtime.trace) for actor in actors},
                         {actor: 1 for actor in actors})
        self.assertEqual(runtime.turn_machine.status, 3)
        self.assertEqual(runtime.turn_machine.immediate_state, 42)
        self.assertFalse(runtime._pending_death_lifecycle())
        print('Five native death callbacks: 120 exact schedules in %.3fs' % elapsed)

    def test_six_real_waits_advance_but_unknown_callback_set_remains_atomic(self):
        runtime, actors = self.runtime()
        runtime.units['boss'].health = 0
        runtime.deaths['boss'] = combat.DeathLatch(actors[0], 'controlled-checkpoint', ())
        runtime.start_native_character_death('boss', now=0, native_rolls=True)
        pending = actors + ('boss',)
        runner._death_frame(runtime, pending, 1, 1)
        self.assertTrue(all(runtime.native_character_schedulers[actor].state == 'Play Death Fade'
                            for actor in pending))
        before = runner._gameplay_checkpoint(runtime)
        with self.assertRaisesRegex(runner.UnsupportedColiseumRuntime, 'bounded to five'):
            runner._death_frame(runtime, pending, 2, 1)
        self.assertEqual(runner._gameplay_checkpoint(runtime), before)


if __name__ == '__main__':
    unittest.main()
