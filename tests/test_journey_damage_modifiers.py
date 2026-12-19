"""Original generic-boss trackers and explicit native reduction fixtures."""
from test_coliseum_upgrades import setUpModule
from dataclasses import replace
from copy import deepcopy
import gzip
import json
from pathlib import Path
import unittest

from journey_damage import f32
import journey_damage_modifiers as modifiers


EPSILON = 1.401298464324817e-45
DATA = json.loads(gzip.decompress((Path(__file__).parents[1] / 'helper' / 'ability-catalogue.json.gz').read_bytes()))


def effect(direction='OUTGOING', **fields):
    definition = dict(id='fixture-modifier', type=29, param=[direction], effectedTag=[],
                      additiveAmountDecimal='0', multiplierAmountDecimal=0, contextMultiplierDecimal=10000)
    return dict(definition, **fields)


def tracker(value, *, line='ability-stacking-line', direction='OUTGOING', criteria=()):
    return modifiers.capture(effect(direction, effectedTag=list(criteria)), value,
                             stacking_line=line, epsilon=EPSILON)


def query(values, direction='OUTGOING', *, categories=(), active=(), descriptive=()):
    return modifiers.reduce(values, direction=direction, other_categories=categories,
                            other_active_effect_tags=active, damage_descriptive_tags=descriptive)


