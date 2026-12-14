"""Synthetic native-wire receipts; no Session, catalogue, history or transport."""
import copy
from dataclasses import replace
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
from protocol import decode, field, first, text, varint
import upgrade_batch as batch
import upgrade_receipt_projection as projection


def encode(message):
    return b''.join(field(k, v) for k, values in message.items() for v in values)


def item(identity, quantity, bonus=None):
    raw = field(1, identity) + field(2, quantity)
    return raw + (field(3, bonus) if bonus is not None else b'')


def slot(index, identity):
    return field(1, identity) + field(2, index)


def fixture(*, owned=False, existing_slot=False, consume_equipment=False, count=2):
    pieces = ['g' + str(i) for i in range(6)]
    equipment = {'units': {'A': {'1': pieces}},
                 'equipment': {g: {'level': 1, 'rarity': 1} for g in pieces}}
    recipes = {}
    for i, gear in enumerate(pieces):
        ingredients = [{'type': 3, 'id': 'GRIND', 'minQuantity': 10, 'maxQuantity': 10},
                       {'type': 7, 'id': 'm' + str(i), 'minQuantity': 2, 'maxQuantity': 2}]
        if consume_equipment:
            ingredients.append({'type': 11, 'id': 'component', 'minQuantity': 1, 'maxQuantity': 1})
        recipes['r' + str(i)] = {'ingredients': ingredients,
                                'result': {'type': 11, 'id': gear, 'minQuantity': 1, 'maxQuantity': 1}}

    def craft_step(gear, available_gear, materials, level):
        return {'recipe': 'r' + gear[1:], 'item': gear, 'credits': 10,
                'materials': [{'id': 'm' + gear[1:], 'quantity': 2}],
                'equipment': [{'id': 'component', 'quantity': 1}] if consume_equipment else []}

    # Unknown fixed-width extension must survive a sparse echo merge exactly.
    fixed = varint(100 * 8 + 5) + b'\x00\x00\x80\x3f'
    unit = (field(1, 'owned-A') + field(2, 'A:SEVEN_STAR') + field(8, 7) + field(9, 85)
            + field(10, 1234) + field(19, 1) + field(16, field(1, 'skill') + field(2, 5))
            + field(21, field(1, 'mod')) + field(22, field(1, 3)) + fixed)
    if existing_slot:
        unit += field(18, slot(5, 'g5'))
    other = field(1, 'owned-B') + field(2, 'B:ONE_STAR') + field(9, 1)
    inventory = field(1, unit) + field(1, other)
    inventory += b''.join(field(5, item('m' + str(i), 4, 0)) for i in range(6))
    inventory += field(10, item('component', 8))
    if owned:
        inventory += b''.join(field(10, item(gear, int(count != 1 or gear == 'g0'))) for gear in pieces)
    inventory += field(9, item(1, 1000, 0)) + field(9, item(2, 50, 7))
    inventory += field(13, field(1, 'unequipped-mod'))
    inventory += varint(101 * 8 + 5) + b'\x01\x02\x03\x04'
    initial = {1: [b'fictional-native-account'], 2: [field(3, 85) + field(19, 123456789)],
               5: [inventory], 20: [b'quest-native-bytes'], 23: [b'mission-native-bytes'],
               58: [b'unlock-native-bytes']}
    profile = {'allyCode': '123456789', 'level': 85, 'serverTime': 1,
               'currencies': [{'type': 1, 'quantity': 1000, 'bonus': 0, 'label': 'Credits'},
                              {'type': 2, 'quantity': 50, 'bonus': 7}],
               'roster': [{'instanceId': 'owned-A', 'definition': 'A', 'gear': 1, 'skills': 1},
                          {'instanceId': 'owned-B', 'definition': 'B'}],
               'quests': [{'current': 3}], 'missions': {'unchanged': True}, 'unlocks': ['held']}
    row = {'kind': 'gear-slot' if owned else 'craft', 'base': 'A', 'unitId': 'owned-A',
           'item': 'g0', 'slot': 0, 'recipe': 'r0', 'gearBatchAllowed': True, 'authorizedGearTarget': 2}
    options = {'min_entries': 1} if count == 1 else {}
    plan = batch.prepare(initial, profile, row, equipment_data=equipment,
                         crafting_data={'recipes': recipes}, craft_step=craft_step,
                         credit_limit=10 if count == 1 else 100,
                         max_entries=max(2, count),
                         request_token='synthetic-sequence', **options)
    assert isinstance(plan, batch.GearBatch)
    return plan, initial, profile


