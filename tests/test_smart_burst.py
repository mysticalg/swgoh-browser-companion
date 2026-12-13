"""Offline native payload/resource/ordering tests; never creates a game Session."""
import copy
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import statistics
import sys
import threading
import time
import unittest
import urllib.error

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
from protocol import decode, field, first, text, RpcError
from job_control import JobCancelled
import smart_burst as burst


def identifier(campaign, node):
    return field(1, campaign) + field(2, 'M01') + field(3, node) + field(4, 4) + field(5, 'Mi01')


IDENTIFIERS = [identifier('C01L', 'N01'), identifier('C01D', 'N02'), identifier('C01H', 'N03')]
KEYS = ['C01L:M01:N01:4:Mi01', 'C01D:M01:N02:4:Mi01', 'C01H:M01:N03:4:Mi01']
MISSIONS = {
    key: dict(campaign=key.split(':')[0], grind=True, cap='', cooldown='', conditionalCost=[],
              cost=[dict(id='CANTINAPVE' if i == 2 else 'PVE', type=8,
                         minQuantity=8 if i == 2 else 6, maxQuantity=8 if i == 2 else 6)])
    for i, key in enumerate(KEYS)
}
TARGETS = [dict(nodeId=k, count=2) for k in KEYS]


class FixtureSession:
    def __init__(self, account='101', *, fault=None, rpc_delay=0, read_delay=0,
                 on_send=None, on_done=None):
        self.profile = dict(allyCode=account, level=85, xp=0, serverTime=1000,
                            snapshotRevision=1, currencies=[dict(type=1, quantity=0),
                            dict(type=2, quantity=50), dict(type=15, quantity=1000)],
                            energy=[dict(type=1, current=100000, regenSeconds=360),
                                    dict(type=5, current=100000, regenSeconds=720)])
        self.gear = 0; self.reads = 0; self.calls = []; self.read_tokens = []; self._request_token = '0'
        self.fault = fault; self.rpc_delay = rpc_delay; self.read_delay = read_delay
        self.on_send = on_send; self.on_done = on_done
        self.guard = threading.Lock(); self.sent = threading.Event(); self.release = None
        self.sync()

    def sync(self):
        player = field(19, int(self.profile['allyCode'])) + field(3, self.profile['level'])
        for row in self.profile['energy']:
            energy = field(1, row['type']) + field(2, self.profile['serverTime'])
            energy += field(3, row['current']) + field(4, row['regenSeconds'])
            player += field(4, energy)
        inventory = field(10, field(1, 'test-gear') + field(2, self.gear))
        inventory += b''.join(field(9, field(1, r['type']) + field(2, r['quantity']))
                              for r in self.profile['currencies'])
        self._initial = {1: [b'fixture-player-' + self.profile['allyCode'].encode()],
                         2: [player], 5: [inventory],
                         62: [field(1, i) + field(2, 7) for i in IDENTIFIERS]}

    def account(self):
        if not self.guard.acquire(blocking=False):
            raise AssertionError('A snapshot overlapped another same-Session request')
        try:
            self.reads += 1; self.read_tokens.append(self._request_token)
            if self.read_delay:
                time.sleep(self.read_delay)
            if self.fault == 'read-error':
                raise OSError('redacted fixture read failed')
            self._request_token = str(int(self._request_token) + 1)
            self.profile['serverTime'] += 1; self.profile['snapshotRevision'] += 1
            self.sync()
            return copy.deepcopy(self.profile)
        finally:
            self.guard.release()

    def rpc(self, service, method, payload):
        if not self.guard.acquire(blocking=False):
            raise AssertionError('Concurrent request used the same Session')
        try:
            self.assert_endpoint = (service, method)
            self.calls.append((payload, self._request_token)); self.sent.set()
            if self.on_send:
                self.on_send(self.profile['allyCode'])
            if self.release:
                self.release.wait(2)
            if self.rpc_delay:
                time.sleep(self.rpc_delay)
            if self.fault == 'server-reject':
                raise RpcError(3)
            request = decode(payload)
            assert first(request, 2) == 1 and set(request) == {1, 2}
            selected = request[1][:1] if self.fault in ('partial', 'timeout') else request[1]
            count = 0
            for raw in selected:
                target = decode(raw); n = first(target, 2)
                assert set(target) == {1, 2}
                index = IDENTIFIERS.index(first(target, 1)); count += n
                kind, cost = (5, 8) if index == 2 else (1, 6)
                energy = next(e for e in self.profile['energy'] if e['type'] == kind)
                energy['current'] -= n * cost
            self.profile['currencies'][0]['quantity'] += count * 10
            self.profile['currencies'][2]['quantity'] -= count
            self.gear += count
            if self.fault == 'timeout':
                raise urllib.error.URLError('sensitive fixture address/token must never reach diagnostics')
            self._request_token = str(int(self._request_token) + 1)
            credit = field(1, field(1, 1) + field(2, count * 10))
            credit += field(13, field(1, 'test-gear') + field(2, count))
            debit = field(1, field(1, 15) + field(2, count - 1 if self.fault == 'receipt' else count))
            if self.fault == 'unknown-field':
                credit += field(25, 1)
            if self.fault == 'missing-drop':
                self.gear -= 1
            if self.fault == 'crystal-debit':
                self.profile['currencies'][1]['quantity'] -= 1
            if self.on_done:
                self.on_done(self.profile['allyCode'])
            return {2: [field(1, credit) + field(2, debit) + field(4, 'native-batch') + field(6, 2)]}
        finally:
            self.guard.release()