class DamageModifiers(unittest.TestCase):
    def test_original_generic_boss_incoming_and_outgoing_capture_context_once(self):
        incoming = DATA['effect']['uniqueability_coliseumboss01_modifydamage_incoming_CE']
        outgoing = DATA['effect']['uniqueability_coliseumboss01_modifydamage_outgoing_CE']
        a = modifiers.capture(incoming, .25, stacking_line=('distinct', 1), epsilon=EPSILON)
        b = modifiers.capture(outgoing, .25, stacking_line=('distinct', 2), epsilon=EPSILON)
        self.assertEqual((a.amount, b.amount), (-.25, .25))
        self.assertEqual((a.directions, b.directions), (frozenset({'INCOMING'}), frozenset({'OUTGOING'})))
        # Query has no new context argument: the tracker retains application time.
        self.assertEqual(query([a], 'INCOMING'), -.25)
        self.assertEqual(query([b]), .25)
        self.assertEqual(modifiers.multiplier(query([b]), query([a], 'INCOMING')), .9375)

    def test_original_endless_enemy_coefficients_are_not_flat_percentages(self):
        incoming = DATA['effect']['uniqueability_coliseumboss01_endless_enemy_modifydamage_incoming']
        outgoing = DATA['effect']['uniqueability_coliseumboss01_endless_enemy_modifydamage_outgoing']
        a = modifiers.capture(incoming, 3, stacking_line='incoming', epsilon=EPSILON)
        b = modifiers.capture(outgoing, 3, stacking_line='outgoing', epsilon=EPSILON)
        self.assertEqual(a.amount, f32(f32(3) * f32(-.01)))
        self.assertEqual(b.amount, f32(f32(3) * f32(.015)))

    def test_amount_branch_ignores_definition_multiplier_and_rounds_product_before_sum(self):
        definition = effect(multiplierAmountDecimal=1230000, contextMultiplierDecimal=150,
                            additiveAmountDecimal='2500')
        result = modifiers.capture(definition, 19.3, stacking_line='line', epsilon=EPSILON)
        self.assertEqual(result.amount, f32(f32(f32(19.3) * f32(.015)) + f32(.25)))
        definition['contextMultiplierDecimal'] = 0
        definition['additiveAmountDecimal'] = '0'
        self.assertIsNone(modifiers.capture(definition, 20, stacking_line='line', epsilon=EPSILON))

    def test_near_zero_skip_uses_explicit_native_epsilon(self):
        # Approximately compares against 8*epsilon. Equality is strict, so the
        # eighth subnormal is retained. A nonzero additive cancelling context
        # still installs a zero tracker, because the additive test is separate.
        self.assertIsNone(tracker(7 * EPSILON))
        self.assertIsNotNone(tracker(8 * EPSILON))
        result = modifiers.capture(effect(additiveAmountDecimal='10000'), -1,
                                   stacking_line='line', epsilon=EPSILON)
        self.assertEqual(result.amount, 0)

    def test_max_positive_and_min_negative_share_line_without_cancelling_candidates(self):
        values = [tracker(.25), tracker(.5), tracker(-.25), tracker(-.75), tracker(.5)]
        self.assertEqual(query(values), -.25)
        self.assertEqual(query([tracker(.25, line=('distinct', 1)), tracker(.5, line=('distinct', 2))]), .75)
        self.assertEqual(query([tracker(.25, direction='INCOMING'), tracker(.5)]), .5)

    def test_native_dictionary_insertion_order_and_positive_then_negative_float32_sum(self):
        values = [tracker(16777216, line='first'), tracker(-16777216, line='negative'),
                  tracker(1, line='second')]
        # Positive-first sum loses the 1 before adding the negative. Interleaving
        # signs, summing in double or sorting by magnitude would produce 1.
        self.assertEqual(query(values), 0)
        values = [tracker(16777216, line='first'), tracker(1, line='second'),
                  tracker(2, line='first'), tracker(-16777216, line='negative')]
        self.assertEqual(query(values), 0)

    def test_other_unit_category_active_effect_and_damage_tag_are_alternative_matches(self):
        value = tracker(.5, criteria=[dict(tag='Rebel', exclude=False), dict(tag='marked', exclude=False),
                                     dict(tag='boss_attack', exclude=False)])
        self.assertEqual(query([value]), 0)
        self.assertEqual(query([value], categories={'Rebel'}), .5)
        self.assertEqual(query([value], active={'marked'}), .5)
        self.assertEqual(query([value], descriptive={'boss_attack'}), .5)

    def test_any_matching_exclusion_rejects_even_when_a_positive_matches(self):
        value = tracker(.5, criteria=[dict(tag='Rebel', exclude=False), dict(tag='immune', exclude=True)])
        self.assertEqual(query([value], categories={'Rebel'}, active={'immune'}), 0)
        self.assertEqual(query([value], categories={'Rebel'}, descriptive={'immune'}), 0)
        negative_only = tracker(.5, criteria=[dict(tag='immune', exclude=True)])
        self.assertEqual(query([negative_only]), .5)
        self.assertEqual(query([negative_only], active={'immune'}), 0)

    def test_original_damage_specific_filters_apply_to_damage_definition_tags(self):
        definition = DATA['effect']['uniqueability_tombguardian01_coliseum_damage_boost_CS']
        value = modifiers.capture(definition, 0, stacking_line=('distinct', 1), epsilon=EPSILON)
        self.assertEqual(query([value], descriptive={'basic_damage'}), 0)
        self.assertEqual(query([value], descriptive={'tombguardian_special01_damage'}), 1)
        self.assertEqual(query([value], descriptive={'tombguardian_special02_damage'}), 1)

    def test_multiplier_clamps_product_after_combining_both_directions(self):
        self.assertEqual(modifiers.multiplier(0, 0), 1)
        self.assertEqual(modifiers.multiplier(.5, -.5), .75)
        self.assertEqual(modifiers.multiplier(-2, 0), 0)
        self.assertEqual(modifiers.multiplier(-2, -2), 1)
        self.assertEqual(modifiers.multiplier(0, -1), 0)

    def test_unknown_context_tags_lines_or_effect_shapes_are_not_defaulted(self):
        for context in (None, True, float('nan'), float('inf')):
            with self.subTest(context=context), self.assertRaises(ValueError):
                modifiers.capture(effect(), context, stacking_line='line', epsilon=EPSILON)
        for line in ('', None, ('distinct', 0), ('guessed', 1)):
            with self.subTest(line=line), self.assertRaises(ValueError):
                modifiers.capture(effect(), 1, stacking_line=line, epsilon=EPSILON)
        value = tracker(1)
        for tags in (None, 'Rebel', {'Rebel': True}):
            with self.subTest(tags=tags), self.assertRaises(ValueError):
                query([value], categories=tags)
        invalid = [effect(type=33), effect(param=[]), effect(param=['OUTGOING', 'CONTEXT_MAX_MULTIPLIER']),
                   effect(effectedTag=[dict(tag='Rebel')]), effect(param=['OUTGOING', 'UNKNOWN'])]
        incomplete = deepcopy(effect()); del incomplete['contextMultiplierDecimal']; invalid.append(incomplete)
        for definition in invalid:
            with self.subTest(definition=definition), self.assertRaises(ValueError):
                modifiers.capture(definition, 1, stacking_line='line', epsilon=EPSILON)
        with self.assertRaises(ValueError):
            query([replace(value, amount=None)])


if __name__ == '__main__':
    unittest.main()
