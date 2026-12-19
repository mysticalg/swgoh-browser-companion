"""Typed held combat inputs survive idle reloads without structural fallbacks."""
from dataclasses import FrozenInstanceError
import importlib
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from test_coliseum_upgrades import setUpModule
import journey_target_selection as targeting
import journey_targeting_data as target_data
import journey_npc_adapter as contexts
import journey_player_policy as policy
from test_journey_target_selection import Target
import test_journey_player_policy as player_fixture


class InputReloadIdentity(unittest.TestCase):
    def test_retained_weight_queries_weights_and_hooks_keep_exact_types_after_reload(self):
        constructors = {name: getattr(targeting, name) for name in
                        ('WeightQueries', 'TargetWeight', 'TargetWeightSet', 'TargetHooks')}
        first, second = Target('first'), Target('second')
        queries = constructors['WeightQueries'](lambda unit, category: True, lambda unit: 100)
        weights = constructors['TargetWeightSet']('held-set', (constructors['TargetWeight'](1, 'actual-category', 1.0),))
        state = dict(current=None)
        hooks = constructors['TargetHooks'](lambda unit, stat: 0,
            lambda: state['current'], lambda unit: state.update(current=unit))
        imported_error = targeting.UnsupportedTargetSelection
        importlib.reload(targeting)
        for name, constructor in constructors.items():
            self.assertIs(getattr(targeting, name), constructor)
        self.assertIs(targeting.UnsupportedTargetSelection, imported_error)
        self.assertIs(type(target_data.weight_set('default_pve', version=target_data.DATA_VERSION)), constructors['TargetWeightSet'])
        rng = SimpleNamespace(next_int=lambda bound: 0)
        result = targeting.calculate_and_set((first, second), tactic=4, hooks=hooks,
            weight_set=weights, weight_queries=queries, targeting_rng=rng)
        self.assertIs(result, first)
        with self.assertRaises(FrozenInstanceError):
            queries.health_percent = lambda unit: 0
        with self.assertRaises(targeting.UnsupportedTargetSelection):
            targeting.choose_weighted_target((first,), weight_set=weights,
                queries=SimpleNamespace(has_category=queries.has_category, health_percent=queries.health_percent),
                targeting_rng=rng)

    def test_context_inputs_and_player_objectives_survive_independent_owner_reloads(self):
        fixture = player_fixture.ObjectivePlayerPolicyTests()
        runtime = fixture.runtime()
        primary, specials = player_fixture.captures(runtime, 'a')
        snapshot_class = contexts.ContextSnapshot
        availability_class = contexts.AvailabilityQueries
        counter_class, choice_class = policy.ObjectiveCounter, policy.PlayerChoice
        counter = counter_class('effects', 'featcounter_bomb_debuff', 100)
        availability = availability_class()
        importlib.reload(contexts)
        self.assertIs(contexts.ContextSnapshot, snapshot_class)
        self.assertIs(contexts.AvailabilityQueries, availability_class)
        self.assertIsInstance(availability, contexts.AvailabilityQueries)
        # Player policy is intentionally not reloaded here: it must use the
        # owning module's current resolver and strict ContextSnapshot class.
        with patch.object(contexts, 'retained_runtime_contexts', return_value=(primary, specials)) as resolver:
            self.assertEqual(policy._contexts(runtime, 'a', None, None), (primary,) + specials)
            resolver.assert_called_once_with(runtime, 'a')
        imported_error = policy.UnsupportedPlayerPolicy
        importlib.reload(policy)
        self.assertIs(policy.ObjectiveCounter, counter_class)
        self.assertIs(policy.PlayerChoice, choice_class)
        self.assertIs(policy.UnsupportedPlayerPolicy, imported_error)
        before = fixture.snapshot(runtime)
        choice = policy.choose_player_move(runtime, 'a', (counter,), auto_status=1,
            allow_basic_fallback=False, primary=primary, specials=specials)
        self.assertIsInstance(choice, choice_class)
        self.assertEqual(fixture.snapshot(runtime), before)
        with self.assertRaises(policy.UnsupportedPlayerPolicy):
            policy._contexts(runtime, 'a', SimpleNamespace(**vars(primary)), specials)
        with self.assertRaises(policy.UnsupportedPlayerPolicy):
            policy.choose_player_move(runtime, 'a', (SimpleNamespace(**vars(counter)),),
                auto_status=1, allow_basic_fallback=False, primary=primary, specials=specials)


if __name__ == '__main__':
    unittest.main()
