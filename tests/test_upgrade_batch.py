import copy
import hashlib
import importlib.util
import json
import inspect
from pathlib import Path
import re
import sys
import threading
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'helper'))
import upgrade_batch as batch
import traincraft
import upgrades
from protocol import field, decode, first, text, RpcError


def data():
    gear = ['g' + str(i) for i in range(6)]
    equipment = {'units': {'A': {'1': gear}}, 'equipment': {g: {'level': 1, 'rarity': 1} for g in gear}, 'relicRecipes': {}}
    recipes = {'r' + str(i): {'id': 'r' + str(i), 'ingredients': [
        {'type': 7, 'id': 'm' + str(i), 'minQuantity': 2, 'maxQuantity': 2},
        {'type': 3, 'id': 'GRIND', 'minQuantity': 10, 'maxQuantity': 10}],
        'result': {'type': 11, 'id': g, 'minQuantity': 1, 'maxQuantity': 1}} for i, g in enumerate(gear)}
    crafting = {'recipes': recipes, 'gearRecipes': {g: 'r' + str(i) for i, g in enumerate(gear)}}
    return equipment, crafting


class Session:
    def __init__(self, *, owned=False):
        self.gear = {('g' + str(i)): int(owned) for i in range(6)}
        self.materials = {'m' + str(i): 2 for i in range(6)}
        self.wallet = {1: 1000, 2: 150};self.slots = {};self.tier = 1
        self.calls = [];self.elapsed = 0;self._request_token = 'sequence-0';self.partial = False
        self.reject = None;self.transport_error = None;self.bad_snapshot = False;self.malformed_delta = False
        self.refresh()

    def unit(self):
        return (field(1, 'owned-unit') + field(2, 'A:SEVEN_STAR') + field(8, 7) + field(9, 85)
                + field(10, 1000) + field(19, self.tier)
                + b''.join(field(18, field(1, item) + field(2, slot)) for slot, item in sorted(self.slots.items())))

    def refresh(self):
        inventory = field(1, self.unit())
        inventory += b''.join(field(5, field(1, k) + field(2, v)) for k, v in sorted(self.materials.items()))
        inventory += b''.join(field(10, field(1, k) + field(2, v)) for k, v in sorted(self.gear.items()))
        inventory += b''.join(field(9, field(1, k) + field(2, v)) for k, v in sorted(self.wallet.items()))
        self._initial = {1: [b'private-account'], 2: [field(3, 85) + field(19, 123456789)], 5: [inventory]}

    def profile(self):
        return {'allyCode': '123456789', 'level': 85, 'serverTime': 1000,
                'roster': [{'definition': 'A', 'level': 85, 'stars': 7, 'gear': self.tier, 'relic': 0}],
                'currencies': [{'type': k, 'quantity': v} for k, v in sorted(self.wallet.items())]}

    def account(self):
        self.calls.append('GetInitialData');self.elapsed += 2.3;self.refresh()
        if self.bad_snapshot:
            self._initial[5] = [b'\x00']
        return self.profile()

    def rpc(self, service, method, payload):
        self.calls.append(method);self.elapsed += 1.2
        if self.reject is not None:
            raise RpcError(self.reject)
        if self.transport_error:
            raise self.transport_error
        request = decode(payload);credit = b'';debit = b''
        if method == 'Craft':
            for recipe in request[1]:
                index = int(recipe.decode()[1:]);g = 'g' + str(index);m = 'm' + str(index)
                self.materials[m] -= 2;self.gear[g] += 1;self.wallet[1] -= 10
                credit += field(13, field(1, g) + field(2, 1))
                debit += field(4, field(1, m) + field(2, 2)) + field(1, field(1, 1) + field(2, 10))
        elif method == 'SlotEquipment':
            self.assert_unit = text(request, 1)
            for raw in request[2][:-1] if self.partial else request[2]:
                slot = decode(raw);item = text(slot, 1);self.slots[first(slot, 2)] = item;self.gear[item] -= 1
                debit += field(13, field(1, item) + field(2, 1))
            credit += field(2, self.unit())
        elif method == 'TierUpUnit':
            if len(self.slots) != 6:
                raise AssertionError('Dependent tier-up before all slots were confirmed')
            self.tier = first(request, 2);self.slots = {};credit += field(2, self.unit())
        else:
            raise AssertionError('Unknown native method ' + method)
        self._request_token = 'sequence-' + str(len(self.calls));self.refresh()
        # These are original InventoryDelta/Segment wire tags, not a custom delta.
        return {1: [b'broken' if self.malformed_delta else field(1, credit) + field(2, debit)]}


