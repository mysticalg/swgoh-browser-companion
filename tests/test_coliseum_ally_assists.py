"""Explicit parent ally forwarded through real assist prepass and execution."""
from copy import deepcopy
import unittest

from test_coliseum_upgrades import setUpModule
from test_journey_combat import allow
from test_coliseum_assist_runtime import AssistRuntime
from test_journey_bonus_runtime import BonusRuntimeTests
import journey_combat as combat


DRYAX_BASIC = 'basicability_dryax_coliseum'


class ColiseumAllyAssists(unittest.TestCase):
    def query_basic(self, runtime, *, ally_rule=False):
        basic = 'fixture_separate_selected_queries'
        effects = dict(runtime.data['effect'])
        template = deepcopy(next(row for row in effects.values() if row['type'] == 11
                                 and not row['triggerCondition'] and not row['effectReference']))
        target = deepcopy(runtime.data['effect']['basicability_dryax_coliseum_damage']['target'][0])
        refs = []
        for name, side, exclude in [('ally', 2, False), ('enemy', 3, False),
                                    ('both', 1, False), ('except-ally', 2, True)]:
            identity = 'fixture-selected-query-' + name
            rule = dict(target, battleSide=side, unitSelect=1 if exclude else 2,
                        excludeSelectedTarget=exclude)
            effects[identity] = dict(template, id=identity, param=[], chance=100, target=[rule],
                additiveAmountDecimal=0, multiplierAmountDecimal=0, contextMultiplierDecimal=0,
                contextIndex=[], triggerCondition=[], expirationCondition=[], effectReference=[])
            refs.append(dict(id=identity, maxBonusMove=0, contextIndex=[]))
        abilities = dict(runtime.data['ability'])
        abilities[basic] = dict(abilities[DRYAX_BASIC], id=basic, tier=[], effectReference=refs,
                                allyTargetingRuleId='actual-choice-required' if ally_rule else '')
        runtime.data = dict(runtime.data, effect=effects, ability=abilities)
        runtime.units['assistant'].abilities.clear()
        allow(runtime.units['assistant'], basic)
        runtime.native_original_basic_ids['assistant'] = basic
        return basic

    def snapshot(self, runtime):
        return deepcopy((runtime.units, runtime.action_states, runtime.trace, runtime.criteria,
                         runtime.native_rng.seed, runtime.native_selected_targets))

    def test_actual_dryax_basic_assist_retains_parent_ally_distinct_from_assistant(self):
        runtime = AssistRuntime().runtime()
        runtime.units['assistant'].abilities.clear()
        allow(runtime.units['assistant'], DRYAX_BASIC)
        runtime.native_original_basic_ids['assistant'] = DRYAX_BASIC
        runtime.native_selected_targets['caller']['ally'] = 'caller'
        AssistRuntime().execute(runtime)
        self.assertEqual(runtime.native_selected_targets['assistant'], dict(enemy='enemy', ally='caller'))
        self.assertEqual(runtime.native_selected_targets['caller'], dict(enemy='enemy', ally='caller'))
        self.assertEqual(runtime.move_statistics.out_of_turn_moves, 1)
        rows = [row for row in runtime.trace if row.get('action') == 'native ability module qualified'
                and row.get('effect') == 'basicability_dryax_coliseum_damage']
        self.assertEqual([row['targets'] for row in rows], [['enemy']])
        self.assertTrue(any(row.get('action') == 'native ability targeting and evasion replayed'
                            and row.get('ability') == DRYAX_BASIC for row in runtime.trace))

    def test_assisted_selected_ally_enemy_both_and_exclusion_query_targets_match(self):
        runtime = AssistRuntime().runtime()
        basic = self.query_basic(runtime)
        runtime.native_selected_targets['caller']['ally'] = 'caller'
        AssistRuntime().execute(runtime)
        rows = {row['effect']: row['targets'] for row in runtime.trace
                if row.get('action') == 'native ability module qualified'
                and row.get('effect', '').startswith('fixture-selected-query-')}
        self.assertEqual(rows, {'fixture-selected-query-ally': ['caller'],
                                'fixture-selected-query-enemy': ['enemy'],
                                'fixture-selected-query-both': ['enemy'],
                                'fixture-selected-query-except-ally': ['assistant']})
        selected = next(row for row in runtime.trace if row.get('action') == 'native ability attacker registrations selected'
                        and row.get('unit') == 'assistant')
        self.assertEqual(selected['affectedTargets'], ['caller', 'assistant', 'enemy'])
        self.assertEqual(runtime.move_statistics.out_of_turn_moves, 1)

    def test_real_opponent_basic_preserves_its_actual_ai_selected_self_ally(self):
        from test_native_opponent_execution import NativeOpponentExecutionTests, frame
        runtime, primary = NativeOpponentExecutionTests().runtime()
        runtime.configure_native_bonus_moves(
            {identity: dict(enemy=None, ally=None) for identity in runtime.units},
            select_enemy=lambda current, owner: None, before_move=lambda current, actor: None,
            finish_evaluate=lambda current: None)
        runtime.execute_seeded_native_opponent_move('b', current_enemy_target=None,
            primary=primary, specials=(), evaluation=frame)
        choice = next(row for row in runtime.trace if row.get('action') == 'native opponent move selected')
        self.assertEqual((choice['enemy'], choice['ally']), ('a', 'b'))
        self.assertEqual(runtime.native_selected_targets['b'], dict(enemy='a', ally='b'))
        self.assertLess(runtime.units['a'].health, 10000)

    def test_catalogue_overlay_copy_shares_both_immutable_definition_domains_only(self):
        runtime = AssistRuntime().runtime()
        self.assertIsNot(runtime.scripts.effects, runtime.data['effect'])
        shadow = runtime._copy()
        self.assertIs(shadow.data, runtime.data)
        self.assertIs(shadow.scripts.effects, runtime.scripts.effects)
        self.assertIsNot(shadow.units, runtime.units)
        self.assertIsNot(shadow.native_selected_targets, runtime.native_selected_targets)
        shadow.native_selected_targets['caller']['ally'] = 'caller'
        self.assertIsNone(runtime.native_selected_targets['caller']['ally'])

    def test_connected_opponent_without_explicit_battle_type_cannot_inherit_pve_mode(self):
        from test_native_opponent_execution import NativeOpponentExecutionTests, frame
        runtime, primary = NativeOpponentExecutionTests().runtime()
        runtime.native_input_connected = True
        runtime.native_input_battle_type = None
        before = self.snapshot(runtime)
        with self.assertRaisesRegex(combat.UnsupportedCombat, 'Connected native opponent battle type is absent'):
            runtime.execute_seeded_native_opponent_move('b', current_enemy_target=None,
                primary=primary, specials=(), evaluation=frame)
        self.assertEqual(self.snapshot(runtime), before)

    def test_unknown_ally_is_guarded_while_explicit_null_and_real_ally_are_distinct(self):
        runtime, _ = BonusRuntimeTests().runtime()
        basic = self.query_basic(runtime)
        before = self.snapshot(runtime)
        with self.assertRaisesRegex(combat.UnsupportedCombat, 'selected-ally.*unknown'):
            runtime.execute_seeded_character_ability('assistant', basic, selected='enemy')
        self.assertEqual(self.snapshot(runtime), before)
        runtime.execute_seeded_character_ability('assistant', basic, selected='enemy', ally_target=None)
        row = next(row for row in runtime.trace if row.get('action') == 'native ability module qualified'
                   and row.get('effect') == 'fixture-selected-query-ally')
        self.assertEqual(row['targets'], [])

    def test_ability_ally_rule_requires_a_real_choice_without_automatic_self_fallback(self):
        for supplied in ({}, dict(ally_target=None)):
            runtime, _ = BonusRuntimeTests().runtime()
            basic = self.query_basic(runtime, ally_rule=True)
            before = self.snapshot(runtime)
            with self.assertRaisesRegex(combat.UnsupportedCombat, 'selected-ally choice'):
                runtime.execute_seeded_character_ability('assistant', basic, selected='enemy', **supplied)
            self.assertEqual(self.snapshot(runtime), before)
        runtime, _ = BonusRuntimeTests().runtime()
        basic = self.query_basic(runtime, ally_rule=True)
        runtime.execute_seeded_character_ability('assistant', basic, selected='enemy', ally_target='caller')
        row = next(row for row in runtime.trace if row.get('action') == 'native ability module qualified'
                   and row.get('effect') == 'fixture-selected-query-ally')
        self.assertEqual(row['targets'], ['caller'])

    def test_seeded_triggered_selected_target_uses_affected_holders_retained_capture(self):
        runtime = AssistRuntime().runtime()
        self.query_basic(runtime)
        runtime.native_selected_targets['assistant'] = dict(enemy='enemy', ally='caller')
        tape = combat.SeededAbilityDecisions(runtime.native_rng, runtime.trace)
        context = []
        runtime._seeded_triggered_child(dict(id='fixture-selected-query-ally'), runtime.units['assistant'],
            combat.Persistent('native-parent', set(), source='caller'), 'enemy', context, tape, 'assistant')
        self.assertEqual(list(context[-1]), ['caller'])
        self.assertEqual(runtime.native_selected_targets['assistant'], dict(enemy='enemy', ally='caller'))
        self.assertIsNone(tape.target_checkpoint)

    def test_triggered_selected_target_without_controller_capture_still_fails_before_rng(self):
        runtime = AssistRuntime().runtime()
        self.query_basic(runtime)
        runtime.native_selected_targets = None
        tape = combat.SeededAbilityDecisions(runtime.native_rng, runtime.trace)
        before = self.snapshot(runtime)
        with self.assertRaisesRegex(combat.UnsupportedCombat, 'Triggered selected-target state is not captured'):
            runtime._seeded_triggered_child(dict(id='fixture-selected-query-ally'), runtime.units['assistant'],
                combat.Persistent('native-parent', set(), source='caller'), 'enemy', [], tape, 'caller')
        self.assertEqual(self.snapshot(runtime), before)

    def test_triggered_target_side_matrix_uses_holder_pointers_not_parent_or_associate(self):
        for suffix, expected in [('ally', ['caller']), ('enemy', ['enemy']),
                                 ('both', ['enemy']), ('except-ally', ['assistant'])]:
            runtime = AssistRuntime().runtime()
            self.query_basic(runtime)
            runtime.native_selected_targets['assistant'] = dict(enemy='enemy', ally='caller')
            tape = combat.SeededAbilityDecisions(runtime.native_rng, runtime.trace)
            context = []
            runtime._seeded_triggered_child(dict(id='fixture-selected-query-' + suffix), runtime.units['assistant'],
                combat.Persistent('native-parent', set(), source='caller'), 'assistant', context, tape, 'assistant')
            self.assertEqual(list(context[-1]), expected)
            self.assertEqual(len([r for r in runtime.trace if r.get('kind') == 'moduleSelectionRoll']), 1)
            self.assertFalse(any(r.get('kind') == 'evasionRoll' for r in runtime.trace))

    def test_triggered_known_null_selection_does_not_guess_creator_or_event_target(self):
        runtime = AssistRuntime().runtime()
        self.query_basic(runtime)
        tape = combat.SeededAbilityDecisions(runtime.native_rng, runtime.trace)
        context = []
        runtime._seeded_triggered_child(dict(id='fixture-selected-query-ally'), runtime.units['assistant'],
            combat.Persistent('native-parent', set(), source='caller'), 'enemy', context, tape, 'caller')
        self.assertEqual(context, [{}])
        self.assertEqual(len([r for r in runtime.trace if r.get('kind') == 'moduleSelectionRoll']), 1)

    def test_triggered_invalid_retained_selection_stops_before_rng(self):
        runtime = AssistRuntime().runtime()
        self.query_basic(runtime)
        runtime.native_selected_targets['assistant']['ally'] = 'enemy'
        tape = combat.SeededAbilityDecisions(runtime.native_rng, runtime.trace)
        before = self.snapshot(runtime)
        with self.assertRaisesRegex(combat.UnsupportedCombat, 'Triggered selected target is outside its actual side'):
            runtime._seeded_triggered_child(dict(id='fixture-selected-query-ally'), runtime.units['assistant'],
                combat.Persistent('native-parent', set(), source='caller'), 'enemy', [], tape, 'caller')
        self.assertEqual(self.snapshot(runtime), before)

    def test_invalid_assistant_ally_rolls_back_parent_quotas_rng_and_retained_targets(self):
        runtime = AssistRuntime().runtime()
        runtime.native_selected_targets['caller']['ally'] = 'enemy'
        before = self.snapshot(runtime)
        with self.assertRaisesRegex(combat.UnsupportedCombat, 'ally target.*actual side'):
            AssistRuntime().execute(runtime)
        self.assertEqual(self.snapshot(runtime), before)


if __name__ == '__main__':
    unittest.main()
