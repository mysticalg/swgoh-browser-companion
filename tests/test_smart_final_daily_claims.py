"""Snapshot2 readiness and genuine claim receipts; no saved account access."""
from contextlib import ExitStack
import unittest
from unittest.mock import patch

from test_coliseum_upgrades import setUpModule
from snapshot_native_fixture import NativeFixture, NOW
import account_updates
import activities
import free_rewards
import smart
import smart_snapshot
from protocol import account_snapshot, decode, field, first, text

DAILY = 'daily_fixture_final'
ALL = 'daily_fixture_finish_all'


class FinalAccount(NativeFixture):
    def __init__(self, *, mode='grant', aggregate=False, aggregate_push=True, reset=False):
        super().__init__()
        self.mode, self.aggregate, self.aggregate_push, self.reset = mode, aggregate, aggregate_push, reset
        self.reads = 0; self.claims = []; self.done = set(); self.aggregate_ready = False

    def status(self, identity, *, current=None, claimed=None):
        if current is None:current = int(self.aggregate_ready) if identity == ALL else int(self.reads >= 2)
        if claimed is None:claimed = identity in self.done
        return field(1, identity) + field(2, current) + field(3, 1) + field(4, int(claimed)) + field(5, NOW + 86400)

    def initial(self):
        initial = super().initial()
        initial[22] = [NOW + (172800 if self.reset and self.reads >= 2 else 86400)]
        initial[21] = [self.status(DAILY)] + ([self.status(ALL)] if self.aggregate else [])
        return initial

    def rpc(self, service, method, payload=b''):
        self.calls.append(method); self._last_rpc_updates = []
        if method == 'GetInitialData':
            self.reads += 1
            if self.reset and self.reads >= 2:self.server_time = NOW + 86401
            return self.initial()
        if (service, method) != ('ChallengeRpc', 'ClaimChallenge'):
            raise AssertionError('Unexpected fixture request: ' + service + '.' + method)
        identity = text(decode(payload), 1); self.claims.append(identity); self.done.add(identity)
        if self.mode == 'lost':raise OSError('fixture reply lost')
        updates = []
        if self.mode in ('push', 'badpush'):updates.append(self.status(identity, claimed=True))
        if self.mode == 'wrongpush':updates.append(self.status(ALL, claimed=True))
        if identity == DAILY and self.aggregate and self.aggregate_push:
            self.aggregate_ready = True; updates.append(self.status(ALL))
        if updates:
            body = b''.join(field(1, row) for row in updates)
            if self.mode == 'badpush':body += field(99, 1)
            self._last_rpc_updates = [field(2, 'CHALLENGE_UPDATE') + field(3, body)]
        if self.mode in ('push', 'wrongpush', 'unknown'):return {}
        return {1: [field(1, field(1, field(1, 1) + field(2, 10)))]}