class NativeGearBatchTests(unittest.TestCase):
    def setUp(self):
        self.equipment, self.crafting = data()
        self.patch = patch.object(traincraft, 'DATA', self.crafting);self.patch.start();self.addCleanup(self.patch.stop)

    def row(self, kind='craft'):
        return {'kind': kind, 'base': 'A', 'name': 'Character A', 'unitId': 'owned-unit', 'target': 'g0' if kind == 'craft' else 1,
                'item': 'g0', 'recipe': 'r0', 'slot': 0, 'credits': 10 if kind == 'craft' else 0,
                'materials': [{'id': 'm0', 'quantity': 2}] if kind == 'craft' else [],
                'equipment': [] if kind == 'craft' else [{'id': 'g0', 'quantity': 1}],
                'gearBatchAllowed': True, 'authorizedGearTarget': 2}

    def plan(self, session, row=None, **kwargs):
        return batch.prepare(session._initial, session.profile(), row or self.row(), equipment_data=self.equipment,
                             crafting_data=self.crafting, craft_step=traincraft.craft_step, credit_limit=kwargs.pop('credit_limit', 100),
                             request_token=session._request_token, **kwargs)

    def runner(self, session, **kwargs):
        runner = batch.NativeGearBatchRunner(session, checkpoint=kwargs.pop('checkpoint', lambda: None), **kwargs)
        runner.accept_fresh_baseline(session.profile());return runner

    def test_native_repeated_recipes_and_slots_confirm_at_one_full_read_per_group(self):
        s = Session();plan = self.plan(s);self.assertEqual(plan.count, 6)
        self.assertEqual([v.decode() for v in decode(plan.payload)[1]], ['r' + str(i) for i in range(6)])
        runner = self.runner(s);profile, result = runner.execute(plan, 'craft-group')
        self.assertEqual(s.calls, ['Craft', 'GetInitialData']);self.assertEqual(result['status'], 'upgraded')
        self.assertEqual(result['creditsSpent'], 60);self.assertEqual(s.wallet[2], 150)
        plan = self.plan(s, self.row('gear-slot'));self.assertEqual(plan.count, 6)
        self.assertEqual(len(decode(plan.payload)[2]), 6)
        _, result = runner.execute(plan, 'equip-group');self.assertEqual(result['status'], 'upgraded')
        self.assertEqual(s.calls, ['Craft', 'GetInitialData', 'SlotEquipment', 'GetInitialData'])

    def test_budget_and_shared_inventory_are_reserved_without_using_same_group_outputs(self):
        s = Session();plan = self.plan(s, credit_limit=25);self.assertEqual((plan.count, plan.credits), (2, 20))
        self.assertIsNone(self.plan(s, credit_limit=9))
        for i in range(6):
            self.crafting['recipes']['r' + str(i)]['ingredients'][0]['id'] = 'shared'
        s.materials = {'shared': 8};s.refresh();plan = self.plan(s)
        self.assertEqual(plan.count, 4);self.assertEqual(plan.material_debits, {'shared': 8})
        # A newly created g0 may not finance recipe r1 inside the same request.
        self.crafting['recipes']['r1']['ingredients'] = [{'type': 11, 'id': 'g0', 'minQuantity': 1, 'maxQuantity': 1}]
        plan = self.plan(s);self.assertNotIn(b'r1', decode(plan.payload)[1])

    def test_reserves_owned_future_slots_and_never_changes_selected_unit_or_target(self):
        s = Session();s.gear['g1'] = 1;s.refresh()
        self.crafting['recipes']['r0']['ingredients'] = [{'type': 11, 'id': 'g1', 'minQuantity': 1, 'maxQuantity': 1}]
        self.assertIsNone(self.plan(s))  # selected r0 cannot consume g1's owned slot
        for change in [{'authorizedGearTarget': 1}, {'base': 'OTHER'}, {'gearBatchAllowed': False}, {'questCounter': {'target': 1}}, {'kind': 'training'}]:
            row = dict(self.row(), **change);self.assertIsNone(self.plan(s, row))

    def test_duplicate_recipe_semantics_are_not_assumed_and_entry_limit_is_bounded(self):
        s = Session();self.equipment['units']['A']['1'] = ['g0'] * 6;s.materials['m0'] = 12;s.refresh()
        self.assertIsNone(self.plan(s))
        self.equipment, self.crafting = data()
        with patch.object(traincraft, 'DATA', self.crafting):
            self.assertEqual(self.plan(Session(), max_entries=3).count, 3)
        for value in [0, 1, 7, True]:
            with self.assertRaises(ValueError):self.plan(Session(), max_entries=value)

    def test_partial_native_application_stops_without_tier_up_retry_or_other_spending(self):
        s = Session(owned=True);s.partial = True;plan = self.plan(s, self.row('gear-slot'));runner = self.runner(s)
        _, result = runner.execute(plan, 'partial');self.assertEqual(result['status'], 'unverified')
        self.assertIn('equipment-slots-not-fully-confirmed', result['mismatches']);self.assertTrue(result['error'])
        with self.assertRaises(batch.UpgradeBatchBlocked):runner.execute(plan, 'another')
        self.assertEqual(s.calls, ['SlotEquipment', 'GetInitialData'])

    def test_empty_or_malformed_receipt_never_substitutes_for_full_snapshot(self):
        s = Session();s.malformed_delta = True;runner = self.runner(s)
        _, result = runner.execute(self.plan(s), 'malformed-delta')
        self.assertTrue(result['snapshotConfirmed']);self.assertEqual(s.calls.count('GetInitialData'), 1)
        s = Session();s.bad_snapshot = True;runner = self.runner(s)
        _, result = runner.execute(self.plan(s), 'bad-snapshot');self.assertFalse(result['snapshotConfirmed'])
        self.assertTrue(result['error'])

    def test_intent_replay_and_stale_session_sequence_do_not_resend(self):
        s = Session();runner = self.runner(s);plan = self.plan(s);runner.execute(plan, 'once')
        _, duplicate = runner.execute(plan, 'once');self.assertTrue(duplicate['duplicate']);self.assertEqual(duplicate['creditsSpent'], 0)
        self.assertEqual(s.calls, ['Craft', 'GetInitialData'])
        s = Session();runner = self.runner(s);plan = self.plan(s);s._request_token = 'changed'
        with self.assertRaises(batch.UpgradeBatchBlocked):runner.execute(plan, 'stale')
        self.assertEqual(s.calls, [])
        s = Session();runner = self.runner(s);plan = self.plan(s);s.wallet[1] -= 1;s.refresh()
        with self.assertRaises(batch.UpgradeBatchBlocked):runner.execute(plan, 'stale-snapshot')

    def test_account_switch_and_same_session_concurrency_are_rejected(self):
        s = Session();runner = self.runner(s);plan = self.plan(s)
        other = batch.NativeGearBatchRunner(s, checkpoint=lambda: None)
        self.assertIs(other.state, runner.state)
        runner.state.lock.acquire()
        try:
            with self.assertRaises(batch.UpgradeBatchBlocked):other.execute(plan, 'parallel')
        finally:runner.state.lock.release()
        s._initial[1] = [b'different-account']
        with self.assertRaises(batch.UpgradeBatchBlocked):runner.accept_fresh_baseline(s.profile())
        self.assertEqual(s.calls, [])

    def test_cancel_rejection_and_transport_uncertainty_never_blind_retry(self):
        class Cancelled(BaseException):pass
        s = Session();plan = self.plan(s);runner = self.runner(s, checkpoint=lambda: (_ for _ in ()).throw(Cancelled()))
        with self.assertRaises(Cancelled):runner.execute(plan, 'cancel')
        self.assertEqual(s.calls, [])
        for failure in [RpcError(9), OSError('transport unavailable'), Cancelled()]:
            s = Session();plan = self.plan(s);runner = self.runner(s)
            s.transport_error = failure
            with self.assertRaises(type(failure)):runner.execute(plan, 'uncertain')
            _, duplicate = runner.execute(plan, 'uncertain');self.assertTrue(duplicate['duplicate']);self.assertTrue(duplicate['error'])
            self.assertEqual(s.calls, ['Craft'])

    def test_receipt_history_is_bounded_and_does_not_retain_raw_profiles(self):
        s = Session();s.wallet[1] = 1000000;s.refresh();runner = self.runner(s)
        for index in range(batch.HISTORY_LIMIT + 3):
            s = runner.session;s.gear = {g: 0 for g in s.gear};s.materials = {'m' + str(i): 2 for i in range(6)};s.refresh()
            runner.accept_fresh_baseline(s.profile());runner.execute(self.plan(s), 'intent-' + str(index))
        self.assertEqual(len(runner.state.history), batch.HISTORY_LIMIT)
        self.assertNotIn('intent-0', runner.state.history)
        self.assertTrue(all(set(row) == {'identity', 'result'} for row in runner.state.history.values()))


