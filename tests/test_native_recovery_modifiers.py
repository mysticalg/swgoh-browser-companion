"""Native type33 discriminator, captured amounts, tags and shared reduction."""
from test_coliseum_upgrades import setUpModule
from copy import deepcopy
from dataclasses import replace
import importlib
import unittest

import journey_combat as combat
import journey_damage_modifiers as common
import journey_recovery_modifiers as modifiers

EPSILON = 2 ** -149


def effect(*, pool='HEALTH', direction='INCOMING', amount=-5000, line='poison-line'):
    value = deepcopy(combat.catalogue()['effect']['generic_poisoned_part2of6'])
    value.update(param=['UNRESISTABLE', direction, pool], additiveAmountDecimal=amount,
                 stackingLineOverride=line)
    return value


class NativeRecoveryModifiers(unittest.TestCase):
    def capture(self, definition=None, context=0, line='poison-line'):
        return modifiers.capture(definition or effect(), context, stacking_line=line, epsilon=EPSILON)

    def reduce(self, rows, pool=0, direction='INCOMING', **changes):
        args=dict(direction=direction, recovery_type=pool, other_categories=set(),
            other_active_effect_tags=set(), recovery_descriptive_tags=set())
        args.update(changes)
        return modifiers.reduce(rows, **args)

    def test_native_four_discriminators_select_only_the_matching_recovery_pool(self):
        rows = [self.capture(effect(pool=pool)) for pool in modifiers.RECOVERY_TYPES]
        self.assertEqual([row.recovery_type for row in rows], [0, 1, 2, 3])
        for selector in range(4):self.assertEqual(self.reduce(rows, selector), -.5)
        self.assertEqual(self.reduce(rows, 0, 'OUTGOING'), 0)

    def test_amount_is_additive_plus_resolved_context_and_ignores_definition_multiplier(self):
        value = effect();value.update(contextMultiplierDecimal=20000, multiplierAmountDecimal=999999999)
        self.assertEqual(self.capture(value, .125).amount, -.25)
        self.assertIsNone(self.capture(effect(amount=0)))
        self.assertEqual(self.capture(effect(amount=10000)).amount, 1)

    def test_each_line_selects_max_positive_and_min_negative_before_float32_sums(self):
        rows = [self.capture(effect(amount=n), line=line) for n,line in
            ((2500,'a'),(5000,'a'),(-1250,'a'),(-3750,'a'),(1250,'b'))]
        self.assertEqual(self.reduce(rows), .25)
        self.assertEqual(modifiers.multiplier(.5, -.5), .75)
        self.assertEqual(modifiers.multiplier(0, -2), 0)

    def test_other_categories_active_tags_and_recovery_definition_tags_share_native_filter(self):
        value = effect();value['effectedTag']=[dict(tag='wanted', exclude=False),dict(tag='blocked', exclude=True)]
        row=self.capture(value)
        self.assertEqual(self.reduce([row]), 0)
        for key in ('other_categories','other_active_effect_tags','recovery_descriptive_tags'):
            self.assertEqual(self.reduce([row], **{key:{'wanted'}}), -.5)
        self.assertEqual(self.reduce([row], other_categories={'wanted','blocked'}), 0)

    def test_unknown_and_ambiguous_state_fail_before_a_tracker_is_created(self):
        invalid=[dict(param=['INCOMING']),dict(param=['INCOMING','HEALTH','SHIELD']),
            dict(param=['INCOMING','HEALTH','UNKNOWN']),dict(type=29),dict(additiveAmountDecimal='NaN')]
        for change in invalid:
            value=effect();value.update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):self.capture(value)
        with self.assertRaises(ValueError):self.reduce([self.capture()], 255)
        with self.assertRaises(ValueError):self.reduce([replace(self.capture(), recovery_type=None)])

    def test_retained_tracker_remains_concrete_when_shared_arithmetic_and_owner_reload(self):
        row=self.capture();old=modifiers.Modifier
        importlib.reload(common);importlib.reload(modifiers)
        self.assertIs(modifiers.Modifier, old)
        row.validate()
        self.assertEqual(self.reduce([row]), -.5)


if __name__ == '__main__':unittest.main()