def receipt(plan, *, full_unit=False, initial=None):
    credit = b''.join(field(13, item(k, v, 0)) for k, v in plan.equipment_credits.items())
    debit = b''.join(field(4, item(k, v)) for k, v in plan.material_debits.items())
    debit += b''.join(field(13, item(k, v)) for k, v in plan.equipment_debits.items())
    if plan.credits:
        # Native repeated CurrencyItem amounts aggregate, rather than replace.
        debit += b''.join(field(1, item(1, 10)) for _ in range(plan.count))
    if plan.slots:
        unit = field(1, plan.row['unitId'])
        if full_unit:
            unit = next(raw for raw in decode(initial[5][0])[1]
                        if text(decode(raw), 1) == plan.row['unitId'])
        unit += b''.join(field(18, slot(index, identity)) for index, identity in plan.slots)
        credit += field(2, unit)
    return {1: [field(1, credit) + field(2, debit) + field(4, 'craft detail') + field(6, 1)]}


def change_segment(response, tag, change):
    delta = decode(response[1][0]); part = decode(first(delta, tag, b''))
    change(part); delta[tag] = [encode(part)]
    return {1: [encode(delta)]}


class UpgradeReceiptProjectionTests(unittest.TestCase):
    def assertRejected(self, plan, initial, profile, response, reason=None):
        before = copy.deepcopy((plan, initial, profile, response)); diagnostic = {}
        self.assertIsNone(projection.project(plan, initial, profile, response, diagnostic))
        self.assertEqual((plan, initial, profile, response), before)
        self.assertTrue(diagnostic.get('reason'))
        if reason:
            self.assertEqual(diagnostic['reason'], reason)
        self.assertNotIn('owned-A', str(diagnostic))
        self.assertNotIn('123456789', str(diagnostic))

    def test_craft_aggregates_native_amounts_and_adds_exact_output(self):
        plan, initial, profile = fixture(consume_equipment=True)
        response = receipt(plan); before = copy.deepcopy((initial, profile, response, plan))
        updated, result = projection.project(plan, initial, profile, response)
        self.assertEqual((initial, profile, response, plan), before)
        self.assertIsNot(updated, initial); self.assertIsNot(result, profile)
        inventory = decode(updated[5][0])
        self.assertEqual(batch._counts(inventory, 10), {'component': 6, 'g0': 1, 'g1': 1})
        self.assertEqual(batch._counts(inventory, 5)['m0'], 2)
        self.assertEqual(batch._wallet(result), {1: 980, 2: 50})
        self.assertEqual(result['currencies'][1]['bonus'], 7)
        self.assertEqual(batch.verify(plan, updated, result), [])
        for key in initial.keys() - {5}:
            self.assertEqual(updated[key], initial[key])
        for key in profile.keys() - {'currencies'}:
            self.assertEqual(result[key], profile[key])
        self.assertEqual(inventory[1], decode(initial[5][0])[1])
        self.assertIn(varint(101 * 8 + 5) + b'\x01\x02\x03\x04', updated[5][0])
        updated[20].append(b'isolated');result['quests'][0]['current'] = 99
        self.assertEqual(initial[20], [b'quest-native-bytes']);self.assertEqual(profile['quests'][0]['current'], 3)

    def test_full_unit_echo_and_sparse_echo_preserve_all_authoritative_fields(self):
        for full in (True, False):
            with self.subTest(full=full):
                plan, initial, profile = fixture(owned=True, existing_slot=True)
                updated, result = projection.project(plan, initial, profile, receipt(plan, full_unit=full, initial=initial))
                inventory = decode(updated[5][0]); unit = decode(inventory[1][0])
                self.assertEqual(batch._slots(unit), {5: 'g5', 0: 'g0', 1: 'g1'})
                self.assertEqual({k: v for k, v in unit.items() if k != 18},
                                 {k: v for k, v in plan.before_unit.items() if k != 18})
                self.assertEqual(inventory[1][1], decode(initial[5][0])[1][1])
                self.assertIn(varint(100 * 8 + 5) + b'\x00\x00\x80\x3f', inventory[1][0])
                self.assertEqual(result, profile)
                self.assertEqual(batch.verify(plan, updated, result), [])

    def test_replay_and_stale_or_cross_account_baselines_reject(self):
        plan, initial, profile = fixture(); response = receipt(plan)
        updated, result = projection.project(plan, initial, profile, response)
        self.assertRejected(plan, updated, result, response, 'stale-source-snapshot')
        for mutate in (lambda i, p: i.update({1: [b'other']}),
                       lambda i, p: p.update(allyCode='987654321'),
                       lambda i, p: p['currencies'][0].update(quantity=999),
                       lambda i, p: p['currencies'][1].update(bonus=0)):
            i, p = copy.deepcopy((initial, profile));mutate(i, p)
            self.assertRejected(plan, i, p, response)

    def test_quote_and_unsupported_upgrade_kind_are_not_receipts(self):
        plan, initial, profile = fixture()
        self.assertRejected(plan.row, initial, profile, receipt(plan), 'invalid-plan')
        self.assertRejected(replace(plan, kind='training'), initial, profile, receipt(plan))
        self.assertRejected(replace(plan, method='PromoteUnit'), initial, profile, receipt(plan))

    def test_no_delta_missing_credit_debit_or_wrong_outer_field_reject(self):
        plan, initial, profile = fixture(); good = receipt(plan); delta = decode(good[1][0])
        for bad in ({}, {2: good[1]}, {1: []}, {1: good[1] * 2}, {1: [b'']},
                    {1: [field(1, delta[1][0])]}, {1: [field(2, delta[2][0])]},
                    {1: good[1], 2: [0]}, {1: [b'broken']}):
            self.assertRejected(plan, initial, profile, bad)

    def test_partial_or_extra_equipment_outputs_reject(self):
        plan, initial, profile = fixture(); good = receipt(plan)
        for change in (lambda p: p.update({13: p[13][:-1]}),
                       lambda p: p[13].append(item('unplanned-output', 1)),
                       lambda p: p.update({13: [item('g0', 2), item('g1', 1)]})):
            self.assertRejected(plan, initial, profile, change_segment(good, 1, change), 'equipment-credit-mismatch')

    def test_missing_wrong_or_extra_currency_debits_reject(self):
        plan, initial, profile = fixture(); good = receipt(plan)
        for rows in ([], [item(1, 10)], [item(1, 21)], [item(2, 20)],
                     [item(1, 20), item(2, 1)], [item(1, 20), item(3, 0)]):
            self.assertRejected(plan, initial, profile, change_segment(good, 2, lambda p: p.update({1: rows})))

    def test_missing_partial_wrong_or_extra_material_debits_reject(self):
        plan, initial, profile = fixture(); good = receipt(plan)
        for rows in ([], [item('m0', 2)], [item('m0', 2), item('m1', 1)],
                     [item('m0', 2), item('m1', 3)], [item('m0', 2), item('new-material', 2)]):
            self.assertRejected(plan, initial, profile, change_segment(good, 2, lambda p: p.update({4: rows})),
                                'material-debit-mismatch')

    def test_equipment_component_debits_are_required_exactly(self):
        plan, initial, profile = fixture(consume_equipment=True); good = receipt(plan)
        for rows in ([], [item('component', 1)], [item('component', 3)], [item('other', 2)]):
            self.assertRejected(plan, initial, profile, change_segment(good, 2, lambda p: p.update({13: rows})),
                                'equipment-debit-mismatch')

    def test_unplanned_grants_and_every_unknown_effect_reject_even_zero(self):
        plan, initial, profile = fixture(); good = receipt(plan)
        for segment, tag, raw in ((1, 1, item(1, 1)), (1, 1, item(2, 1)),
                                  (1, 4, item('new-material', 1)), (1, 15, field(1, 1)),
                                  (1, 2, field(1, 'owned-A')), (2, 2, field(1, 'owned-A')),
                                  (1, 99, 0), (2, 99, b''), (1, 25, 1), (2, 34, 1)):
            with self.subTest(segment=segment, tag=tag):
                self.assertRejected(plan, initial, profile,
                                    change_segment(good, segment, lambda p: p.update({tag: [raw]})))

    def test_original_reason_and_source_metadata_are_not_inventory(self):
        plan, initial, profile = fixture(); good = receipt(plan)
        for segment in (1, 2):
            good = change_segment(good, segment, lambda p: p.update({18: [11], 25: [0], 27: [0],
                                                                   28: [0], 29: [0], 32: [b''],
                                                                   34: [0], 35: [0], 37: [0]}))
        self.assertIsNotNone(projection.project(plan, initial, profile, good))
        delta = decode(good[1][0]);delta[7] = [0]
        self.assertRejected(plan, initial, profile, {1: [encode(delta)]})

    def test_bonus_unknown_item_fields_missing_and_ambiguous_quantities_reject(self):
        plan, initial, profile = fixture(); good = receipt(plan)
        for raw in (item('g0', 1, 1), item('g0', 1) + field(4, 0), field(1, 'g0'),
                    item('g0', 0), item('g0', 2**63), item('g0', 1) + field(2, 1),
                    item('g0', 1) + field(1, 'g0'), field(1, b'\xff') + field(2, 1)):
            bad = change_segment(good, 1, lambda p: p.update({13: [raw, item('g1', 1)]}))
            self.assertRejected(plan, initial, profile, bad)
        for segment, tag, identity in ((2, 1, 1), (2, 4, 'm0'), (2, 13, 'component')):
            self.assertRejected(plan, initial, profile,
                                change_segment(good, segment, lambda p: p.update({tag: [item(identity, 1, 1)]})))

    def test_slot_receipt_requires_explicit_same_unit_all_assignments(self):
        plan, initial, profile = fixture(owned=True);good = receipt(plan)
        for units in ([], [field(1, 'owned-A')], [field(18, slot(0, 'g0')) + field(18, slot(1, 'g1'))],
                      [field(1, 'other') + field(18, slot(0, 'g0')) + field(18, slot(1, 'g1'))],
                      [field(1, 'owned-A') + field(18, slot(0, 'g0'))],
                      [field(1, 'owned-A') + field(18, slot(0, 'g0')) + field(18, slot(1, 'wrong'))]):
            self.assertRejected(plan, initial, profile, change_segment(good, 1, lambda p: p.update({2: units})))
        unit = decode(decode(good[1][0])[1][0])[2][0]
        self.assertRejected(plan, initial, profile, change_segment(good, 1, lambda p: p.update({2: [unit, unit]})))

    def test_changed_unrelated_unit_fields_or_new_fields_reject(self):
        plan, initial, profile = fixture(owned=True);good = receipt(plan)
        for extra in (field(9, 86), field(2, 'OTHER:SEVEN_STAR'), field(19, 2), field(16, field(1, 'new-skill')),
                      field(21, field(1, 'new-mod')), field(22, field(1, 5)), field(99, 0), field(1, 'owned-A')):
            bad = change_segment(good, 1, lambda p: p.update({2: [p[2][0] + extra]}))
            self.assertRejected(plan, initial, profile, bad)

    def test_unrequested_slots_changed_old_slots_and_duplicate_slots_reject(self):
        plan, initial, profile = fixture(owned=True, existing_slot=True);good = receipt(plan)
        for extra in (slot(2, 'g2'), slot(5, 'wrong'), slot(0, 'g0'), slot(6, 'g6'),
                      slot(2, 'g2') + field(3, 0)):
            bad = change_segment(good, 1, lambda p: p.update({2: [p[2][0] + field(18, extra)]}))
            self.assertRejected(plan, initial, profile, bad)

    def test_slot_zero_uses_original_proto_default_and_full_old_slots_may_echo(self):
        plan, initial, profile = fixture(owned=True, existing_slot=True)
        good = receipt(plan)
        unit = field(1, 'owned-A') + field(18, field(1, 'g0')) + field(18, slot(1, 'g1')) + field(18, slot(5, 'g5'))
        good = change_segment(good, 1, lambda p: p.update({2: [unit]}))
        self.assertIsNotNone(projection.project(plan, initial, profile, good))

    def test_duplicate_baseline_identities_or_currency_bonus_mismatch_reject(self):
        for tag, raw in ((1, field(1, 'owned-A') + field(2, 'A:SEVEN_STAR')),
                         (9, item(1, 1000)), (5, item('m0', 4)), (10, item('component', 8))):
            plan, initial, profile = fixture();initial[5][0] += field(tag, raw)
            plan = replace(plan, source_stamp=batch._stamp(initial))
            self.assertRejected(plan, initial, profile, receipt(plan))

    def test_mutated_plan_costs_and_gross_overdraw_reject(self):
        plan, initial, profile = fixture()
        for bad in (replace(plan, material_debits={'m0': 5}), replace(plan, equipment_debits={'component': 9}),
                    replace(plan, credits=1001), replace(plan, before_wallet={1: 0}),
                    replace(plan, before_gear={}), replace(plan, before_unit={}), replace(plan, count=0)):
            self.assertRejected(bad, initial, profile, receipt(bad))

    def test_duplicate_delta_segments_and_scalars_reject(self):
        plan, initial, profile = fixture();good = receipt(plan)
        for extra in (field(1, b''), field(2, b''), field(4, 'again'), field(6, 1)):
            self.assertRejected(plan, initial, profile, {1: [good[1][0] + extra]})

    def test_single_craft_and_slot_support_identical_proof_requirements(self):
        for owned in (False, True):
            with self.subTest(owned=owned):
                plan, initial, profile = fixture(owned=owned, count=1)
                self.assertEqual(plan.count, 1)
                good = receipt(plan)
                updated, result = projection.project(plan, initial, profile, good)
                self.assertEqual(batch.verify(plan, updated, result), [])
                self.assertEqual(batch._wallet(result)[1], 1000 if owned else 990)
                if owned:
                    self.assertEqual(batch._slots(decode(decode(updated[5][0])[1][0])), {0: 'g0'})
                    self.assertRejected(plan, initial, profile,
                                        change_segment(good, 1, lambda p: p.update({2: [field(1, 'owned-A')]})))
                else:
                    self.assertEqual(batch._counts(decode(updated[5][0]), 10)['g0'], 1)
                    self.assertRejected(plan, initial, profile,
                                        change_segment(good, 2, lambda p: p.update({1: []})))
                self.assertRejected(plan, initial, profile, {1: good[1] * 2})

    def test_native_singular_delta_disallows_split_outer_messages(self):
        plan, initial, profile = fixture();good = receipt(plan);delta = decode(good[1][0])
        # Both recovered response declarations contain InventoryDelta (not a
        # List<InventoryDelta>). Do not infer repetition from decode's lists.
        self.assertRejected(plan, initial, profile,
                            {1: [field(1, delta[1][0]), field(2, delta[2][0])]})

    def test_single_craft_aggregates_split_resource_amounts_exactly(self):
        plan, initial, profile = fixture(count=1)
        good = change_segment(receipt(plan), 2,
                              lambda p: p.update({1: [item(1, 4), item(1, 6)],
                                                   4: [item('m0', 1), item('m0', 1)]}))
        self.assertIsNotNone(projection.project(plan, initial, profile, good))
        self.assertRejected(plan, initial, profile,
                            change_segment(good, 2, lambda p: p[1].append(item(1, 10))))

    def test_wrong_wire_type_on_unit_equipment_and_resource_fields_rejects(self):
        plan, initial, profile = fixture(owned=True);good = receipt(plan)
        # Four bytes happen to decode as a valid default-slot EquipmentSlot,
        # but the original Unit.equipment must be a length-delimited message.
        invalid = (field(1, 'owned-A') + varint(18 * 8 + 5) + b'\x0a\x02g0'
                   + field(18, slot(1, 'g1')))
        self.assertRejected(plan, initial, profile,
                            change_segment(good, 1, lambda p: p.update({2: [invalid]})),
                            'invalid-unit-echo-wire-type')
        plan, initial, profile = fixture();good = receipt(plan)
        for raw in (field(1, 'g0') + field(2, b'\x01'),
                    varint(1 * 8 + 5) + b'g000' + field(2, 1),
                    field(1, 'g0') + varint(2 * 8 + 5) + b'\x01\x00\x00\x00'):
            self.assertRejected(plan, initial, profile,
                                change_segment(good, 1, lambda p: p.update({13: [raw, item('g1', 1)]})))

    def test_truncated_and_overflowing_native_messages_reject(self):
        plan, initial, profile = fixture()
        for raw in (b'\x80', b'\x0a\xff', b'\x0a\x05a', b'\x0d\x00',
                    b'\x08' + b'\xff' * 9 + b'\x02', b'\x00', b'\x0b'):
            self.assertRejected(plan, initial, profile, {1: [raw]})
        self.assertRejected(plan, initial, profile, {1: [b'\x00' * (projection.MAX_RECEIPT_BYTES + 1)]},
                            'invalid-or-oversized-receipt')

    def test_ambiguous_account_and_player_baselines_reject(self):
        for tag in (1, 2, 5):
            plan, initial, profile = fixture();initial[tag] *= 2
            plan = replace(plan, source_stamp=batch._stamp(initial))
            self.assertRejected(plan, initial, profile, receipt(plan))
        plan, initial, profile = fixture();initial[2][0] += field(19, 123456789)
        plan = replace(plan, source_stamp=batch._stamp(initial))
        self.assertRejected(plan, initial, profile, receipt(plan))

    def test_projection_has_no_transport_filesystem_clock_or_uuid_side_effect(self):
        plan, initial, profile = fixture();good = receipt(plan)
        with patch('builtins.open', side_effect=AssertionError('unexpected file access')), \
             patch('socket.socket', side_effect=AssertionError('unexpected socket')), \
             patch('time.time', side_effect=AssertionError('unexpected clock')), \
             patch('uuid.uuid4', side_effect=AssertionError('unexpected generated identity')):
            self.assertIsNotNone(projection.project(plan, initial, profile, good))
            self.assertRejected(plan, initial, profile, {1: [b'broken']})

    def test_successive_craft_plans_use_projected_native_baseline(self):
        plan, initial, profile = fixture();updated, result = projection.project(plan, initial, profile, receipt(plan))
        # A second true GearBatch can bind to the settled private state. This is
        # deliberately not permission to resend the original request token.
        second, _, _ = fixture()
        inventory = decode(updated[5][0]);unit = decode(inventory[1][0])
        second = replace(second, row=dict(second.row, item='g2', recipe='r2'),
                         payload=field(1, 'r2') + field(1, 'r3'),
                         before_unit=unit, before_gear=batch._counts(inventory, 10),
                         before_materials=batch._counts(inventory, 5), before_wallet=batch._wallet(result),
                         material_debits={'m2': 2, 'm3': 2}, equipment_credits={'g2': 1, 'g3': 1},
                         source_stamp=batch._stamp(updated), request_token='next-owner-sequence')
        settled, next_profile = projection.project(second, updated, result, receipt(second))
        self.assertEqual(batch._wallet(next_profile)[1], 960)
        self.assertEqual(batch._counts(decode(settled[5][0]), 10),
                         {'component': 8, 'g0': 1, 'g1': 1, 'g2': 1, 'g3': 1})
        self.assertEqual(next_profile['quests'], profile['quests'])

    def test_derived_inventory_cache_falls_back_and_diagnostics_do_not_leak(self):
        plan, initial, profile = fixture();profile['inventoryItems'] = [{'id': 'm0', 'quantity': 4}]
        self.assertRejected(plan, initial, profile, receipt(plan), 'derived-inventory-cache-needs-reconciliation')
        profile.pop('inventoryItems');diagnostic = {'reason': 'previous-fallback', 'owner': 'kept'}
        self.assertIsNotNone(projection.project(plan, initial, profile, receipt(plan), diagnostic))
        self.assertEqual(diagnostic, {'owner': 'kept'})


if __name__ == '__main__':
    unittest.main()