def integrated_upgrades():
    """Exercise the real proposed owner hook without modifying its dirty file.

    Once the owner applies it, this simply tests the real imported module.
    Before integration only the exact reviewed live380 source accepts the patch.
    """
    if 'batch_actions' in inspect.signature(upgrades.run).parameters:
        return upgrades
    source = (ROOT / 'helper/upgrades.py').read_bytes()
    if hashlib.sha256(source).hexdigest() != '4c17a1f901dad1db259cba467c9b0524cc907ba1ca145adebab7ec4338554283':
        raise AssertionError('Unreviewed owner source; reconcile the integration patch first')
    lines = source.decode().replace('\r\n', '\n').splitlines(keepends=True)
    patch_lines = (ROOT / 'work/upgrade-batching/upgrades-integration.patch').read_text(encoding='utf-8').splitlines(keepends=True)
    out = [];cursor = 0;index = 0
    while index < len(patch_lines):
        match = re.match(r'@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@', patch_lines[index])
        if not match:
            index += 1;continue
        start = int(match[1]) - (0 if match[2] == '0' else 1)
        out.extend(lines[cursor:start]);cursor = start;index += 1
        while index < len(patch_lines) and not patch_lines[index].startswith('@@'):
            line = patch_lines[index];mark = line[0]
            if mark in (' ', '-'):
                if lines[cursor] != line[1:]:
                    raise AssertionError('Owner integration patch context drift')
                cursor += 1
            if mark in (' ', '+'):
                out.append(line[1:])
            index += 1
    out.extend(lines[cursor:]);module = types.ModuleType('upgrade_batch_integration_fixture')
    module.__file__ = str(ROOT / 'helper/upgrades.py');exec(compile(''.join(out), module.__file__, 'exec'), module.__dict__)
    return module


