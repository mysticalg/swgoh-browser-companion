import sys, unittest
from dataclasses import replace
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_ability_unlocks as unlocks


class NativeAbilityUnlockTests(unittest.TestCase):
    def ref(self, **values):
        row=dict(abilityId='specialability_zamwesell01',requiredTier=1,
            requiredRarity=1,requiredRelicTier=1,requiredSkillTier=-1,unlockRecipeId='')
        row.update(values);return unlocks.AbilityReference.from_protocol(row)

    def unit(self, **values):
        row=dict(current_tier=0,relic_tier=None,definition_rarity=4,skills={},purchased_ability_ids=())
        row.update(values);return unlocks.UnitUnlockState(**row)

    def test_actual_zam_base_requirements_unlock_missing_skill_without_upgrade(self):
        self.assertTrue(unlocks.is_unlocked(self.ref(),self.unit(),mapped_skill_id='specialskill_ZAMWESELL01'))
        self.assertEqual((self.ref().required_tier,self.ref().required_relic,self.ref().required_skill_tier),(0,0,-1))

    def test_missing_mapped_skill_minus_one_differs_from_mapping_absence(self):
        ref=self.ref(requiredSkillTier=0)
        self.assertFalse(unlocks.is_unlocked(ref,self.unit(),mapped_skill_id='mapped-but-missing'))
        self.assertTrue(unlocks.is_unlocked(ref,self.unit(),mapped_skill_id=None))
        self.assertTrue(unlocks.is_unlocked(ref,self.unit(skills={'skill':0}),mapped_skill_id='skill'))

    def test_gate_uses_actual_gear_relic_and_definition_rarity(self):
        for values in (dict(requiredTier=2),dict(requiredRelicTier=2),dict(requiredRarity=5)):
            self.assertFalse(unlocks.is_unlocked(self.ref(**values),self.unit(),mapped_skill_id=None))
        ref=self.ref(requiredTier=2,requiredRelicTier=2,requiredRarity=5)
        self.assertTrue(unlocks.is_unlocked(ref,self.unit(current_tier=1,relic_tier=1,definition_rarity=5),mapped_skill_id=None))

    def test_definition_no_star_zero_bypasses_only_rarity_gate(self):
        self.assertTrue(unlocks.is_unlocked(self.ref(requiredRarity=7),self.unit(definition_rarity=0),mapped_skill_id=None))
        self.assertFalse(unlocks.is_unlocked(self.ref(requiredRarity=7,requiredTier=2),self.unit(definition_rarity=0),mapped_skill_id=None))

    def test_recipe_requires_purchased_definition_id_not_recipe_name(self):
        ref=self.ref(unlockRecipeId='unlock-recipe')
        self.assertFalse(unlocks.is_unlocked(ref,self.unit(purchased_ability_ids=('unlock-recipe',)),mapped_skill_id=None))
        self.assertTrue(unlocks.is_unlocked(ref,self.unit(purchased_ability_ids=(ref.definition_id,)),mapped_skill_id=None))
        with self.assertRaises(unlocks.UnsupportedAbilityUnlock):
            unlocks.is_unlocked(ref,self.unit(purchased_ability_ids=None),mapped_skill_id=None)

    def test_native_required_skill_int16_narrowing_and_signed_comparison(self):
        self.assertEqual(unlocks.signed_short(65535),-1)
        self.assertEqual(unlocks.signed_short(32768),-32768)
        self.assertEqual(unlocks.signed_short(-32769),32767)
        self.assertTrue(unlocks.is_unlocked(self.ref(requiredSkillTier=65535),self.unit(),mapped_skill_id='skill'))
        self.assertFalse(unlocks.is_unlocked(self.ref(requiredSkillTier=1),self.unit(skills={'skill':0}),mapped_skill_id='skill'))

    def test_protocol_rarity_and_class_are_not_ordinal_minus_one_guesses(self):
        self.assertEqual([unlocks.rarity_from_protocol(r) for r in (1,4,7,8)],[1,4,7,0])
        self.assertEqual([unlocks.unit_class_from_protocol(c) for c in (6,7)],[0,1])
        with self.assertRaises(unlocks.UnsupportedAbilityUnlock):unlocks.unit_class_from_protocol(0)

    def test_fresh_context_absent_skill_tier_zero_applies_after_constructor_for_any_owner(self):
        state=unlocks.fresh_context_state('ordinary-ref',ability_was_constructed=True,
            skill_tier=None,granted_reference_keys=())
        self.assertEqual(state,unlocks.FreshContextState(0,0,True))
        self.assertEqual(unlocks.fresh_context_state('ordinary-ref',ability_was_constructed=True,
            skill_tier=3,granted_reference_keys=()).skill_tier,3)
        with self.assertRaises(unlocks.UnsupportedAbilityUnlock):
            unlocks.fresh_context_state('ref',ability_was_constructed=False,skill_tier=None,granted_reference_keys=())

    def test_granted_membership_preserves_reference_identity_not_equal_definition(self):
        state=unlocks.fresh_context_state('mission-ref',ability_was_constructed=True,
            skill_tier=None,granted_reference_keys=('mission-ref',))
        self.assertFalse(state.has_been_granted)
        owned=unlocks.fresh_context_state('owned-ref-same-definition',ability_was_constructed=True,
            skill_tier=None,granted_reference_keys=('mission-ref',))
        self.assertTrue(owned.has_been_granted)

    def test_unknown_or_untranslated_inputs_are_guarded(self):
        for row in (dict(requiredTier=0),dict(requiredRarity=0),dict(requiredRelicTier=0)):
            with self.assertRaises(unlocks.UnsupportedAbilityUnlock):self.ref(**row)
        with self.assertRaises(unlocks.UnsupportedAbilityUnlock):
            unlocks.is_unlocked(self.ref(),self.unit(skills=None),mapped_skill_id=None)


if __name__=='__main__':unittest.main()