class FinalDailyClaims(unittest.TestCase):
    def execute(self, account, *, steps=None, fatal=False):
        metadata = {identity: dict(type=1, nameKey=identity, descKey=identity) for identity in (DAILY, ALL)}
        with ExitStack() as stack:
            stack.enter_context(patch.dict(activities.DATA['challenges'], metadata))
            stack.enter_context(patch.dict(free_rewards.CATALOGUE['challenges'], metadata))
            stack.enter_context(patch.object(account_updates, 'publish'))
            stack.enter_context(patch.object(account_updates, 'publish_projection'))
            stack.enter_context(patch.object(account_updates, 'operation_scope', return_value='final-daily-fixture'))
            # Ordinary stage claims intentionally cannot see snapshot2's new
            # readiness. All other selected daily activities are native no-ops.
            stack.enter_context(patch.object(free_rewards, 'claim_all_free', side_effect=lambda session:
                (account_snapshot(session), dict(results=[], error=None))))
            if fatal:
                @smart_snapshot.tracked(end_only=True)
                def failed_job(session):
                    profile = account_snapshot(session)
                    session._smart_snapshot.daily_completion_requested = True
                    return profile, dict(results=[], error='prior mutation failed', running=False)
                return failed_job(account)
            return smart.run(account, dict(steps=['dailies'] if steps is None else steps,
                crystalLimit=0, autoUpgrades=False, autoResources=False,eventsRoutine=False,shipmentRoutine=False,
                galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False), lambda value: None)

    def test_minimal_daily_payload_claims_snapshot2_ready_reward_without_third_read(self):
        account = FinalAccount()
        profile, report = self.execute(account)
        self.assertIsNone(report['error'], report)
        self.assertEqual(account.calls, ['GetInitialData', 'GetInitialData', 'ClaimChallenge'])
        self.assertEqual(report['snapshotStats']['remoteSnapshots'], 2)
        self.assertEqual(report['snapshotStats']['fallbacks'], 0)
        self.assertTrue(report['finalDailyProof']['complete'])
        self.assertEqual(report['finalDailyProof']['claimed'], 1)
        self.assertEqual(report['finalDailyRewardPickup']['claimed'], 1)
        self.assertEqual(report['rewards'][0]['quantity'], 10)
        self.assertEqual(profile['snapshotSource'], 'final-account-and-accepted-daily-claims')
        self.assertFalse(profile['pendingReconciliation'])

    def test_matching_native_claimed_push_confirms_zero_grant(self):
        account = FinalAccount(mode='push')
        _, report = self.execute(account)
        self.assertTrue(report['finalDailyProof']['complete'], report)
        self.assertEqual(report['finalDailyRewardPickup']['results'][0]['confirmation'], 'native claimed-status push')
        self.assertEqual(account.calls.count('GetInitialData'), 2)

    def test_finish_all_is_claimed_only_after_actual_native_readiness_push(self):
        account = FinalAccount(aggregate=True)
        _, report = self.execute(account)
        self.assertEqual(account.claims, [DAILY, ALL])
        self.assertTrue(report['finalDailyProof']['complete'], report)
        self.assertEqual(account.calls.count('GetInitialData'), 2)

    def test_no_finish_all_push_leaves_honest_nonfatal_incomplete_result(self):
        account = FinalAccount(aggregate=True, aggregate_push=False)
        _, report = self.execute(account)
        self.assertEqual(account.claims, [DAILY])
        self.assertIsNone(report['error'])
        self.assertTrue(report['completedWithErrors'])
        self.assertFalse(report['finalDailyProof']['complete'])
        self.assertEqual(report['finalDailyProof']['remaining'][0]['id'], ALL)
        self.assertFalse(report['finalDailyProof']['remaining'][0]['ready'])

    def test_unknown_ack_or_lost_reply_never_confirms_claim_or_retries(self):
        for mode in ('unknown', 'wrongpush', 'lost'):
            account = FinalAccount(mode=mode)
            with self.subTest(mode=mode):
                profile, report = self.execute(account)
                self.assertEqual(account.claims, [DAILY])
                self.assertFalse(report['finalDailyProof']['complete'])
                self.assertFalse(report['finalDailyProof']['verified'])
                self.assertTrue(report['completedWithErrors'])
                self.assertTrue(profile['pendingReconciliation'])
                self.assertEqual(account.calls.count('GetInitialData'), 2)

    def test_already_claimed_daily_needs_no_post_final_mutation(self):
        account = FinalAccount(); account.done.add(DAILY)
        _, report = self.execute(account)
        self.assertFalse(account.claims)
        self.assertTrue(report['finalDailyProof']['complete'])
        self.assertEqual(report['finalDailyRewardPickup']['claimed'], 0)
        self.assertEqual(account.calls, ['GetInitialData', 'GetInitialData'])

    def test_new_daily_period_defers_all_post_final_mutations(self):
        account = FinalAccount(reset=True)
        _, report = self.execute(account)
        self.assertFalse(account.claims)
        self.assertFalse(report['finalDailyProof']['complete'])
        self.assertEqual(account.calls.count('GetInitialData'), 2)

    def test_unknown_push_does_not_confirm_but_retains_the_actual_grant(self):
        account = FinalAccount(mode='badpush')
        _, report = self.execute(account)
        self.assertFalse(report['finalDailyProof']['complete'])
        self.assertEqual(account.claims, [DAILY])
        self.assertEqual(report['rewards'][0]['quantity'], 10)
        self.assertEqual(account.calls.count('GetInitialData'), 2)

    def test_fatal_run_error_does_not_authorize_final_claims(self):
        account = FinalAccount()
        _, report = self.execute(account, fatal=True)
        self.assertEqual(report['error'], 'prior mutation failed')
        self.assertFalse(account.claims)
        self.assertFalse(report['finalDailyProof']['complete'])

    def test_unconfirmed_gac_final_claim_stops_ordinary_daily_pickup(self):
        import grand_arena_quests
        account = FinalAccount()
        def unconfirmed(session, local, profile):
            session._gac_final_reward_claims = dict(error='unconfirmed GAC final claim', results=[])
            return profile
        with patch.object(grand_arena_quests, 'claim_after_final_snapshot', side_effect=unconfirmed):
            _, report = self.execute(account)
        self.assertFalse(account.claims)
        self.assertFalse(report['finalDailyProof']['complete'])
        self.assertEqual(report['error'], 'unconfirmed GAC final claim')

    def test_without_selected_dailies_never_installs_daily_claim_scope(self):
        account = FinalAccount()
        _, report = self.execute(account, steps=[])
        self.assertFalse(account.claims)
        self.assertNotIn('finalDailyProof', report)

    def test_idle_registry_reload_adopts_the_final_daily_owner_wrapper(self):
        import importlib, actions
        importlib.reload(actions)
        account = FinalAccount()
        _, report = self.execute(account)
        self.assertTrue(report['finalDailyProof']['complete'], report)
        self.assertEqual(account.calls.count('GetInitialData'), 2)


if __name__ == '__main__':unittest.main()
