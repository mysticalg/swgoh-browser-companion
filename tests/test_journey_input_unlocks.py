"""Actual owned Zam metadata and protobuf unlock inputs; no account actions."""
import sys, unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_combat as combat
import journey_state
from protocol import field


class NativeInputUnlockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = combat.catalogue()

    def inputs(self, *, skills=(), purchased=()):
        def stat(id, value):
            return field(19, field(3, id) + field(6, value * 100000000))
        replacement = stat(1, 250000) + stat(5, 100) + stat(6, 825)
        enemy = field(1, 'enemy') + field(2, 'PVE_RANCOR:JOURNEY_REVAN') + field(11, 1) + field(6, field(7, replacement) + field(8, 50) + field(9, 4))
        definition = (field(1, 'PVE_RANCOR:JOURNEY_REVAN') + field(19, 1) + field(33, 'standard-stat-table')
            + field(65, 2) + field(70, 6) + field(17, 1) + field(18, 1)
            + field(59, field(1, 'basicability_rancor')))
        raw = field(1, 'owned') + field(2, 'ZAMWESELL:FOUR_STAR') + field(8, 4) + field(9, 1) + field(19, 1)
        raw += b''.join(field(16, field(1, id) + field(2, tier)) for id, tier in skills)
        raw += b''.join(field(23, id) for id in purchased)
        state = journey_state.adapt(field(1, 17) + field(11, definition)
            + field(4, field(3, '1') + field(1, field(1, enemy))),
            field(1, field(1, 'owned') + field(2, 'ZAMWESELL:FOUR_STAR')), battle_type=1)
        return state, {5: [field(1, raw)]}

    def data_with_reference(self, ability, **updates):
        definition = deepcopy(self.data['unit']['ZAMWESELL:FOUR_STAR'])
        ref = next(row for row in definition['abilityReferences'] if row['id'] == ability)
        ref.update(updates)
        return dict(self.data, unit=dict(self.data['unit'], **{'ZAMWESELL:FOUR_STAR': definition}))

    def test_native_input_baselines_and_damage_history_are_retained_without_readiness_claim(self):
        from journey_runtime_state import input_summary, queries_from_native_inputs
        from journey_results import UnsupportedResult
        state, initial = self.inputs()
        runtime = combat.from_native_inputs(state, initial, self.data)
        summary = input_summary(runtime)
        self.assertEqual((summary['controllers'], summary['unitDoMaximaCount'], summary['unscathedLatchCount']), (2, 2, 2))
        self.assertFalse(summary['fullCombatReady']); self.assertFalse(summary['lifecycleFlagsCaptured'])
        self.assertTrue(runtime.native_unscathed_latches['owned'].value)
        baseline = runtime.native_unit_do_stats['owned'][1]
        runtime.units['owned'].stats['1'] = baseline * 2
        self.assertEqual(runtime.native_unit_do_stats['owned'][1], baseline)
        with self.assertRaises(UnsupportedResult):
            queries_from_native_inputs(runtime, ability_order={}, unit_speed_fill_max=1000)
        runtime.native_input_connected = False
        with self.assertRaises(UnsupportedResult):
            queries_from_native_inputs(runtime, ability_order={}, unit_speed_fill_max=1000)

    def test_native_input_retains_constructor_context_order_and_binds_final_queries(self):
        from journey_runtime_state import input_summary, queries_from_native_inputs
        from types import SimpleNamespace
        state, initial = self.inputs()
        runtime = combat.from_native_inputs(state, initial, self.data)
        self.assertTrue(input_summary(runtime)['abilityContextOrderCaptured'])
        self.assertEqual(runtime.native_ability_context_order['owned']['special'], ('specialability_zamwesell01','specialability_zamwesell02'))
        self.assertEqual(runtime.native_ability_context_order['owned']['unique'], ('uniqueability_zamwesell01','contractability_zamwesell01'))
        queries = queries_from_native_inputs(runtime,unit_speed_fill_max=1000)
        self.assertEqual(queries.ability_contexts(SimpleNamespace(unit=runtime.units['owned']),'special'), (('specialability_zamwesell01',0),('specialability_zamwesell02',0)))
        self.assertFalse(input_summary(runtime)['fullCombatReady'])

    def test_native_input_opponent_move_selection_uses_retained_contexts(self):
        import journey_npc_adapter as adapter
        import journey_target_selection as targets
        import journey_turns as turns
        state, initial = self.inputs()
        runtime = combat.from_native_inputs(state, initial, self.data, player_targeting_tactic=3)
        primary, specials = adapter.retained_runtime_contexts(runtime, 'enemy')
        self.assertEqual(primary.definition_id, 'basicability_rancor'); self.assertEqual(specials, ())
        self.assertIs(type(runtime.units['enemy'].health), int)
        enemy = runtime.units['enemy']
        runtime.action_states['enemy'] = turns.ready_state(runtime.action_states['enemy'], enemy.action_count_min, enemy.action_count_max, 0)
        current = [None]
        hooks = targets.TargetHooks(lambda unit, stat:unit.stat(stat), lambda:current[0], lambda unit:current.__setitem__(0,unit))
        move, trace = adapter.select_runtime_move(runtime,'enemy',battle_type=1,target_hooks=hooks)
        self.assertEqual(move['ability'].definition_id,'basicability_rancor')
        self.assertIs(move['enemy'],runtime.units['owned'])
        self.assertEqual(move['move_type'],0)
        self.assertGreater(runtime.native_random_streams.opponent_ability.calls,0)
        self.assertEqual(runtime.native_random_streams.battle.calls,0)

    def test_fractional_resume_pool_is_not_silently_truncated_into_native_health(self):
        state, initial = self.inputs()
        fresh = combat.from_native_inputs(state, initial, self.data)
        u = fresh.units['owned']
        state['playerCells'][0]['state'] = dict(currentHealth=u.health-0.5,maxHealth=u.health,currentProtection=u.protection,maxProtection=u.protection,turnPercent='0',hasAbilityState=False,fled=False,unscathed=False)
        with self.assertRaisesRegex(combat.UnsupportedCombat,'integer pool'):
            combat.from_native_inputs(state, initial, self.data)

    def test_resumed_damage_history_is_not_reset_and_cooldowns_stay_guarded(self):
        state, initial = self.inputs()
        fresh = combat.from_native_inputs(state, initial, self.data)
        u = fresh.units['owned']
        saved = dict(currentHealth=u.health, maxHealth=u.health, currentProtection=u.protection, maxProtection=u.protection, turnPercent='0', hasAbilityState=False, fled=False, unscathed=False)
        state['playerCells'][0]['state'] = saved
        resumed = combat.from_native_inputs(state, initial, self.data)
        self.assertFalse(resumed.native_unscathed_latches['owned'].value)
        del saved['unscathed']
        unknown = combat.from_native_inputs(state, initial, self.data)
        self.assertNotIn('owned', unknown.native_unscathed_latches)
        self.assertTrue(any('unscathed' in row for row in unknown.initialization_blockers))
        saved['hasAbilityState'] = True
        with self.assertRaises(combat.UnsupportedCombat):combat.from_native_inputs(state, initial, self.data)

    def test_owned_level_one_zam_missing_skills_has_genuinely_unlocked_special_tier_zero(self):
        state, initial = self.inputs()
        runtime = combat.from_native_inputs(state, initial, self.data, player_targeting_tactic=3)
        zam = runtime.units['owned']
        for id in ('basicability_zamwesell', 'specialability_zamwesell01', 'specialability_zamwesell02'):
            row = zam.abilities[id]
            self.assertEqual((row['tier'], row['nativeSkillTier']), (0, 0))
            self.assertEqual(row['tierSource'], 'native AbilityContext default')
            self.assertTrue(row['unlockVerified']); self.assertTrue(row['freshContext'])
            self.assertIs(row['hasBeenGranted'], True)
            self.assertEqual((row['cooldownCounter'], zam.cooldowns[id]), (0, 0))
        self.assertEqual((zam.level, zam.unit_class), (1, 0))
        self.assertEqual(runtime.units['enemy'].unit_class, 0)

    def test_required_skill_zero_still_rejects_missing_mapped_owned_skill_before_context_default(self):
        state, initial = self.inputs()
        id = 'specialability_zamwesell01'
        data = self.data_with_reference(id, requiredSkillTier=0)
        runtime = combat.from_native_inputs(state, initial, data)
        self.assertNotIn(id, runtime.units['owned'].abilities)
        state, initial = self.inputs(skills=(('specialskill_ZAMWESELL01', 0),))
        runtime = combat.from_native_inputs(state, initial, data)
        self.assertEqual(runtime.units['owned'].abilities[id]['tier'], 0)
        self.assertEqual(runtime.units['owned'].abilities[id]['tierSource'], 'explicit native skill')

    def test_native_recipe_purchase_uses_actual_unit_purchased_ability_ids(self):
        id = 'specialability_zamwesell01'; data = self.data_with_reference(id, unlockRecipeId='actual-recipe-gate')
        state, initial = self.inputs()
        self.assertNotIn(id, combat.from_native_inputs(state, initial, data).units['owned'].abilities)
        state, initial = self.inputs(purchased=(id,))
        self.assertIn(id, combat.from_native_inputs(state, initial, data).units['owned'].abilities)

    def test_gear_relic_and_definition_rarity_requirements_are_not_skipped(self):
        state, initial = self.inputs(); id = 'specialability_zamwesell01'
        for updates in (dict(requiredTier=2), dict(requiredRelicTier=3), dict(requiredRarity=5)):
            runtime = combat.from_native_inputs(state, initial, self.data_with_reference(id, **updates))
            self.assertNotIn(id, runtime.units['owned'].abilities)

    def test_packet_ref_and_unit_class_metadata_are_retained_with_native_signed_skill_requirement(self):
        ref = field(1, 'actual-ability') + field(2, 3) + field(3, 4) + field(4, (1 << 64) - 1) + field(5, 2) + field(11, 'recipe')
        definition = field(1, 'actual-unit') + field(70, 7) + field(42, field(1, 'actual-skill')) + field(61, ref)
        state = journey_state.adapt(field(11, definition))
        row = state['definitions'][0]
        self.assertEqual(row['unitClass'], 7); self.assertEqual(row['skillReferences'][0]['id'], 'actual-skill')
        actual = row['abilityReferences'][0]
        self.assertEqual((actual['requiredTier'], actual['requiredRarity'], actual['requiredSkillTier'], actual['requiredRelicTier'], actual['unlockRecipeId']), (3, 4, -1, 2, 'recipe'))

    def test_leader_reference_is_retained_only_for_actual_leader_or_support_roles(self):
        id='leaderability_zamwesell'
        for role in (1,2,3,4,5):
            with self.subTest(role=role):
                state,initial=self.inputs();state['playerCells'][0]['role']=role
                runtime=combat.from_native_inputs(state,initial,self.data,player_targeting_tactic=3)
                self.assertEqual(id in runtime.units['owned'].abilities,role in (2,4))
                pending=[b for b in runtime.initialization_blockers if 'leader' in b]
                self.assertEqual(bool(pending),role in (2,4))
                if role in (2,4):self.assertEqual(runtime.units['owned'].abilities[id]['kind'],'leader')

    def test_leader_reference_still_requires_its_real_unlock(self):
        state,initial=self.inputs();state['playerCells'][0]['role']=2
        id='leaderability_zamwesell';data=self.data_with_reference(id,requiredTier=2)
        runtime=combat.from_native_inputs(state,initial,data,player_targeting_tactic=3)
        self.assertNotIn(id,runtime.units['owned'].abilities)


if __name__ == '__main__':
    unittest.main()