def runner(session, **options):
    options.setdefault('limit', 3)  # fixtures explicitly opt in; production default is 1
    return burst.NativeSimBurstRunner(session, checkpoint=lambda: None, **options)


def plan(value, targets=TARGETS):
    return value.prepare(copy.deepcopy(value.session.profile), targets, missions=MISSIONS)


class NativeSimBurstTests(unittest.TestCase):
    def test_original_repeated_request_layout_and_atomic_reservation(self):
        s = FixtureSession(); r = runner(s); p = plan(r)
        wire = decode(p.payload)
        self.assertEqual(len(wire[1]), 3)
        self.assertEqual([first(decode(x), 1) for x in wire[1]], IDENTIFIERS)
        self.assertEqual([first(decode(x), 2) for x in wire[1]], [2, 2, 2])
        self.assertEqual(p.requested_energy, ((1, 24), (5, 16)))
        self.assertEqual(p.requested_sims, 6)
        self.assertNotIn('test-gear', repr(p))
        self.assertEqual(s.calls, [])

    def test_group_debits_and_receipt_items_must_match_one_final_snapshot(self):
        s = FixtureSession(); r = runner(s)
        result = r.execute(plan(r), 'intent-1')
        self.assertEqual((len(s.calls), s.reads), (1, 1))
        self.assertEqual(s.assert_endpoint, ('BattleRpc', 'RedeemGrindTicketsMulti'))
        self.assertEqual(result['status'], 'resource-confirmed')
        self.assertEqual(result['profile']['currencies'][0]['quantity'], 60)
        self.assertEqual(s.gear, 6)
        self.assertEqual(result['rewardScope'], 'whole-native-burst')
        self.assertFalse(result['questProgressConfirmed'])
        self.assertNotIn('rewards', result['targets'][0])

    def test_production_default_does_not_silently_enable_three_targets(self):
        s = FixtureSession()
        r = burst.NativeSimBurstRunner(s, checkpoint=lambda: None)
        self.assertEqual(r.limit, 1)
        with self.assertRaises(ValueError):
            plan(r)
        self.assertEqual(s.calls, [])

    def test_mixed_energy_bonus_and_ordinary_regeneration_are_checked(self):
        s = FixtureSession(); original = s.rpc
        def rpc(*args):
            response = original(*args)
            delta = decode(response[2][0]); credit = first(delta, 1)
            credit += field(15, field(1, 1) + field(2, 20))
            credit += field(15, field(1, 5) + field(2, 10))
            response[2] = [field(1, credit) + field(2, first(delta, 2))]
            s.profile['energy'][0]['current'] += 20
            s.profile['energy'][1]['current'] += 10
            return response
        s.rpc = rpc
        original_read = s.account
        def snapshot():
            # One ordinary regeneration tick is explicitly permitted.
            s.profile['energy'][0]['current'] += 1
            return original_read()
        r = runner(s, snapshot=snapshot)
        self.assertEqual(r.execute(plan(r), 'bonus')['status'], 'resource-confirmed')

    def test_unexplained_energy_loss_or_wrong_account_never_confirms(self):
        for wrong_account in (False, True):
            s = FixtureSession(); original_read = s.account
            def snapshot():
                if wrong_account:
                    s.profile['allyCode'] = '202'
                else:
                    s.profile['energy'][1]['current'] -= 2
                return original_read()
            r = runner(s, snapshot=snapshot)
            result = r.execute(plan(r), 'mismatch')
            self.assertEqual(result['status'], 'unconfirmed')
            self.assertTrue(result['requiresReconciliation'])
            self.assertNotIn('response', result)

    def test_combined_energy_tickets_and_total_sim_limit_fail_before_send(self):
        for mutation in ('energy', 'tickets', 'sims'):
            with self.subTest(mutation=mutation):
                s = FixtureSession(); r = runner(s); targets = copy.deepcopy(TARGETS)
                if mutation == 'energy':
                    s.profile['energy'][0]['current'] = 20  # both single rows fit; combined does not
                if mutation == 'tickets':
                    s.profile['currencies'][2]['quantity'] = 5
                if mutation == 'sims':
                    targets = [dict(nodeId=k, count=10) for k in KEYS]
                s.sync()
                with self.assertRaises(burst.BurstBlocked):
                    plan(r, targets)
                self.assertEqual((len(s.calls), s.reads), (0, 0))

    def test_capped_cooldown_conditional_event_and_uncleared_nodes_are_excluded(self):
        for key, value in [('cap', 'daily-cap'), ('cooldown', 'cooldown'),
                           ('conditionalCost', [1]), ('campaign', 'EVENTS'), ('grind', False)]:
            with self.subTest(key=key):
                s = FixtureSession(); m = copy.deepcopy(MISSIONS); m[KEYS[0]][key] = value
                with self.assertRaises(ValueError):
                    runner(s).prepare(s.profile, TARGETS, missions=m)
                self.assertEqual(s.calls, [])
        s = FixtureSession(); s._initial[62][0] = field(1, IDENTIFIERS[0]) + field(2, 3)
        with self.assertRaises(ValueError):
            plan(runner(s))

    def test_bad_counts_duplicate_ids_missing_account_and_cap_are_rejected(self):
        for count in (0, -1, 21, True, 1.5):
            with self.assertRaises(ValueError):
                plan(runner(FixtureSession()), [dict(nodeId=KEYS[0], count=count)])
        with self.assertRaises(ValueError):
            plan(runner(FixtureSession()), [TARGETS[0], TARGETS[0]])
        for limit in (0, 4, True):
            with self.assertRaises(ValueError):
                runner(FixtureSession(), limit=limit)
        s = FixtureSession(); s.profile['allyCode'] = '202'
        with self.assertRaises(ValueError):
            plan(runner(s))
        with self.assertRaises(ValueError):
            plan(runner(FixtureSession(), limit=1))

    def test_session_token_or_snapshot_change_rejects_stale_plan(self):
        for kind in ('token', 'initial'):
            s = FixtureSession(); r = runner(s); p = plan(r)
            if kind == 'token':
                s._request_token = 'changed'
            else:
                s._initial[21] = [field(1, 'changed-quest-state')]
            with self.assertRaises(burst.BurstBlocked):
                r.execute(p, 'stale')
            self.assertEqual((len(s.calls), s.reads), (0, 0))

    def test_stale_public_wallet_energy_or_level_cannot_make_a_spending_plan(self):
        for changed in ('wallet', 'energy', 'level'):
            s = FixtureSession()
            if changed == 'wallet':
                s.profile['currencies'][2]['quantity'] += 10
            elif changed == 'energy':
                s.profile['energy'][0]['current'] += 10
            else:
                s.profile['level'] -= 1
            with self.assertRaises(ValueError):
                plan(runner(s))
            self.assertEqual(s.calls, [])

    def test_partial_unknown_item_crystal_loss_or_bad_receipt_holds_further_work(self):
        for fault in ('partial', 'receipt', 'unknown-field', 'missing-drop', 'crystal-debit'):
            with self.subTest(fault=fault):
                s = FixtureSession(fault=fault); r = runner(s)
                result = r.execute(plan(r), 'partial')
                self.assertEqual(result['status'], 'unconfirmed')
                self.assertNotIn('response', result)
                self.assertTrue(result['requiresReconciliation'])
                self.assertEqual((len(s.calls), s.reads), (1, 1))
                with self.assertRaises(burst.BurstBlocked):
                    plan(r)

    def test_timeout_is_not_replayed_and_diagnostics_do_not_echo_reason(self):
        s = FixtureSession(fault='timeout'); r = runner(s); p = plan(r)
        result = r.execute(p, 'timeout')
        self.assertEqual(result['failure'], dict(kind='transport-or-response-unknown', errorType='URLError'))
        self.assertNotIn('sensitive', json.dumps(result))
        r.accept_reconciled_baseline(result['profile'])
        with self.assertRaises(burst.BurstBlocked):
            r.execute(plan(r), 'timeout')
        self.assertEqual((len(s.calls), s.reads), (1, 1))

    def test_native_rejection_is_distinct_and_does_not_imply_atomic_failure(self):
        s = FixtureSession(fault='server-reject'); r = runner(s)
        result = r.execute(plan(r), 'rejected')
        self.assertEqual(result['status'], 'server-rejected')
        self.assertEqual(result['failure'], dict(kind='server-rejected', code=3))
        self.assertTrue(result['requiresReconciliation'])
        self.assertFalse(result['questProgressConfirmed'])
        self.assertEqual((len(s.calls), s.reads), (1, 1))

    def test_missing_final_read_requires_new_read_and_explicit_acceptance(self):
        s = FixtureSession(fault='read-error'); r = runner(s)
        result = r.execute(plan(r), 'read-failure')
        self.assertEqual(result['status'], 'unconfirmed')
        self.assertNotIn('response', result)
        with self.assertRaises(burst.BurstBlocked):
            r.accept_reconciled_baseline(s.profile)
        s.fault = None; fresh = r.read_reconciliation()
        r.accept_reconciled_baseline(fresh)
        self.assertEqual((len(s.calls), s.reads), (1, 2))
        with self.assertRaises(burst.BurstBlocked):
            r.execute(plan(r), 'read-failure')

    def test_cancel_before_send_and_after_response_never_retries(self):
        def cancelled():
            raise JobCancelled('stop')
        s = FixtureSession(); r = runner(s); p = plan(r); r.checkpoint = cancelled
        with self.assertRaises(JobCancelled):
            r.execute(p, 'not-sent')
        self.assertEqual((len(s.calls), s.reads), (0, 0))
        s = FixtureSession(); r = runner(s); p = plan(r)
        r.checkpoint = lambda: cancelled() if s.calls else None
        with self.assertRaises(JobCancelled):
            r.execute(p, 'sent-once')
        self.assertEqual((len(s.calls), s.reads), (1, 0))
        r.checkpoint = lambda: None
        with self.assertRaises(burst.BurstBlocked):
            plan(r)
        r.accept_reconciled_baseline(r.read_reconciliation())
        with self.assertRaises(burst.BurstBlocked):
            r.execute(plan(r), 'sent-once')

    def test_two_runners_share_inflight_backpressure_without_parallel_session_calls(self):
        s = FixtureSession(); s.release = threading.Event()
        r1 = runner(s); r2 = runner(s); p1 = plan(r1); p2 = plan(r2)
        with ThreadPoolExecutor(max_workers=2) as pool:
            running = pool.submit(r1.execute, p1, 'first')
            self.assertTrue(s.sent.wait(1))
            with self.assertRaises(burst.BurstBlocked):
                r2.execute(p2, 'second')
            s.release.set()
            self.assertEqual(running.result()['status'], 'resource-confirmed')
        self.assertEqual(len(s.calls), 1)

    def test_out_of_order_accounts_have_separate_tokens_budgets_and_results(self):
        completed = []; lock = threading.Lock()
        def done(account):
            with lock:
                completed.append(account)
        slow = FixtureSession('101', rpc_delay=.04, on_done=done)
        fast = FixtureSession('202', rpc_delay=.001, on_done=done)
        def run(s):
            r = runner(s)
            return r.execute(plan(r), 'same-stable-intent')
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(run, s) for s in (slow, fast)]
            results = [f.result() for f in futures]
        self.assertEqual(completed, ['202', '101'])
        self.assertEqual([x['profile']['allyCode'] for x in results], ['101', '202'])
        self.assertTrue(all(x['status'] == 'resource-confirmed' for x in results))
        self.assertEqual([len(s.calls) for s in (slow, fast)], [1, 1])

    def test_partial_failure_in_one_account_does_not_block_or_confirm_another(self):
        broken = FixtureSession('101', fault='partial', rpc_delay=.02)
        healthy = FixtureSession('202', rpc_delay=.001)
        def work(s):
            r = runner(s)
            return r, r.execute(plan(r), 'shared-intent')
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(work, s) for s in (broken, healthy)]
            outcomes = [f.result() for f in futures]
        self.assertEqual([value['status'] for _, value in outcomes], ['unconfirmed', 'resource-confirmed'])
        self.assertTrue(outcomes[0][0].state.needs_reconciliation)
        self.assertFalse(outcomes[1][0].state.needs_reconciliation)
        self.assertEqual((broken.reads, healthy.reads), (1, 1))

    def test_no_reconciliation_read_is_created_without_an_attempt(self):
        s = FixtureSession(); r = runner(s)
        with self.assertRaises(burst.BurstBlocked):
            r.read_reconciliation()
        self.assertEqual((len(s.calls), s.reads), (0, 0))

    def test_duplicate_replay_and_cross_account_reuse_do_not_send_again(self):
        s = FixtureSession(); r = runner(s); r.execute(plan(r), 'once')
        r = runner(s)  # recreating a facade does not discard same-Session dedup
        with self.assertRaises(burst.BurstBlocked):
            r.execute(plan(r), 'once')
        s.profile['allyCode'] = '202'; s.sync()
        with self.assertRaises(burst.BurstBlocked):
            plan(r)
        self.assertEqual(len(s.calls), 1)

    def test_projected_resource_scopes_and_new_snapshot_after_acceptance_are_not_reused(self):
        s = FixtureSession(); s._resource_receipt_batch = object()
        with self.assertRaises(burst.BurstBlocked):
            plan(runner(s))
        s = FixtureSession(fault='partial'); r = runner(s)
        result = r.execute(plan(r), 'partial')
        s.account()
        with self.assertRaises(burst.BurstBlocked):
            r.accept_reconciled_baseline(result['profile'])

    def test_retention_is_bounded_and_consecutive_groups_use_the_next_token(self):
        s = FixtureSession(); r = runner(s)
        for i in range(burst.HISTORY_LIMIT + 2):
            result = r.execute(plan(r, TARGETS[:1]), f'intent-{i}')
            self.assertEqual(result['status'], 'resource-confirmed')
        self.assertEqual(len(r.state.history), burst.HISTORY_LIMIT)
        self.assertEqual([token for _, token in s.calls], [str(i * 2) for i in range(burst.HISTORY_LIMIT + 2)])
        self.assertEqual(s.read_tokens, [str(i * 2 + 1) for i in range(burst.HISTORY_LIMIT + 2)])

    def test_same_workload_benchmark_reports_request_reduction_without_live_speed_claim(self):
        # The retained tail's median SIM=2.57s/full read=3.93s is scaled 1:200.
        # Actual sleep/wall time is measured; no assertion depends on OS timing.
        def workload(limit):
            s = FixtureSession(rpc_delay=2.57 / 200, read_delay=3.93 / 200)
            r = runner(s, limit=limit); started = time.perf_counter()
            for start in range(0, len(TARGETS), limit):
                result = r.execute(plan(r, TARGETS[start:start + limit]), f'b-{start}')
                self.assertEqual(result['status'], 'resource-confirmed')
            return time.perf_counter() - started, s
        def shared_final_read_workload():
            # Existing receipt-deferred resource farming already shares its
            # final read. Compare against that stronger current baseline too.
            s = FixtureSession(rpc_delay=2.57 / 200, read_delay=3.93 / 200)
            full = plan(runner(s)); wire = decode(full.payload)
            started = time.perf_counter()
            for target in wire[1]:
                s.rpc('BattleRpc', 'RedeemGrindTicketsMulti', field(1, target) + field(2, 1))
            s.account()
            return time.perf_counter() - started, s
        baseline = [workload(1) for _ in range(3)]
        shared = [shared_final_read_workload() for _ in range(3)]
        candidate = [workload(3) for _ in range(3)]
        self.assertEqual([(len(s.calls), s.reads) for _, s in baseline], [(3, 3)] * 3)
        self.assertEqual([(len(s.calls), s.reads) for _, s in shared], [(3, 1)] * 3)
        self.assertEqual([(len(s.calls), s.reads) for _, s in candidate], [(1, 1)] * 3)
        self.assertEqual(baseline[0][1].profile['currencies'], candidate[0][1].profile['currencies'])
        self.assertEqual(baseline[0][1].profile['energy'], candidate[0][1].profile['energy'])
        self.assertEqual(baseline[0][1].gear, candidate[0][1].gear)
        self.assertEqual(shared[0][1].profile['currencies'], candidate[0][1].profile['currencies'])
        self.assertEqual(shared[0][1].profile['energy'], candidate[0][1].profile['energy'])
        self.assertEqual(shared[0][1].gear, candidate[0][1].gear)
        before = statistics.median(t for t, _ in baseline)
        before_shared = statistics.median(t for t, _ in shared)
        after = statistics.median(t for t, _ in candidate)
        print('SMART_BURST_OFFLINE_BENCHMARK ' + json.dumps(dict(
            trials=3, targets=3, sims=6, latencyScale=200, liveGameRequests=0,
            baselineRequests=6, sharedReadBaselineRequests=4, candidateRequests=2,
            baselineMedianSeconds=round(before, 6), sharedReadMedianSeconds=round(before_shared, 6),
            candidateMedianSeconds=round(after, 6), elapsedReductionPercent=round((1 - after / before) * 100, 2),
            sharedReadElapsedReductionPercent=round((1 - after / before_shared) * 100, 2))))


if __name__ == '__main__':
    unittest.main()