class UpgradeAllIntegrationTests(unittest.TestCase):
    def test_default_grouping_preserves_budget_and_one_native_request_limit(self):
        equipment, crafting = data();candidate = integrated_upgrades()
        requirements = [{'base': 'A', 'name': 'Character A', 'kind': 'gear', 'target': 2}]
        with patch.object(candidate, 'DATA', equipment), patch.object(traincraft, 'DATA', crafting):
            s = Session()
            _, result = candidate.run(s, {'legendGoal': 'chosen-targets', 'creditLimit': 25}, lambda value: None,
                                      requirements=requirements, enrich_result=False)
            self.assertIsNone(result['error']);self.assertEqual(result['creditsSpent'], 20)
            self.assertEqual(len(s.slots), 2);self.assertEqual(s.tier, 1);self.assertEqual(s.wallet[2], 150)
            self.assertEqual(s.calls, ['GetInitialData', 'Craft', 'GetInitialData', 'SlotEquipment', 'GetInitialData'])
            s = Session()
            _, result = candidate.run(s, {'legendGoal': 'chosen-targets', 'creditLimit': 100}, lambda value: None,
                                      requirements=requirements, enrich_result=False, max_actions=1)
            self.assertEqual(s.calls, ['GetInitialData', 'Craft', 'GetInitialData'])
            self.assertEqual(result['creditsSpent'], 60);self.assertEqual(len(s.slots), 0)

    def test_upgrade_loop_propagates_cancel_and_stops_after_ambiguous_applied_group(self):
        from job_control import JobCancelled
        from urllib.error import URLError
        equipment, crafting = data();candidate = integrated_upgrades()
        requirements = [{'base': 'A', 'name': 'Character A', 'kind': 'gear', 'target': 2}]
        with patch.object(candidate, 'DATA', equipment), patch.object(traincraft, 'DATA', crafting):
            s = Session();s.transport_error = JobCancelled('fixture cancelled')
            with self.assertRaises(JobCancelled):
                candidate.run(s, {'legendGoal': 'chosen-targets', 'creditLimit': 100}, lambda value: None,
                              requirements=requirements, enrich_result=False)
            self.assertEqual(s.calls, ['GetInitialData', 'Craft'])
            s = Session();send = s.rpc
            def applied_then_lost(service, method, payload):
                send(service, method, payload)
                raise URLError('fixture response lost after native apply')
            s.rpc = applied_then_lost
            _, result = candidate.run(s, {'legendGoal': 'chosen-targets', 'creditLimit': 100}, lambda value: None,
                                      requirements=requirements, enrich_result=False)
            self.assertTrue(result['error']);self.assertEqual(s.calls, ['GetInitialData', 'Craft'])
            self.assertEqual(s.wallet[1], 940);self.assertEqual(s.slots, {});self.assertEqual(s.tier, 1)
            self.assertTrue(s._native_gear_batch_state.blocked)

    def test_same_complete_tier_uses_fewer_real_native_requests_and_refreshes(self):
        equipment, crafting = data();candidate = integrated_upgrades();baseline = Session();grouped = Session()
        payload = {'legendGoal': 'chosen-targets', 'creditLimit': 100}
        requirements = [{'base': 'A', 'name': 'Character A', 'kind': 'gear', 'target': 2}]
        with patch.object(upgrades, 'DATA', equipment), patch.object(candidate, 'DATA', equipment), patch.object(traincraft, 'DATA', crafting):
            old_options = {'batch_actions': False} if 'batch_actions' in inspect.signature(upgrades.run).parameters else {}
            _, old = upgrades.run(baseline, payload, lambda value: None, requirements=requirements, enrich_result=False, **old_options)
            _, new = candidate.run(grouped, payload, lambda value: None, requirements=requirements, enrich_result=False, batch_actions=True)
        self.assertIsNone(old['error']);self.assertIsNone(new['error'])
        self.assertEqual((baseline.tier, grouped.tier), (2, 2));self.assertEqual(baseline.wallet, grouped.wallet)
        self.assertEqual(baseline.gear, grouped.gear);self.assertEqual(baseline.materials, grouped.materials)
        self.assertEqual((old['creditsSpent'], new['creditsSpent']), (60, 60))
        self.assertEqual(baseline.calls.count('GetInitialData'), 14)
        self.assertEqual(grouped.calls.count('GetInitialData'), 4)
        self.assertEqual(grouped.calls, ['GetInitialData', 'Craft', 'GetInitialData', 'SlotEquipment', 'GetInitialData', 'TierUpUnit', 'GetInitialData'])
        self.assertEqual(len(baseline.calls), 27);self.assertEqual(len(grouped.calls), 7)
        self.assertAlmostEqual(baseline.elapsed, 47.8);self.assertAlmostEqual(grouped.elapsed, 12.8)
        report = {'schema': 1, 'scenario': 'same-selected-unit-one-complete-tier-six-distinct-ready-recipes',
                  'nativeMutationDelaySeconds': 1.2, 'snapshotDelaySeconds': 2.3,
                  'baseline': {'requests': len(baseline.calls), 'fullSnapshots': baseline.calls.count('GetInitialData'), 'elapsedSeconds': round(baseline.elapsed, 3)},
                  'candidate': {'requests': len(grouped.calls), 'fullSnapshots': grouped.calls.count('GetInitialData'), 'elapsedSeconds': round(grouped.elapsed, 3)},
                  'sameConfirmedFinalState': True, 'sameCreditsSpent': 60, 'crystalsSpent': 0,
                  'liveBenchmark': False, 'gameRequestsSent': 0}
        (ROOT / 'work/upgrade-batching').mkdir(parents=True, exist_ok=True)
        (ROOT / 'work/upgrade-batching/benchmark.json').write_text(json.dumps(report, indent=2), encoding='utf-8')

    def test_partial_group_stops_before_tier_and_slot_action_quests_stay_single_step(self):
        equipment, crafting = data();candidate = integrated_upgrades()
        with patch.object(candidate, 'DATA', equipment), patch.object(traincraft, 'DATA', crafting):
            s = Session(owned=True);s.partial = True
            _, result = candidate.run(s, {'legendGoal': 'chosen-targets', 'creditLimit': 100}, lambda value: None,
                                      requirements=[{'base': 'A', 'name': 'A', 'kind': 'gear', 'target': 2}], enrich_result=False)
            self.assertTrue(result['error']);self.assertEqual(s.calls, ['GetInitialData', 'SlotEquipment', 'GetInitialData'])
            s = Session(owned=True)
            row = candidate.quotes(s._initial, s.profile(), 'chosen-targets', requirements=[{'base': 'A', 'name': 'A', 'kind': 'gear', 'target': 2, 'slotCounter': True}])[0]
            self.assertFalse(row['gearBatchAllowed'])
            self.assertIsNone(batch.prepare(s._initial, s.profile(), row, equipment_data=equipment, crafting_data=crafting,
                                            craft_step=traincraft.craft_step, credit_limit=100))


if __name__ == '__main__':
    unittest.main()
