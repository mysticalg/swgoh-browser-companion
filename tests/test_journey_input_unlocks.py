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
