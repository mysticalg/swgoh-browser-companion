"""Crash/order/dedup fixtures for private native-burst intent persistence."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import copy
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
from job_control import JobCancelled
from smart_burst_intents import (IntentStore, IntentBlocked, FreshSnapshotRequired,
                                 DurableBurstExecutor, farm_independent_nodes, guard_profile)
from test_smart_burst import FixtureSession, TARGETS, MISSIONS, KEYS

ACCOUNT = '101101101'
OTHER = '202202202'
TARGET = [dict(nodeId='C01L:M01:N01:4:Mi01',count=2)]
GOALS = [dict(id='daily-spend-energy',lifecycle='reset:1000',kind='daily-counter',before=8,target=20)]
RESERVE = dict(tickets=2,crystals=0,energy=[dict(type=1,quantity=12)])
PROOF = dict(matched=True,tickets=2,energy=[dict(type=1,quantity=12)])


def digest(label):
    return hashlib.sha256(label.encode()).hexdigest()


class PersistentFixtureSession(FixtureSession):
    def __init__(self, *args, epoch='fixture', **options):
        super().__init__(*args, **options)
        self.epoch = epoch

    def confirmed(self):
        result = copy.deepcopy(self.profile)
        result['snapshotRevision'] = self.epoch + ':' + str(result['snapshotRevision'])
        result['syncedAt'] = result['serverTime']
        return result

    def account(self):
        super().account()
        return self.confirmed()


def sim_goals(targets=TARGETS):
    return [dict(id=t['nodeId'],lifecycle='test-run:1',kind='mission-sims',before=0,target=t['count']) for t in targets]


class IntentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'intents.sqlite3'
        self.store = IntentStore(self.path)

    def observed(self, store=None, *, account=ACCOUNT, n=1):
        return (store or self.store).observe_snapshot(account,f'epoch:{n}',1000+n,digest(f'{account}:{n}'))

    def begin(self, source=None, *, store=None, intent='intent-1', owner='run-1', goals=GOALS):
        return (store or self.store).begin(source or self.observed(store),intent,
                                          owner=owner,targets=TARGET,goals=goals,reservation=RESERVE)

    def test_normal_atomic_lifecycle_persists_exact_sanitized_identity(self):
        before = self.observed(); handle = self.begin(before)
        self.assertEqual(self.store.inspect(ACCOUNT,'intent-1')['state'],'prepared')
        self.store.mark_dispatched(handle)
        after = self.observed(n=2)
        items = [dict(category='Gear',id='test-gear',quantity=2,name='Test gear')]
        self.assertTrue(self.store.confirm(handle,after,resource_proof=PROOF,rewards=items))
        self.assertFalse(self.store.confirm(handle,after,resource_proof=PROOF,rewards=items))
        view = self.store.inspect(ACCOUNT,'intent-1')
        self.assertEqual(view['state'],'confirmed')
        self.assertEqual(view['spec']['reservation'],RESERVE)
        self.assertEqual(view['spec']['sourceRevision'],'epoch:1')
        self.assertFalse(view['outcome']['questProgressConfirmed'])
        self.store.assert_clear(ACCOUNT)
        reopened = IntentStore(self.path)
        self.assertEqual(reopened.inspect(ACCOUNT,'intent-1'),view)
        receipt = reopened.pending_receipts(ACCOUNT)[0]
        self.assertEqual(receipt['items'],items)
        self.assertEqual(receipt['eventId'],self.store.receipt_id(handle))
        reopened.acknowledge_receipt(ACCOUNT,'intent-1',receipt['eventId'])
        self.assertEqual(reopened.pending_receipts(ACCOUNT),[])

    def test_same_intent_is_never_replayed_even_after_confirmation_and_restart(self):
        handle = self.begin(); self.store.mark_dispatched(handle)
        self.store.confirm(handle,self.observed(n=2),resource_proof=PROOF)
        reopened = IntentStore(self.path); fresh = self.observed(reopened,n=3)
        with self.assertRaises(IntentBlocked):
            self.begin(fresh,store=reopened)
        self.assertEqual(reopened.inspect(ACCOUNT,'intent-1')['state'],'confirmed')

    def test_new_store_requires_new_confirmed_source_revision(self):
        source = self.observed(); reopened = IntentStore(self.path)
        with self.assertRaises(FreshSnapshotRequired):
            self.observed(reopened)
        with self.assertRaises(FreshSnapshotRequired):
            self.begin(source,store=reopened)
        fresh = self.observed(reopened,n=2)
        self.assertEqual(self.begin(fresh,store=reopened).account_id,ACCOUNT)

    def test_old_revision_or_out_of_order_sample_cannot_be_rebranded_fresh(self):
        self.observed(); self.observed(n=2)
        with self.assertRaises(FreshSnapshotRequired):
            self.observed()
        with self.assertRaises(FreshSnapshotRequired):
            self.store.observe_snapshot(ACCOUNT,'new-epoch:1',999,digest('old'))
        with self.assertRaises(FreshSnapshotRequired):
            self.store.observe_snapshot(ACCOUNT,'epoch:2',1002,digest('different-source'))

    def test_prepared_crash_requires_new_snapshot_and_can_only_be_cancelled_not_replayed(self):
        handle = self.begin(); reopened = IntentStore(self.path)
        with self.assertRaises(IntentBlocked):
            reopened.mark_dispatched(handle)
        fresh = self.observed(reopened,n=2)
        reopened.recover_prepared(ACCOUNT,'intent-1',fresh)
        reopened.assert_clear(ACCOUNT)
        self.assertEqual(reopened.inspect(ACCOUNT,'intent-1')['state'],'cancelled-before-send')
        with self.assertRaises(IntentBlocked):
            self.begin(fresh,store=reopened)
        self.begin(fresh,store=reopened,intent='new-intent')

    def test_actual_child_process_exit_after_dispatch_leaves_durable_barrier(self):
        helper = str(Path(__file__).resolve().parents[1] / 'helper')
        child = '''import sys,os,hashlib
sys.path.insert(0,sys.argv[1])
from smart_burst_intents import IntentStore
s=IntentStore(sys.argv[2])
r=s.observe_snapshot('101101101','child:1',1001,hashlib.sha256(b'source').hexdigest())
h=s.begin(r,'child-intent',owner='child-job',targets=[{'nodeId':'C01L:M01:N01:4:Mi01','count':2}],goals=[{'id':'sims','lifecycle':'child-job','kind':'mission-sims','before':0,'target':2}],reservation={'tickets':2,'crystals':0,'energy':[{'type':1,'quantity':12}]})
s.mark_dispatched(h)
os._exit(73)
'''
        process = subprocess.run([sys.executable,'-c',child,helper,str(self.path)],capture_output=True,timeout=10)
        self.assertEqual(process.returncode,73,process.stderr.decode(errors='replace'))
        reopened = IntentStore(self.path)
        self.assertEqual(reopened.inspect(ACCOUNT,'child-intent')['state'],'dispatched')
        with self.assertRaises(IntentBlocked):
            reopened.assert_clear(ACCOUNT)
        fresh = self.observed(reopened,n=2)
        with self.assertRaises(IntentBlocked):
            self.begin(fresh,store=reopened,intent='brand-new-job-id')

    def test_unknown_does_not_expire_at_capacity_or_unlock_with_new_owner(self):
        self.store = IntentStore(self.path,per_account=1)
        handle = self.begin(); self.store.mark_dispatched(handle)
        self.store.mark_unknown(handle,'transport-unknown')
        reopened = IntentStore(self.path,per_account=1)
        fresh = self.observed(reopened,n=2)
        with self.assertRaises(IntentBlocked):
            self.begin(fresh,store=reopened,intent='not-a-retry',owner='new-owner')
        self.assertEqual(reopened.inspect(ACCOUNT,'intent-1')['state'],'unknown')

    def test_one_account_budget_reservation_is_exclusive_across_threads_and_store_instances(self):
        source = self.observed(); outcomes = []
        def begin(intent):
            try:
                self.begin(source,intent=intent)
                outcomes.append('prepared')
            except IntentBlocked:
                outcomes.append('blocked')
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(begin,['one','two']))
        self.assertCountEqual(outcomes,['prepared','blocked'])
        reopened = IntentStore(self.path)
        fresh = self.observed(reopened,n=2)
        with self.assertRaises(IntentBlocked):
            self.begin(fresh,store=reopened,intent='three')

    def test_account_owner_and_reservation_identity_cannot_be_switched(self):
        handle = self.begin()
        for wrong in (replace(handle,account_id=OTHER),replace(handle,owner='other-job'),
                      replace(handle,spec_digest=digest('different'))):
            with self.assertRaises(IntentBlocked):
                self.store.mark_dispatched(wrong)
        with self.assertRaises(ValueError):
            self.store.begin(self.observed(account=OTHER),'bad',owner='run-1',targets=TARGET,goals=GOALS,
                             reservation=dict(RESERVE,tickets=3))
        self.assertEqual(self.store.inspect(ACCOUNT,'intent-1')['state'],'prepared')

    def test_cancel_before_send_and_dispatch_race_have_one_atomic_winner(self):
        handle = self.begin(); successes = []
        def call(name, operation):
            try:
                operation(handle); successes.append(name)
            except IntentBlocked:
                pass
        with ThreadPoolExecutor(max_workers=2) as pool:
            a = pool.submit(call,'sent',self.store.mark_dispatched)
            b = pool.submit(call,'cancelled',self.store.cancel_before_send)
            a.result(); b.result()
        self.assertEqual(len(successes),1)
        state = self.store.inspect(ACCOUNT,'intent-1')['state']
        self.assertEqual(state,'dispatched' if successes[0]=='sent' else 'cancelled-before-send')
        if state=='dispatched':
            with self.assertRaises(IntentBlocked):
                self.store.cancel_before_send(handle)

    def test_partial_goal_evidence_balance_only_wrong_lifecycle_and_stale_proof_stay_blocked(self):
        handle = self.begin(); self.store.mark_dispatched(handle)
        self.store.mark_unknown(handle,'partial'); fresh = self.observed(n=2)
        evidence = dict(kind='authoritative-goal-snapshot',sourceRevision=fresh.revision,
                        goals=[dict(id=GOALS[0]['id'],lifecycle=GOALS[0]['lifecycle'],kind='daily-counter',current=19)])
        with self.assertRaises(IntentBlocked):
            self.store.reconcile_goals(ACCOUNT,'intent-1',fresh,evidence)
        evidence['goals'][0]['current']=20; evidence['goals'][0]['lifecycle']='reset:new'
        with self.assertRaises(IntentBlocked):
            self.store.reconcile_goals(ACCOUNT,'intent-1',fresh,evidence)
        with self.assertRaises(ValueError):
            self.store.reconcile_goals(ACCOUNT,'intent-1',fresh,dict(kind='balance-difference',sourceRevision=fresh.revision,goals=[]))
        evidence['goals'][0]['lifecycle']=GOALS[0]['lifecycle']; evidence['sourceRevision']='epoch:1'
        with self.assertRaises(ValueError):
            self.store.reconcile_goals(ACCOUNT,'intent-1',fresh,evidence)
        self.assertEqual(self.store.inspect(ACCOUNT,'intent-1')['state'],'unknown')

    def test_exact_authoritative_goals_release_barrier_without_claiming_original_action_succeeded(self):
        handle = self.begin(); self.store.mark_dispatched(handle)
        fresh = self.observed(n=2)
        evidence = dict(kind='authoritative-goal-snapshot',sourceRevision=fresh.revision,
                        goals=[dict(id=GOALS[0]['id'],lifecycle=GOALS[0]['lifecycle'],kind='daily-counter',current=20)])
        self.store.reconcile_goals(ACCOUNT,'intent-1',fresh,evidence)
        self.store.assert_clear(ACCOUNT)
        record = self.store.inspect(ACCOUNT,'intent-1')
        self.assertEqual(record['state'],'reconciled')
        self.assertEqual(record['outcome']['kind'],'goals-satisfied-original-application-unknown')
        self.assertEqual(self.store.pending_receipts(ACCOUNT),[])
        with self.assertRaises(IntentBlocked):
            self.begin(fresh)

    def test_no_balance_or_fake_sim_count_can_reconcile_an_uncaptured_mission(self):
        goals=[dict(id=TARGET[0]['nodeId'],lifecycle='job',kind='mission-sims',before=0,target=2)]
        handle=self.begin(goals=goals); self.store.mark_dispatched(handle)
        fresh=self.observed(n=2)
        evidence=dict(kind='authoritative-goal-snapshot',sourceRevision=fresh.revision,
                      goals=[dict(id=goals[0]['id'],lifecycle='job',kind='mission-sims',current=2)])
        with self.assertRaises(IntentBlocked):
            self.store.reconcile_goals(ACCOUNT,'intent-1',fresh,evidence)

    def test_cross_account_and_out_of_order_confirmations_are_kept_separate(self):
        one=self.begin(); other=self.begin(self.observed(account=OTHER),intent='same',owner='run-1')
        self.store.mark_dispatched(one); self.store.mark_dispatched(other)
        other_post=self.observed(account=OTHER,n=2)
        self.store.confirm(other,other_post,resource_proof=PROOF)
        with self.assertRaises(IntentBlocked):
            self.store.confirm(one,other_post,resource_proof=PROOF)
        self.store.confirm(one,self.observed(n=2),resource_proof=PROOF)
        self.assertEqual(self.store.inspect(ACCOUNT,'intent-1')['state'],'confirmed')
        self.assertEqual(self.store.inspect(OTHER,'same')['state'],'confirmed')

    def test_capacity_is_bounded_and_never_deletes_replay_tombstones(self):
        s=IntentStore(self.path,per_account=1,snapshots_per_account=2)
        h=self.begin(self.observed(s),store=s); s.cancel_before_send(h)
        fresh=self.observed(s,n=2)
        with self.assertRaises(IntentBlocked):
            self.begin(fresh,store=s,intent='new')
        with self.assertRaises(IntentBlocked):
            self.observed(s,n=3)
        self.assertEqual(s.inspect(ACCOUNT,'intent-1')['state'],'cancelled-before-send')
        other_path=Path(self.temp.name)/'one-account.sqlite3'
        one=IntentStore(other_path,max_accounts=1); self.observed(one)
        with self.assertRaises(IntentBlocked):
            self.observed(one,account=OTHER)

    def test_public_or_linked_paths_and_unallowlisted_secret_fields_are_rejected(self):
        with self.assertRaises(ValueError):
            IntentStore(Path('relative.sqlite3'))
        with self.assertRaises(ValueError):
            IntentStore(self.path,web_roots=[self.path.parent])
        source=self.observed()
        with self.assertRaises(ValueError):
            self.store.begin(source,'x',owner='job',targets=TARGET,
                             goals=[dict(GOALS[0],token='do-not-store')],reservation=RESERVE)
        handle=self.begin(source); self.store.mark_dispatched(handle); fresh=self.observed(n=2)
        with self.assertRaises(ValueError):
            self.store.confirm(handle,fresh,resource_proof=dict(PROOF,rawPayload=b'no'))
        with self.assertRaises(ValueError):
            self.store.confirm(handle,fresh,resource_proof=PROOF,
                               rewards=[dict(id='gear',category='Gear',quantity=1,authToken='no')])
        self.assertNotIn(b'do-not-store',self.path.read_bytes())
        if os.name!='nt':
            self.assertEqual(self.path.stat().st_mode & 0o077,0)

    def test_missing_opened_database_fails_closed_instead_of_creating_empty_history(self):
        handle=self.begin(); self.store.mark_dispatched(handle)
        self.path.unlink()
        with self.assertRaises(IntentBlocked):
            self.store.assert_clear(ACCOUNT)
        self.assertFalse(self.path.exists())


class ExecutorTests(unittest.TestCase):
    setUp = IntentTests.setUp
    def executor(self, session, **options):
        return DurableBurstExecutor(self.store,session,owner='run-1',limit=3,
                                    checkpoint=lambda:None,**options)

    def test_adapter_confirms_once_stores_recoverable_receipt_and_avoids_double_attribution(self):
        s=PersistentFixtureSession(ACCOUNT); runner=self.executor(s)
        result=runner.execute(s.confirmed(),TARGETS,sim_goals(),'burst-1',missions=MISSIONS)
        self.assertEqual(result['status'],'resource-confirmed')
        self.assertEqual(result['durableIntentState'],'confirmed')
        self.assertEqual((len(s.calls),s.reads),(1,1))
        self.assertEqual(result['rewardSummary']['rewardReceipts'],1)
        self.assertEqual(len(result['rewardSummary']['rewards']),2)
        self.assertTrue(all(r['loggedClaims'][0]['id']==result['receiptId'] for r in result['rewardSummary']['rewards']))
        self.assertFalse(result['questProgressConfirmed'])
        reopened=IntentStore(self.path)
        self.assertEqual(reopened.pending_receipts(ACCOUNT)[0]['eventId'],result['receiptId'])
        with self.assertRaises(IntentBlocked):
            runner.execute(result['profile'],TARGETS,sim_goals(),'burst-1',missions=MISSIONS)
        self.assertEqual(len(s.calls),1)

    def test_adapter_timeout_pins_new_session_and_new_job_without_replaying(self):
        s=PersistentFixtureSession(ACCOUNT,fault='timeout'); runner=self.executor(s)
        result=runner.execute(s.confirmed(),TARGETS,sim_goals(),'unknown',missions=MISSIONS)
        self.assertEqual(result['durableIntentState'],'unknown')
        self.assertEqual(self.store.inspect(ACCOUNT,'unknown')['state'],'unknown')
        fresh_session=PersistentFixtureSession(ACCOUNT,epoch='after-restart')
        other=DurableBurstExecutor(IntentStore(self.path),fresh_session,owner='new-job',limit=3,checkpoint=lambda:None)
        with self.assertRaises(IntentBlocked):
            other.execute(fresh_session.confirmed(),TARGETS,sim_goals(),'different-id',missions=MISSIONS)
        self.assertEqual((len(fresh_session.calls),fresh_session.reads),(0,0))

    def test_adapter_cancellation_before_dispatch_has_no_request_and_releases_reservation(self):
        s=PersistentFixtureSession(ACCOUNT); runner=self.executor(s)
        def stop():
            raise JobCancelled('stop')
        runner.runner.checkpoint=stop
        with self.assertRaises(JobCancelled):
            runner.execute(s.confirmed(),TARGETS,sim_goals(),'cancelled',missions=MISSIONS)
        self.assertEqual((len(s.calls),s.reads),(0,0))
        self.assertEqual(self.store.inspect(ACCOUNT,'cancelled')['state'],'cancelled-before-send')
        self.store.assert_clear(ACCOUNT)

    def test_adapter_cancellation_after_dispatch_is_unknown_after_restart(self):
        s=PersistentFixtureSession(ACCOUNT); runner=self.executor(s)
        def checkpoint():
            if s.calls:
                raise JobCancelled('stop after send')
        runner.runner.checkpoint=checkpoint
        with self.assertRaises(JobCancelled):
            runner.execute(s.confirmed(),TARGETS,sim_goals(),'cancel-after',missions=MISSIONS)
        self.assertEqual((len(s.calls),s.reads),(1,0))
        reopened=IntentStore(self.path)
        self.assertEqual(reopened.inspect(ACCOUNT,'cancel-after')['state'],'unknown')
        with self.assertRaises(IntentBlocked):
            reopened.assert_clear(ACCOUNT)

    def test_adapter_partial_failure_does_not_poison_a_different_accounts_success(self):
        one=PersistentFixtureSession(ACCOUNT,fault='partial',rpc_delay=.02)
        two=PersistentFixtureSession(OTHER,rpc_delay=.001)
        def work(s):
            return self.executor(s).execute(s.confirmed(),TARGETS,sim_goals(),'same-id',missions=MISSIONS)
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures=[pool.submit(work,s) for s in (one,two)]
            results=[f.result() for f in futures]
        self.assertEqual([r['durableIntentState'] for r in results],['unknown','confirmed'])
        with self.assertRaises(IntentBlocked):
            self.store.assert_clear(ACCOUNT)
        self.store.assert_clear(OTHER)


class FarmingCallerTests(unittest.TestCase):
    setUp = IntentTests.setUp

    @staticmethod
    def nodes(*_):
        return [dict(id=key,name=key,energyType=5 if i==2 else 1,cost=8 if i==2 else 6,
                     blocked=None,refill=None) for i,key in enumerate(KEYS)]

    def run_farm(self, session, *, maximum=2, limit=3, still_needed=None):
        import farming
        import telemetry_history
        with patch.object(farming,'nodes',self.nodes), patch.object(telemetry_history,'record_grants',return_value=True):
            return farm_independent_nodes(session,KEYS,0,maximum,lambda _:None,limit=limit,
                    store=self.store,still_needed=still_needed,owner='caller-run',missions=MISSIONS)

    def test_real_caller_combines_three_explicit_nodes_and_records_one_receipt(self):
        s=PersistentFixtureSession(ACCOUNT)
        profile,result=self.run_farm(s)
        self.assertIsNone(result['error'])
        self.assertEqual((len(s.calls),s.reads,result['sims'],result['nativeBursts']),(1,2,6,1))
        self.assertEqual(result['rewardReceipts'],1)
        self.assertEqual([r['quantity'] for r in result['rewards']],[60,6])
        self.assertEqual(self.store.pending_receipts(ACCOUNT),[])
        self.assertEqual(profile['allyCode'],ACCOUNT)

    def test_caller_replans_after_postburst_snapshot_and_stops_satisfied_routes(self):
        s=PersistentFixtureSession(ACCOUNT); seen=[]
        def needed(initial,profile):
            seen.append(profile['snapshotRevision'])
            return KEYS if not s.calls else []
        profile,result=self.run_farm(s,maximum=10,still_needed=needed)
        self.assertIsNone(result['error']); self.assertEqual(len(s.calls),1)
        self.assertEqual(result['sims'],20)
        self.assertIn('fixture:2',seen); self.assertIn('fixture:3',seen)
        self.assertEqual(profile['currencies'][2]['quantity'],980)

    def test_partial_group_stops_without_single_mission_fallback_and_default_limit_cannot_bypass(self):
        import farming
        s=PersistentFixtureSession(ACCOUNT,fault='partial')
        with patch.object(farming,'run',side_effect=AssertionError('must not replay as singles')):
            _,result=self.run_farm(s)
        self.assertIn('without retrying',result['error'])
        self.assertEqual(result['sims'],0)
        self.assertEqual(len(s.calls),1)
        with self.assertRaises(IntentBlocked):
            guard_profile(s.confirmed(),store=IntentStore(self.path))
        with self.assertRaises(IntentBlocked):
            self.run_farm(PersistentFixtureSession(ACCOUNT,epoch='restart'),limit=1)

    def test_existing_sequential_fallback_retains_each_node_ceiling_and_shared_crystal_budget(self):
        import farming
        s=PersistentFixtureSession(ACCOUNT)
        calls=[]
        def sequential(session,payload,progress,enrich_result=False):
            calls.append(copy.deepcopy(payload))
            debit=20 if len(calls)==1 else 5
            session.profile['currencies'][1]['quantity']-=debit
            return session.account(),dict(spent=debit,sims=payload['maxSims'],results=[],error=None)
        with patch.object(farming,'nodes',self.nodes), patch.object(farming,'run',sequential):
            _,result=farm_independent_nodes(s,KEYS[:2],50,10,lambda _:None,limit=1,
                         store=self.store,owner='fallback-run',missions=MISSIONS)
        self.assertEqual([r['crystalLimit'] for r in calls],[50,30])
        self.assertEqual([r['maxSims'] for r in calls],[10,10])
        self.assertEqual((result['spent'],result['sims']),(25,20))
        self.assertIsNone(result['error'])

    def test_bulk_routes_keep_original_path_instead_of_adding_mixed_group_refreshes(self):
        import farming
        s=PersistentFixtureSession(ACCOUNT); calls=[]
        def original(session,payload,progress,enrich_result=False):
            calls.append(copy.deepcopy(payload))
            return session.account(),dict(spent=0,sims=payload['maxSims'],results=[],error=None)
        with patch.object(farming,'nodes',self.nodes),patch.object(farming,'run',original):
            _,result=farm_independent_nodes(s,KEYS,0,100,lambda _:None,limit=3,
                        store=self.store,owner='bulk-run',missions=MISSIONS)
        self.assertEqual([row['maxSims'] for row in calls],[100,100,100])
        self.assertEqual((result['nativeBursts'],len(s.calls)),(0,0))
        self.assertEqual(result['sims'],300)


if __name__=='__main__':
    unittest.main()
