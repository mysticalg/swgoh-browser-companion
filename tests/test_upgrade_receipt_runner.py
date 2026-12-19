"""Sequential response receipts reduce reads without weakening reconciliation."""
import copy
import unittest
from unittest.mock import patch

from test_upgrade_batch import Session, data
import test_upgrade_batch as fixture
import traincraft
import upgrades
import upgrade_batch as batches
from upgrade_receipt_runner import DeferredGearRunner, managed
from protocol import RpcError


class ReceiptRunnerTests(unittest.TestCase):
    def setUp(self):
        self.equipment, self.crafting = data()
        context = patch.object(traincraft, 'DATA', self.crafting)
        context.start(); self.addCleanup(context.stop)

    def runner(self, session, **options):
        runner = DeferredGearRunner(session, checkpoint=lambda: None, **options)
        runner.accept_fresh_baseline(session.profile())
        return runner

    def plan(self, session, runner, kind='craft', index=0, **options):
        row = fixture.NativeGearBatchTests().row(kind)
        row.update(item='g'+str(index), recipe='r'+str(index), slot=index)
        if kind == 'craft':
            row.update(target=row['item'], materials=[dict(id='m'+str(index), quantity=2)])
        else:
            row['equipment'] = [dict(id=row['item'], quantity=1)]
        return batches.prepare(session._initial, runner.profile, row,
                               equipment_data=self.equipment, crafting_data=self.crafting,
                               craft_step=traincraft.craft_step, credit_limit=100,
                               request_token=session._request_token, min_entries=1, **options)

    def test_craft_then_equip_uses_receipts_until_one_final_read(self):
        session = Session(); runner = self.runner(session)
        for kind in ('craft', 'gear-slot'):
            profile, result = runner.execute(self.plan(session, runner, kind), kind)
            self.assertTrue(result['responseConfirmed'])
            self.assertFalse(result['snapshotConfirmed'])
        self.assertEqual(session.calls, ['Craft', 'SlotEquipment'])
        self.assertEqual(profile['currencies'][0]['quantity'], 940)
        profile, issues = runner.settle()
        self.assertEqual(issues, [])
        self.assertEqual(session.calls, ['Craft', 'SlotEquipment', 'GetInitialData'])
        self.assertEqual(len(session.slots), 6)
        self.assertFalse(runner.pending)

    def test_burst_is_capped_at_six_serial_requests(self):
        session = Session(); runner = self.runner(session)
        for index in (0, 2, 4):
            _, result = runner.execute(self.plan(session, runner, index=index, max_entries=2), 'craft'+str(index))
            self.assertTrue(result['responseConfirmed'])
        for index in (0, 2, 4):
            _, result = runner.execute(self.plan(session, runner, 'gear-slot', index, max_entries=2), 'slot'+str(index))
        self.assertEqual(session.calls, ['Craft']*3+['SlotEquipment']*3+['GetInitialData'])
        self.assertEqual(result['confirmationSource'], 'batch-snapshot')
        self.assertTrue(result['snapshotConfirmed'])
        self.assertFalse(runner.pending)
        runner.settle()
        self.assertEqual(session.calls.count('GetInitialData'), 1)

    def test_single_recipe_is_confirmed_without_intermediate_read(self):
        session = Session(); session.materials = {'m0': 2}; session.refresh()
        runner = self.runner(session); plan = self.plan(session, runner)
        self.assertEqual(plan.count, 1)
        _, result = runner.execute(plan, 'single')
        self.assertTrue(result['responseConfirmed'])
        self.assertEqual(session.calls, ['Craft'])
        self.assertEqual(runner.settle()[1], [])

    def test_unknown_receipt_falls_back_once_and_does_not_replay(self):
        session = Session(); runner = self.runner(session)
        runner.execute(self.plan(session, runner, max_entries=2), 'first')
        session.malformed_delta = True
        plan = self.plan(session, runner, index=2, max_entries=2)
        _, result = runner.execute(plan, 'second')
        self.assertTrue(result['snapshotConfirmed'])
        self.assertEqual(session.calls, ['Craft', 'Craft', 'GetInitialData'])
        self.assertEqual(result['creditsSpent'], 20)
        _, duplicate = runner.execute(plan, 'second')
        self.assertTrue(duplicate['duplicate'])
        self.assertEqual(session.calls, ['Craft', 'Craft', 'GetInitialData'])
        self.assertFalse(runner.pending)

    def test_partial_slot_receipt_falls_back_and_blocks_next_mutation(self):
        session = Session(owned=True); session.partial = True; runner = self.runner(session)
        _, result = runner.execute(self.plan(session, runner, 'gear-slot'), 'partial')
        self.assertEqual(result['status'], 'unverified')
        self.assertEqual(session.calls, ['SlotEquipment', 'GetInitialData'])
        with self.assertRaises(batches.UpgradeBatchBlocked):
            runner.execute(self.plan(session, runner, 'gear-slot', 5), 'next')
        self.assertEqual(len(session.calls), 2)

    def test_final_wallet_disagreement_blocks_next_mutation(self):
        session = Session(); runner = self.runner(session)
        runner.execute(self.plan(session, runner, max_entries=2), 'first')
        session.wallet[2] -= 1
        _, issues = runner.settle()
        self.assertIn('receipt-currencies-mismatch', issues)
        with self.assertRaises(batches.UpgradeBatchBlocked):
            runner.execute(self.plan(session, runner, index=2), 'next')
        self.assertEqual(session.calls, ['Craft', 'GetInitialData'])

    def test_lost_final_read_rolls_back_private_projection_and_never_replays(self):
        session = Session(); original = copy.deepcopy(session._initial)
        @managed
        def action(session):
            runner = self.runner(session, snapshot=lambda: (_ for _ in ()).throw(OSError('offline')))
            runner.execute(self.plan(session, runner), 'first')
            runner.settle()
        with self.assertRaises(OSError): action(session)
        self.assertEqual(session._initial, original)
        self.assertEqual(session.calls, ['Craft'])
        self.assertTrue(session._native_gear_batch_state.blocked)
        self.assertFalse(hasattr(session, '_upgrade_receipt_scope'))

    def test_cancel_between_receipts_restores_full_baseline_and_retains_cost_facts(self):
        from job_control import JobCancelled
        session = Session(); original = copy.deepcopy(session._initial)
        @managed
        def action(session):
            runner = self.runner(session)
            runner.execute(self.plan(session, runner), 'first')
            raise JobCancelled('stopped')
        with self.assertRaises(JobCancelled): action(session)
        self.assertEqual(session._initial, original)
        self.assertEqual(session.wallet[1], 940)
        self.assertEqual(session._native_gear_batch_state.history['first']['result']['creditsSpent'], 60)
        self.assertEqual(session.calls, ['Craft'])

    def test_owner_stops_on_following_rejection_without_publishing_projection(self):
        session = Session(); original = copy.deepcopy(session._initial)
        def observe(value): session.reject = 3
        with patch.object(upgrades, 'DATA', self.equipment), patch.object(upgrades, 'finish_snapshot') as finish:
            profile, result = upgrades.run(session, {'legendGoal': 'chosen-targets', 'creditLimit': 100}, observe,
                requirements=[dict(base='A', name='A', kind='gear', target=2)])
        self.assertTrue(result['error']); self.assertTrue(result['spendingUncertain'])
        self.assertEqual(result['creditsSpent'], 60)
        self.assertEqual(profile['currencies'][0]['quantity'], 1000)
        self.assertEqual(session._initial, original)
        self.assertEqual(session.calls, ['GetInitialData', 'Craft', 'SlotEquipment'])
        finish.assert_not_called()


if __name__ == '__main__': unittest.main()
