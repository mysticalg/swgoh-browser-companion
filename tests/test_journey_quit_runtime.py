import sys
import unittest
from pathlib import Path
from copy import deepcopy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_quit_runtime as quit
import journey_death_callbacks as death
import journey_results as results
import test_native_split_attack_phase as attacks
from test_journey_combat import allow
from test_thermal_combat import ABILITY


class QuitRuntimeTests(unittest.TestCase):
    def profile(self):
        return quit.PveQuitProfile('BattleControllerPveModule', 'BattlePauseNoOpController',
            'NguiTransitionController', 'DG.Tweening.Core.TweenManager', 0, False, True, False)

    def runtime(self,ability=ABILITY):
        r = attacks.SplitNativeAttackTests().runtime()
        allow(r.units['a'], ABILITY, -1, 'special')
        r.units['a'].categories = {'selftag_zamwesell', 'profession_scoundrel'}
        r.configure_native_headless_death_callbacks(death.CallbackMode(1,
            'BattleUnitControllerPvePlayerModule', 'BattleUnitControllerPveOpponentModule',
            1, 'NoOpBattleView', 'HeadlessUnitComponent', 'GameObjectHeadless'),
            {key: dict(summoned=False, transformed=False, active=True) for key in r.units})
        r.configure_native_battle_statistics({key: results.StatisticsUnit(key, key,
            0 if unit.side == 'player' else 1, tuple(sorted(unit.categories))) for key, unit in r.units.items()},
            original_basic_ids={key: attacks.BASIC for key in r.units})
        r.configure_native_unscathed(fresh_units=True)
        for unit in r.units.values():
            unit.combat_type=1;unit.unit_class=0;unit.summoned=False;unit.transformed=False
            for context_id in unit.abilities:unit.cooldowns.setdefault(context_id,0)
        attacks.SplitNativeAttackTests().opening(r)
        r.execute_seeded_native_opening_move('a', ability, r.units['a'].abilities[ability]['tier'], selected='b', evaluation=attacks.frame)
        return r

    def state_inputs(self, runtime):
        from journey_runtime_state import runtime_queries
        from journey_final_state import FactoryEntry
        baseline={id:{key:unit.stats[str(key)] for key in (1,28)} for id,unit in runtime.units.items()}
        orders={id:{kind:tuple(ability for ability,row in unit.abilities.items() if row['kind']==kind) for kind in ('special','unique')} for id,unit in runtime.units.items()}
        queries=runtime_queries(runtime,unit_do_stats=baseline,ability_order=orders,unit_speed_fill_max=1000)
        def entries(side):
            return tuple(FactoryEntry(runtime.units[id],runtime._statistics_unit(id).unit_id,1,0,False,False,False,None,runtime.units[id],runtime.native_unscathed_latches[id]) for id in runtime.native_targeting.members[side])
        return dict(main_players=entries('player'),main_opponents=entries('opponent'),encounter_id='1',battle_data_encounter_id='1',battle_seed=123,player_reinforcements=(),opponent_reinforcements=(),prior_opponent_states=(),queries=queries,pending_operations=())

    def request(self, runtime, **callbacks):
        return quit.request_pve_quit(runtime, self.profile(),
            despawn_all_tweens=callbacks.get('despawn', lambda r: r.trace.append(dict(emptyTweenStateReset=True)) or 0),
            show_fast_transition=callbacks.get('show', lambda r: r.trace.append(dict(fastTransitionRequested=True))))

    def builder(self, runtime, **flags):
        return dict(flags=flags, attempts=dict(runtime.criteria.effects),
            health={key: unit.health for key, unit in runtime.units.items()},
            counterQueue=deepcopy(runtime._counter_frame.queued))

    def test_actual_thermal_attempts_retained_and_genuine_retreat_derived_without_win(self):
        runtime = self.runtime()
        before = deepcopy((runtime.units, runtime.criteria, runtime.native_rng.seed,
            runtime.battle_statistics, runtime.battle_tracking, runtime.move_statistics,
            runtime.action_states, runtime.round_state, runtime._counter_frame))
        receipt = self.request(runtime)
        self.assertEqual(receipt['nativeOutcome'], 2)
        self.assertEqual(receipt['protocolOutcome'], 3)
        self.assertEqual(runtime.turn_machine.status, 1)
        self.assertEqual(runtime.turn_machine.override, 0)
        self.assertEqual(runtime.turn_machine.core_status, 0)
        self.assertEqual(runtime.turn_machine.next_state, 121)
        self.assertTrue(runtime.turn_machine.has_quit)
        self.assertEqual(runtime.criteria.effects['featcounter_bomb_debuff'], 1)
        after = (runtime.units, runtime.criteria, runtime.native_rng.seed,
            runtime.battle_statistics, runtime.battle_tracking, runtime.move_statistics,
            runtime.action_states, runtime.round_state, runtime._counter_frame)
        self.assertEqual(before, after)
        self.assertFalse(runtime.full_encounter_ready)

    def test_pause_and_presentation_request_order_preserves_native_hasquit_write(self):
        runtime = self.runtime(); seen = []
        self.request(runtime, despawn=lambda r: seen.append(('despawn', r.turn_machine.has_quit)) or 0,
            show=lambda r: seen.append(('transition', r.turn_machine.has_quit,
                r.trace[-1]['action'])))
        self.assertEqual(seen, [('despawn', True),
            ('transition', True, 'native no-op pause hide screen')])

    def test_finish_builder_runs_once_and_sender_return_is_not_success(self):
        runtime = self.runtime(); self.request(runtime); calls = []
        def build(r, **flags):
            calls.append('build'); return self.builder(r, **flags)
        def send(prepared, finished, failed):
            calls.append(('send', prepared)); return True
        submission = quit.advance_pve_quit(runtime, self.profile(), finish_builder=build, send_finish=send)
        self.assertTrue(submission.waiting); self.assertFalse(submission.completed)
        self.assertEqual(runtime.turn_machine.next_state, 121)
        self.assertEqual(submission.prepared['flags'], dict(native_outcome=2, protocol_outcome=3,
            submit_results=True, practice_mode=False))
        self.assertEqual(submission.prepared['attempts']['featcounter_bomb_debuff'], 1)
        repeated = quit.advance_pve_quit(runtime, self.profile(), finish_builder=build, send_finish=send)
        self.assertIs(repeated, submission)
        self.assertEqual(len(calls), 2)

    def test_only_observed_finish_callback_advances_to_122(self):
        runtime = self.runtime(); self.request(runtime); callbacks = []
        submission = quit.advance_pve_quit(runtime, self.profile(), finish_builder=self.builder,
            send_finish=lambda prepared, finished, failed: callbacks.append(finished))
        self.assertEqual(runtime.turn_machine.next_state, 121)
        callbacks[0]()
        self.assertEqual(runtime.turn_machine.next_state, 122)
        self.assertFalse(submission.waiting); self.assertTrue(submission.completed)
        self.assertEqual(runtime.criteria.effects['featcounter_bomb_debuff'], 1)

    def test_failure_does_not_turn_into_success_or_resend(self):
        runtime = self.runtime(); self.request(runtime)
        submission = quit.advance_pve_quit(runtime, self.profile(), finish_builder=self.builder,
            send_finish=lambda prepared, finished, failed: failed('server rejected'))
        self.assertEqual(runtime.turn_machine.next_state, 121)
        self.assertFalse(submission.completed); self.assertEqual(submission.error, 'server rejected')
        quit.advance_pve_quit(runtime, self.profile(), finish_builder=lambda *args: self.fail('rebuilt'),
            send_finish=lambda *args: self.fail('resent'))

    def test_unknown_send_exception_preserves_request_identity_and_waits(self):
        runtime = self.runtime(); self.request(runtime)
        def send(*args):
            raise TimeoutError('reply missing')
        submission = quit.advance_pve_quit(runtime, self.profile(), finish_builder=self.builder, send_finish=send)
        self.assertTrue(submission.waiting)
        self.assertIn('unknown', submission.error)
        self.assertEqual(runtime.turn_machine.next_state, 121)
        quit.advance_pve_quit(runtime, self.profile(), finish_builder=lambda *args: self.fail('rebuilt'),
            send_finish=lambda *args: self.fail('resent'))

    def test_pending_ability_or_terminal_status_cannot_be_relabelled_retreat(self):
        for kind in ('pending', 'terminal'):
            runtime = self.runtime()
            if kind == 'pending':
                runtime.native_move_callbacks.performing.append('a')
            else:
                runtime.turn_machine.status = 2
            before = deepcopy((runtime.units, runtime.criteria, runtime.turn_machine, runtime.trace))
            with self.assertRaises(quit.UnsupportedQuit):
                self.request(runtime)
            self.assertEqual((runtime.units, runtime.criteria, runtime.turn_machine, runtime.trace), before)

    def test_presentation_failure_rolls_back_quit_and_resource_state(self):
        runtime = self.runtime(); before = deepcopy((runtime.turn_machine, runtime.units, runtime.criteria, runtime.trace))
        def fail(r):
            raise quit.UnsupportedQuit('presentation adapter unavailable')
        with self.assertRaises(quit.UnsupportedQuit):
            self.request(runtime, show=fail)
        self.assertEqual((runtime.turn_machine, runtime.units, runtime.criteria, runtime.trace), before)

    def test_native_state_guard_matches_all_build_enum_names(self):
        self.assertFalse(quit.is_quitting_state(58))
        self.assertTrue(all(quit.is_quitting_state(value) for value in range(59, 137)))
        self.assertFalse(quit.is_quitting_state(137))
        self.assertFalse(quit.is_quitting_state(-1))

    def test_nonempty_tween_kill_callbacks_cannot_be_silently_skipped(self):
        runtime = self.runtime(); before = deepcopy((runtime.turn_machine, runtime.trace))
        with self.assertRaisesRegex(quit.UnsupportedQuit, 'tween teardown'):
            self.request(runtime, despawn=lambda r: 1)
        self.assertEqual((runtime.turn_machine, runtime.trace), before)


if __name__ == '__main__':
    unittest.main()
