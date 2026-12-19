"""Merged Smart/farming integration: native packets remain offline fixtures."""
from contextlib import ExitStack
import copy
import json
from pathlib import Path
import statistics
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import farming,smart
if str(getattr(smart,'SNAPSHOT_POLICY','')).startswith('start-end-'):
    raise unittest.SkipTest('Smart uses sequential SIMs under its two-snapshot policy; standalone burst ledger tests remain active')
import smart_burst_intents,live_controls,telemetry_history,galactic_war_unlock,multi_account
from protocol import decode,first
from job_control import JobCancelled
from test_smart_burst import MISSIONS,KEYS,IDENTIFIERS
from test_smart_burst_intents import PersistentFixtureSession,ACCOUNT,OTHER


class IntegrationSession(PersistentFixtureSession):
    """Models existing unchanged-read cache and write invalidation too."""
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.profile['energy'][0]['current']=60
        self.profile['energy'][1]['current']=80
        self.sync();self.cached=None;self.node_sims={};self.trace=[]

    def account(self):
        if self.cached is None:
            self.cached=super().account()
        return copy.deepcopy(self.cached)

    def rpc(self,*args):
        self.cached=None
        response=super().rpc(*args)
        for raw in decode(args[2])[1]:
            row=decode(raw);key=KEYS[IDENTIFIERS.index(first(row,1))]
            self.node_sims[key]=self.node_sims.get(key,0)+first(row,2)
        self.trace.append('native-sim')
        return response


def nodes(*_):
    return [dict(id=k,name=k,energyType=5 if i==2 else 1,cost=8 if i==2 else 6,
                 blocked=None,refill=None) for i,k in enumerate(KEYS)]


class SmartBurstIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.store=smart_burst_intents.IntentStore(Path(self.temp.name)/'intents.sqlite3')

    def context(self,session):
        stack=ExitStack()
        self.addCleanup(stack.close)
        def priorities(initial,profile,goal):
            candidates=[dict(nodes()[i],unit=f'Fixture unit {i}',base=f'FIXTURE{i}',shards=0)
                        for i in (0,2) if session.node_sims.get(KEYS[i],0)<10]
            return dict(id='TEST',name='Fixture goal',requirements=[],unlocked=False,
                        total=2,met=2-len(candidates)),candidates
        def quota(s,p,*args,**kwargs):
            session.trace.append('refill-preflight');return p,dict(results=[],error=None,crystalsSpent=0)
        def daily(s,*args,**kwargs):
            session.trace.append('daily');return s.account(),[]
        def claim(s,p,*args,**kwargs):
            session.trace.append('daily-claims');return p,dict(results=[],error=None)
        for module,name,value in ((smart.legends,'GOALS',[dict(id='TEST')]),
                                  (smart.legends,'priorities',priorities),
                                  (farming,'nodes',nodes),
                                  (live_controls,'boundary',lambda s,p:p),
                                  (smart.smart_preflight,'energy_quota',quota),
                                  (smart_burst_intents,'runtime_store',lambda **kwargs:self.store),
                                  (telemetry_history,'record_grants',lambda *a,**k:True),
                                  (smart.activities,'run_resource_dailies',daily),
                                  (smart.smart_preflight,'challenge_dailies',daily),
                                  (smart.activities,'run_arena_daily',daily),
                                  (smart.activities,'run_coliseum_daily',daily),
                                  (smart.activities,'run_galactic_war_daily',daily),
                                  (smart.smart_preflight,'claim_dailies',claim),
                                  (galactic_war_unlock,'availability',lambda *a:dict(state='available'))):
            stack.enter_context(patch.object(module,name,value))
        stack.enter_context(patch.dict(farming.MISSIONS,MISSIONS))
        return stack

    @staticmethod
    def payload(limit=None,**extra):
        value=dict(steps=['dailies'],legendGoal='TEST',autoResources=False,autoUpgrades=False,
                   autoFarming=True,autoEnergyRefills=False,crystalLimit=0)
        if limit is not None:value['nativeSimBurstLimit']=limit
        return dict(value,**extra)

    def test_default_source_keeps_single_routes_and_new_mode_preserves_preflight_daily_order(self):
        for limit in (None,1,3):
            with self.subTest(limit=limit):
                s=IntegrationSession(ACCOUNT)
                with self.context(s):
                    profile,result=smart.run(s,self.payload(limit),lambda _:None)
                self.assertIsNone(result['error'],result)
                self.assertEqual(len(s.calls),1 if limit==3 else 2)
                self.assertEqual(s.gear,20)
                self.assertEqual(s.node_sims,{KEYS[0]:10,KEYS[2]:10})
                self.assertEqual(profile['currencies'][1]['quantity'],50)
                self.assertEqual(s.trace[0],'refill-preflight')
                self.assertLess(s.trace.index('daily-claims'),s.trace.index('native-sim'))
                self.assertEqual(smart.ORDER_VERSION,1)
                self.assertEqual(smart.NATIVE_BURST_VERSION,1)
                if limit==3:
                    self.assertIn('Legend prerequisite shard bursts',result['details'])
                    self.assertEqual(result['rewardReceipts'],1)

    def test_partial_native_group_cannot_fall_back_to_single_missions_or_a_later_run(self):
        s=IntegrationSession(ACCOUNT,fault='partial')
        with self.context(s),patch.object(farming,'run',side_effect=AssertionError('no individual replay')):
            _,result=smart.run(s,self.payload(3),lambda _:None)
        self.assertIn('could not be confirmed',result['error'])
        self.assertEqual(len(s.calls),1)
        self.assertEqual(result['details']['Legend prerequisite shard bursts']['results'][0]['status'],'unverified')
        with self.assertRaises(smart_burst_intents.IntentBlocked):self.store.assert_clear(ACCOUNT)
        fresh=IntegrationSession(ACCOUNT,epoch='new-run')
        with self.context(fresh),self.assertRaises(smart_burst_intents.IntentBlocked):
            smart.run(fresh,self.payload(1),lambda _:None)
        self.assertEqual(fresh.trace,[])

    def test_cancellation_during_real_farming_entry_preserves_durable_unknown(self):
        s=IntegrationSession(ACCOUNT)
        def checkpoint():
            if s.calls:raise JobCancelled('fixture cancellation')
        with self.context(s),patch('job_control.checkpoint',checkpoint),self.assertRaises(JobCancelled):
            smart.run(s,self.payload(3),lambda _:None)
        self.assertEqual(len(s.calls),1)
        with self.assertRaises(smart_burst_intents.IntentBlocked):self.store.assert_clear(ACCOUNT)

    def test_invalid_control_values_fail_before_account_access_and_all_alts_keep_own_allowance(self):
        for value in (0,4,True,1.5,'3'):
            with self.subTest(value=value),self.assertRaises(ValueError):
                smart.run(None,self.payload(value),lambda _:None)
        source=dict(nativeSimBurstLimit=3,crystalLimit=750,steps=['dailies'])
        values=[multi_account._per_account_payload('/api/action/smart.run',source,750,2,i) for i in (0,1)]
        self.assertEqual([v['nativeSimBurstLimit'] for v in values],[3,3])
        self.assertEqual([v['crystalLimit'] for v in values],[750,750])
        values[0]['steps'].append('quests');self.assertEqual(values[1]['steps'],['dailies'])

    def test_same_real_smart_workload_request_counts_and_measured_elapsed(self):
        # Retained native median delays scaled 1:50; real SQLite persistence is
        # included. Timing is reported rather than asserted on a busy machine.
        def trial(limit):
            with tempfile.TemporaryDirectory() as temp:
                store=smart_burst_intents.IntentStore(Path(temp)/'intent.sqlite3')
                s=IntegrationSession(ACCOUNT,rpc_delay=2.57/50,read_delay=3.93/50)
                with self.context(s),patch.object(smart_burst_intents,'runtime_store',lambda **k:store):
                    start=time.perf_counter();profile,result=smart.run(s,self.payload(limit,steps=[]),lambda _:None)
                    elapsed=time.perf_counter()-start
                self.assertIsNone(result['error'],result)
                return elapsed,s,profile
        baseline=[trial(1) for _ in range(3)]
        candidate=[trial(3) for _ in range(3)]
        self.assertEqual([(len(s.calls),s.reads) for _,s,_ in baseline],[(2,3)]*3)
        self.assertEqual([(len(s.calls),s.reads) for _,s,_ in candidate],[(1,2)]*3)
        self.assertEqual(baseline[0][1].node_sims,candidate[0][1].node_sims)
        self.assertEqual(baseline[0][2]['currencies'],candidate[0][2]['currencies'])
        self.assertEqual(baseline[0][2]['energy'],candidate[0][2]['energy'])
        before=statistics.median(t for t,_,_ in baseline);after=statistics.median(t for t,_,_ in candidate)
        print('MERGED_SMART_BURST_BENCHMARK '+json.dumps(dict(trials=3,latencyScale=50,gameRequests=0,
            baselineRequests=5,candidateRequests=3,commonInitialReads=1,
            eligibleWorkRequestsBefore=4,eligibleWorkRequestsAfter=2,
            baselineMedianSeconds=round(before,6),candidateMedianSeconds=round(after,6),
            elapsedReductionPercent=round((1-after/before)*100,2))))


if __name__=='__main__':unittest.main()
