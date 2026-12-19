"""Separate native controller target fields; public graphs and no live calls."""
from copy import deepcopy
from dataclasses import FrozenInstanceError
import unittest

from test_coliseum_upgrades import setUpModule
from test_journey_combat import unit
import journey_combat as combat
import journey_selected_targets as selected
from journey_targeting_data import catalogue


class SelectedTargetTests(unittest.TestCase):
    def runtime(self):
        return combat.CombatRuntime([unit('player'), unit('friend'),
            unit('boss-a', 'opponent'), unit('boss-b', 'opponent')])

    def rule(self, **changes):
        rule = deepcopy(catalogue()['battleTargetingRule']['target_random_enemy'])
        rule.update(unitSelect=2, battleSide=1, category=None, requiredCategory=None)
        rule.update(changes)
        return rule

    def context(self, runtime, **changes):
        values = dict(potential=tuple(runtime.units), selected_enemy='player',
                      selected_ally='boss-a', previous_targets=None, seed=-12345)
        values.update(changes)
        return selected.context_from_ids(runtime.units, 'boss-b', **values)

    def test_explicit_both_selected_fields_retain_current_controller_identity(self):
        runtime = self.runtime()
        context = self.context(runtime, potential=('player',))
        self.assertIs(context.selected_enemy, runtime.units['player'])
        self.assertIs(context.selected_ally, runtime.units['boss-a'])
        self.assertIs(context.self_unit, runtime.units['boss-b'])
        self.assertEqual(context.potential_targets, (runtime.units['player'],))
        self.assertEqual(context.random_unit_index, -12345)
        with self.assertRaises(FrozenInstanceError):
            context.selected_ally = None

    def test_selected_target_side_matrix_uses_enemy_for_both_and_ally_only_for_allies(self):
        runtime = self.runtime()
        context = self.context(runtime)
        for side, expected in [(1, 'player'), (2, 'boss-a'), (3, 'player'), (4, None), (5, None)]:
            with self.subTest(side=side):
                result = selected.resolve_context(runtime, [self.rule(battleSide=side)], context)
                self.assertEqual(tuple(unit.id for unit in result), () if expected is None else (expected,))
                self.assertIs(selected.selected_for_rule(context, side),
                              None if expected is None else runtime.units[expected])

    def test_exclude_selected_target_has_its_own_side_rule_including_player_opponent(self):
        runtime = self.runtime()
        context = self.context(runtime)
        cases = [(1, ('friend', 'boss-a', 'boss-b')), (2, ('boss-b',)),
                 (3, ('friend',)), (4, ('friend',)), (5, ('boss-a', 'boss-b'))]
        for side, expected in cases:
            with self.subTest(side=side):
                result = selected.resolve_context(runtime, [self.rule(
                    unitSelect=1, battleSide=side, excludeSelectedTarget=True)], context)
                self.assertEqual(tuple(unit.id for unit in result), expected)
                self.assertIs(selected.excluded_for_rule(context, side),
                              runtime.units['boss-a' if side == 2 else 'player'])

    def test_null_is_preserved_without_self_or_cross_side_fallback(self):
        runtime = self.runtime()
        for enemy, ally in [(None, 'boss-a'), ('player', None), (None, None)]:
            context = self.context(runtime, selected_enemy=enemy, selected_ally=ally)
            for side, expected in [(1, enemy), (2, ally), (3, enemy)]:
                result = selected.resolve_context(runtime, [self.rule(battleSide=side)], context)
                self.assertEqual(tuple(unit.id for unit in result), () if expected is None else (expected,))
            if enemy is None:
                result = selected.resolve_context(runtime, [self.rule(
                    unitSelect=1, excludeSelectedTarget=True)], context)
                self.assertEqual(tuple(unit.id for unit in result), tuple(runtime.units))

    def test_actual_dryax_basic_damage_retains_unused_parent_ally_as_separate_field(self):
        runtime = self.runtime()
        ability = runtime.data['ability']['basicability_dryax_coliseum']
        self.assertFalse(ability.get('allyTargetingRuleId'))
        context = self.context(runtime)
        rule = runtime.data['effect']['basicability_dryax_coliseum_damage']['target']
        targets = selected.resolve_context(runtime, rule, context)
        self.assertEqual(tuple(unit.id for unit in targets), ('player',))
        self.assertIs(context.selected_ally, runtime.units['boss-a'])

    def test_query_count_targets_use_same_ally_and_enemy_selection_with_real_filters(self):
        runtime = self.runtime()
        context = self.context(runtime)
        query_targets = [self.rule(battleSide=2), self.rule(battleSide=3)]
        result = selected.resolve_context(runtime, query_targets, context)
        self.assertEqual(tuple(unit.id for unit in result), ('boss-a', 'player'))
        runtime.units['boss-a'].health = 0
        self.assertEqual(tuple(unit.id for unit in selected.resolve_context(runtime, query_targets, context)),
                         ('player',))
        runtime.units['player'].fled = True
        self.assertEqual(selected.resolve_context(runtime, query_targets, context), ())

    def test_previous_and_random_reducers_keep_order_seed_and_runtime_unchanged(self):
        runtime = self.runtime()
        context = self.context(runtime, potential=('friend', 'player', 'boss-a', 'boss-b'),
                               previous_targets=('boss-a', 'friend'), seed=-1)
        before = deepcopy((runtime.units, runtime.trace, runtime.criteria))
        result = selected.resolve_context(runtime, [self.rule(unitSelect=5)], context)
        self.assertEqual(tuple(unit.id for unit in result), ('friend', 'boss-a'))
        result = selected.resolve_context(runtime, [self.rule(unitSelect=3)], context)
        self.assertEqual(tuple(unit.id for unit in result), ('player',))
        self.assertEqual((runtime.units, runtime.trace, runtime.criteria), before)

    def test_missing_unknown_or_ambiguous_context_cannot_infer_selected_values(self):
        runtime = self.runtime()
        for change in (dict(selected_ally='missing'), dict(selected_enemy=''),
                       dict(selected_ally=runtime.units['boss-a']), dict(potential=('player', 'player')),
                       dict(previous_targets=('missing',)), dict(seed=True), dict(seed=1 << 31)):
            with self.subTest(change=change), self.assertRaises(selected.UnsupportedSelectedTargets):
                self.context(runtime, **change)
        context = self.context(runtime)
        for side in (0, True, None, 6):
            with self.subTest(side=side), self.assertRaises(selected.UnsupportedSelectedTargets):
                selected.selected_for_rule(context, side)
        with self.assertRaises(TypeError):
            selected.context_from_ids(runtime.units, 'boss-b', potential=('player',),
                selected_enemy='player', previous_targets=None, seed=0)


if __name__ == '__main__':
    unittest.main()
