"""Actual basic execution through the bounded assist bridge, entirely offline."""
from copy import deepcopy
from dataclasses import replace
import unittest

from test_coliseum_upgrades import setUpModule
from test_journey_combat import unit, allow
from test_seeded_thermal_ability import configure
import journey_bonus_moves as module
import journey_bonus_runtime as bridge
import journey_combat as combat
import journey_death_callbacks as death
import journey_move_finish as move_finish
import journey_results as results


BASIC = 'basicability_zaalbar'


class BonusRuntimeTests(unittest.TestCase):
    def runtime(self):
        runtime = configure(combat.CombatRuntime(
            [unit('caller'), unit('assistant'), unit('enemy', 'opponent')]))
        for current in runtime.units.values():
            allow(current, BASIC, 5)
        cells = dict(player=[dict(id='caller', slot=0, role=1), dict(id='assistant', slot=1, role=1)],
                     opponent=[dict(id='enemy', slot=0, role=1)])
        runtime.configure_native_targeting(cells, dict(player=4, opponent=0))
        runtime.configure_native_headless_death_callbacks(death.CallbackMode(
            1, 'BattleUnitControllerPvePlayerModule', 'BattleUnitControllerPveOpponentModule',
            1, 'NoOpBattleView', 'HeadlessUnitComponent', 'GameObjectHeadless'),
            {identity: dict(summoned=False, transformed=False, active=True) for identity in runtime.units})
        runtime.configure_native_battle_statistics(
            {identity: results.StatisticsUnit(identity, 'native-' + identity,
              0 if current.side == 'player' else 1, tuple(current.categories))
             for identity, current in runtime.units.items()},
            original_basic_ids={identity: BASIC for identity in runtime.units})
        runtime.configure_native_move_callbacks(move_finish.OrdinaryPveSpecialProfile(
            'BattleUnitControllerPvePlayerModule', 'BattleUnitControllerPveOpponentModule', 'NoOpAudioSystem'),
            move_finish.FreshAbilityObservers(True, 0, 0))
        parent = combat.SeededAbilityDecisions(runtime.native_rng, runtime.trace)
        parent.module_effects = ('parent-effect',)
        parent.module_owner = 'caller'
        parent.selection_seeds = (777,)
        parent.root_effect = ('caller', 'parent-effect', 0)
        parent.evasion_cache = object()
        runtime._active_tape = parent
        return runtime, parent

    def move(self, runtime, parent, actor='assistant', enemy='enemy', ally=None, finish=None):
        return bridge.perform_bonus_move(runtime, actor, enemy, ally, parent_tape=parent,
                                         finish_evaluate=finish or (lambda: None))

    def test_definition_identity_is_shared_but_each_reference_retains_its_byte_quota(self):
        data = dict(version=bridge.DATA_VERSION, effect={
            'a': dict(id='a', type=7), 'b': dict(id='b', type=7), 'query': dict(id='query', type=11)})
        registry = bridge.DefinitionIdentities(data)
        first = registry.instance(dict(id='a', maxBonusMove=1))
        other_reference = registry.instance(dict(id='a', maxBonusMove=255))
        distinct = registry.instance(dict(id='b', maxBonusMove=1))
        self.assertEqual(first.guid, other_reference.guid)
        self.assertEqual((first.max_bonus_moves, other_reference.max_bonus_moves), (1, 255))
        self.assertNotEqual(first.guid, distinct.guid)
        self.assertEqual(len(first.guid), 16)
        copied = deepcopy(registry)
        self.assertEqual(copied.instance(dict(id='a', maxBonusMove=0)).guid, first.guid)
        for reference in (dict(id='missing', maxBonusMove=1), dict(id='query', maxBonusMove=1),
                          dict(id='a'), dict(id='a', maxBonusMove=True), dict(id='a', maxBonusMove=256)):
            with self.subTest(reference=reference), self.assertRaises(bridge.UnsupportedBonusRuntime):
                registry.instance(reference)

    def test_definition_bijection_is_sealed_and_token_binds_actual_catalogue(self):
        data = dict(version=bridge.DATA_VERSION, effect={'a': dict(id='a', type=7)})
        registry = bridge.DefinitionIdentities(data)
        token = registry.checkpoint_token(data['effect'])
        self.assertEqual(token[:2], (bridge.DATA_VERSION, 1))
        self.assertEqual(len(token[2]), 64)
        self.assertIs(deepcopy(registry), registry)
        self.assertFalse(hasattr(registry, '__dict__'))
        for name in ('_keys', '_definitions', '_checkpoint', '_sealed'):
            with self.subTest(deletion=name), self.assertRaises(TypeError):delattr(registry, name)
        with self.assertRaises(TypeError):registry._keys['a'] = b'changed'
        with self.assertRaises(TypeError):registry._keys = {}
        with self.assertRaises(TypeError):registry._definitions = {}
        with self.assertRaises(TypeError):registry._checkpoint = token
        with self.assertRaises(bridge.UnsupportedBonusRuntime):registry.checkpoint_token(dict(data['effect']))

    def test_fast_definition_token_preserves_mutable_quota_and_domain_seals(self):
        import coliseum_combat_runtime as execution
        runtime, _ = self.runtime()
        runtime._active_tape = None
        registry = bridge.DefinitionIdentities(runtime.data)
        runtime.native_bonus_identities = registry
        before = execution._gameplay_checkpoint(runtime)
        shadow = runtime._copy()
        guid = registry.instance(dict(id='bonusmove_self_INSTANT', maxBonusMove=1)).guid
        shadow.units['caller'].bonus_moves_given[guid] = 1
        self.assertNotEqual(before, execution._gameplay_checkpoint(shadow))
        self.assertEqual(runtime.units['caller'].bonus_moves_given, {})
        alien = bridge.DefinitionIdentities(dict(runtime.data, effect=dict(runtime.data['effect'])))
        shadow.native_bonus_identities = alien
        with self.assertRaises(bridge.UnsupportedBonusRuntime):execution._gameplay_checkpoint(shadow)

    def test_real_basic_updates_actions_damage_statistics_and_restores_parent_prepass(self):
        runtime, parent = self.runtime()
        parent_context = (parent.module_effects, parent.module_owner, parent.selection_seeds,
                          parent.root_effect, parent.evasion_cache)
        finished = []
        self.assertTrue(self.move(runtime, parent, finish=lambda: finished.append(True)))
        self.assertEqual(finished, [True])
        self.assertLess(runtime.units['enemy'].health, 10000)
        self.assertEqual((runtime.action_states['assistant'].actions,
                          runtime.action_states['assistant'].maximum,
                          runtime.action_states['assistant'].move_state), (1, 1, 2))
        self.assertEqual(runtime.move_statistics.out_of_turn_moves, 1)
        self.assertIs(runtime._active_tape, parent)
        self.assertEqual((parent.module_effects, parent.module_owner, parent.selection_seeds,
                          parent.root_effect, parent.evasion_cache), parent_context)
        self.assertIs(parent.rng, runtime.native_rng)
        self.assertTrue(any(row.get('kind') == 'moduleSelectionRoll'
                            and row.get('effect') != 'parent-effect' for row in runtime.trace))
        self.assertNotEqual(runtime.native_rng.seed, 12345678)
        self.assertFalse(runtime.full_encounter_ready)

    def test_assistant_completion_preserves_other_registered_attacker_and_death_wait(self):
        runtime, parent = self.runtime()
        runtime.attack_registrations.select('caller', [], ['enemy'])
        runtime.units['enemy'].health = 1
        self.move(runtime, parent)
        self.assertEqual(runtime.units['enemy'].health, 0)
        self.assertEqual(runtime.attack_registrations.attacking_units['enemy'], ['caller'])
        self.assertEqual(runtime.attack_registrations.affected_targets['caller'], ['enemy'])
        self.assertIn('enemy', runtime.deaths)
        self.assertNotIn('enemy', runtime.native_character_schedulers)
        self.assertTrue(runtime._pending_death_lifecycle())

    def test_two_module_targets_execute_real_basics_in_order_with_shared_definition_quota(self):
        runtime, parent = self.runtime()
        effect = dict(id='assist', type=7, additiveAmountDecimal=10000)
        registry = bridge.DefinitionIdentities(dict(version=bridge.DATA_VERSION, effect={'assist': effect}))
        instance = registry.instance(dict(id='assist', maxBonusMove=2))
        counters = runtime.units['caller'].bonus_moves_given
        result = module.apply(effect, instance, counters=counters, targets=['assistant', 'caller'],
            context_scalar=0, chance_failures=set(), enemy_target='enemy', ally_target=None,
            valid_enemy=lambda identity: runtime.units[identity].health > 0,
            paralyzed=lambda identity: False, recently_summoned=lambda identity: False,
            before_move=lambda identity: None,
            perform_move=lambda actor, enemy, ally: self.move(runtime, parent, actor, enemy, ally))
        self.assertEqual(result, {'assistant': 1.0, 'caller': 1.0})
        self.assertEqual(counters[instance.guid], 2)
        admitted = [row['unit'] for row in runtime.trace if row.get('action') == 'native bonus move admitted']
        self.assertEqual(admitted, ['assistant', 'caller'])
        self.assertEqual(runtime.move_statistics.out_of_turn_moves, 2)
        self.assertEqual(runtime.criteria.abilities[BASIC], 2)

    def test_native_hp_paralysis_flee_gate_consumes_no_move_or_rng(self):
        for change in ('health', 'paralysis', 'fled'):
            runtime, parent = self.runtime()
            if change == 'health': runtime.units['assistant'].health = 0
            elif change == 'paralysis': runtime.units['assistant'].tags.add('paralysis_debuff')
            else: runtime.units['assistant'].fled = True
            before = (runtime.native_rng.seed, deepcopy(runtime.action_states), len(runtime.trace))
            self.assertFalse(self.move(runtime, parent))
            self.assertEqual((runtime.native_rng.seed, runtime.action_states, len(runtime.trace)), before)
            self.assertEqual(runtime.move_statistics.out_of_turn_moves, 0)

    def test_unsupported_reentry_queue_invalid_ally_and_unknown_stream_reject_before_mutation(self):
        for change in ('reentry', 'queued', 'additional', 'opening', 'invalid_ally', 'stream'):
            runtime, parent = self.runtime()
            key = dict(reentry='move_state', queued='queued', additional='maximum', opening='awaiting_opening')
            if change in key:
                runtime.action_states['assistant'] = replace(runtime.action_states['assistant'], **{key[change]: 1})
            if change == 'stream': parent.rng = deepcopy(parent.rng)
            before = (deepcopy(runtime.action_states), runtime.native_rng.seed, len(runtime.trace))
            with self.subTest(change=change), self.assertRaises(bridge.UnsupportedBonusRuntime):
                self.move(runtime, parent, ally='enemy' if change == 'invalid_ally' else None)
            self.assertEqual((runtime.action_states, runtime.native_rng.seed, len(runtime.trace)), before)
            self.assertEqual(runtime.move_statistics.out_of_turn_moves, 0)

    def test_nonnull_supplied_ally_is_forwarded_to_child_and_parent_prepass_survives(self):
        runtime, parent = self.runtime()
        self.assertTrue(self.move(runtime, parent, ally='caller'))
        row = next(row for row in runtime.trace if row.get('action') == 'native bonus move admitted')
        self.assertEqual((row['unit'], row['enemy'], row['ally']), ('assistant', 'enemy', 'caller'))
        self.assertLess(runtime.units['enemy'].health, 10000)
        self.assertIs(runtime._active_tape, parent)
        self.assertEqual(parent.module_owner, 'caller')

    def test_child_failure_restores_parent_tape_and_outer_transaction_can_rollback(self):
        runtime, parent = self.runtime()
        shadow = runtime._copy()
        active = shadow._active_tape
        before = (runtime.native_rng.seed, deepcopy(runtime.action_states), runtime.units['enemy'].health)
        def unsupported_finish():
            raise bridge.UnsupportedBonusRuntime('Explicit unsupported finish checkpoint')
        with self.assertRaises(bridge.UnsupportedBonusRuntime):
            self.move(shadow, active, finish=unsupported_finish)
        self.assertIs(shadow._active_tape, active)
        self.assertEqual((runtime.native_rng.seed, runtime.action_states, runtime.units['enemy'].health), before)


if __name__ == '__main__':
    unittest.main()
