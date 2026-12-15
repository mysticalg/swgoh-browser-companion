"""Actual queued self bonus and onFinish FIFO; explicit component checkpoints."""
from copy import deepcopy
from dataclasses import replace
import importlib
import unittest

from test_coliseum_upgrades import setUpModule
from test_journey_combat import allow
import test_journey_bonus_runtime as fixtures
import journey_bonus_runtime as bonus
import journey_combat as combat


class NativeBonusQueue(unittest.TestCase):
    def runtime(self):
        runtime, parent = fixtures.BonusRuntimeTests().runtime()
        runtime.configure_native_bonus_moves({identity: dict(enemy=None, ally=None) for identity in runtime.units},
            select_enemy=lambda current, actor: 'enemy', before_move=lambda current, actor: None,
            finish_evaluate=lambda current: None)
        runtime.action_states['caller'] = replace(runtime.action_states['caller'],
            actions=1, maximum=1, move_state=1)
        return runtime, parent

    def queue(self, runtime, parent, ally='caller'):
        return bonus.perform_bonus_move(runtime, 'caller', 'enemy', ally,
            parent_tape=parent, finish_evaluate=lambda: None)

    def test_performing_self_bonus_only_increments_max_and_enqueues_supplied_pointers(self):
        runtime, parent = self.runtime()
        seed = runtime.native_rng.seed
        targets = deepcopy(runtime.native_selected_targets)
        health = runtime.units['enemy'].health
        self.assertFalse(self.queue(runtime, parent))
        action = runtime.action_states['caller']
        self.assertEqual((action.actions, action.maximum, action.move_state, action.queued), (1, 2, 1, 1))
        self.assertEqual(runtime.native_bonus_move_queues['caller'], [bonus.QueuedBonusMove('enemy', 'caller')])
        self.assertEqual(runtime.move_statistics.out_of_turn_moves, 1)
        self.assertEqual(runtime.native_rng.seed, seed)
        self.assertEqual(runtime.native_selected_targets, targets)
        self.assertEqual(runtime.units['enemy'].health, health)
        self.assertEqual(runtime.criteria.abilities, {})

    def test_onfinish_drains_two_real_basics_fifo_with_fresh_shared_rng_prepasses(self):
        runtime, parent = self.runtime()
        self.queue(runtime, parent, 'caller')
        self.queue(runtime, parent, 'assistant')
        runtime.action_states['caller'] = replace(runtime.action_states['caller'], move_state=2)
        seed = runtime.native_rng.seed
        finished = []
        bonus.continue_queued_move(runtime, 'caller', parent_tape=parent,
                                  finish_evaluate=lambda: finished.append(True))
        action = runtime.action_states['caller']
        self.assertEqual((action.actions, action.maximum, action.move_state, action.queued), (3, 3, 2, 0))
        self.assertEqual(runtime.criteria.abilities[fixtures.BASIC], 2)
        self.assertEqual(runtime.move_statistics.out_of_turn_moves, 2)  # No double count at dequeue.
        self.assertEqual(runtime.native_bonus_move_queues['caller'], [])
        self.assertEqual(finished, [True])
        self.assertNotEqual(runtime.native_rng.seed, seed)
        self.assertIs(runtime._active_tape, parent)
        self.assertEqual(runtime.native_selected_targets['caller'], dict(enemy='enemy', ally='assistant'))
        dequeued = [row['ally'] for row in runtime.trace if row.get('action') == 'native queued bonus move dequeued']
        self.assertEqual(dequeued, ['caller', 'assistant'])
        self.assertFalse(runtime.full_encounter_ready)

    def test_only_current_seeded_owner_can_queue_and_unknown_counts_do_not_mutate(self):
        for change in ('other-owner', 'unknown-count', 'additional-action'):
            with self.subTest(change=change):
                runtime, parent = self.runtime()
                if change == 'other-owner':parent.module_owner = 'assistant'
                elif change == 'unknown-count':runtime.action_states['caller'] = replace(runtime.action_states['caller'], queued=1)
                else:runtime.action_states['caller'] = replace(runtime.action_states['caller'], maximum=2)
                before = deepcopy((runtime.units, runtime.action_states, runtime.native_bonus_move_queues,
                                   runtime.native_rng.seed, runtime.move_statistics))
                with self.assertRaises(bonus.UnsupportedBonusRuntime):self.queue(runtime, parent)
                self.assertEqual((runtime.units, runtime.action_states, runtime.native_bonus_move_queues,
                                  runtime.native_rng.seed, runtime.move_statistics), before)

    def test_original_instant_self_bonus_requires_actual_parent_move_finish_and_rolls_back(self):
        runtime, parent = self.runtime()
        runtime.action_states['caller'] = replace(runtime.action_states['caller'], actions=0, maximum=1, move_state=0)
        identity = 'bounded-original-instant-self-bonus'
        ability = dict(runtime.data['ability']['specialability_terentatek02_coliseum'],
            id=identity, tier=[], effectReference=[dict(id='bonusmove_self_INSTANT', maxBonusMove=1, contextIndex=[])])
        runtime.data = dict(runtime.data, ability=dict(runtime.data['ability'], **{identity: ability}))
        allow(runtime.units['caller'], identity, -1, 'special')
        runtime._active_tape = None
        before = deepcopy((runtime.units, runtime.action_states, runtime.native_bonus_move_queues,
                           runtime.native_rng.seed, runtime.trace, runtime.native_selected_targets))
        with self.assertRaisesRegex(combat.UnsupportedCombat, 'actual move-finish continuation'):
            runtime.execute_seeded_character_ability('caller', identity, -1, 'enemy')
        self.assertEqual((runtime.units, runtime.action_states, runtime.native_bonus_move_queues,
                          runtime.native_rng.seed, runtime.trace, runtime.native_selected_targets), before)

    def test_fixed_queue_dto_identity_and_pending_state_survive_idle_reload(self):
        runtime, parent = self.runtime()
        self.queue(runtime, parent)
        identity = bonus.QueuedBonusMove
        importlib.reload(bonus)
        self.assertIs(bonus.QueuedBonusMove, identity)
        runtime.action_states['caller'] = replace(runtime.action_states['caller'], move_state=2)
        bonus.continue_queued_move(runtime, 'caller', parent_tape=parent, finish_evaluate=lambda: None)
        self.assertEqual(runtime.native_bonus_move_queues['caller'], [])


if __name__ == '__main__':
    unittest.main()
