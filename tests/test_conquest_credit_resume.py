"""Bounded free credit acquisition and exact-event Conquest continuations."""
import copy,json,sys,tempfile,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from test_conquest_blind import Session,FEAT,EVENT,challenge,SKILL
import conquest,conquest_blind as blind,conquest_credits as credits,conquest_resume as resume,smart
from protocol import decode,first,text

class CreditTests(unittest.TestCase):
 def profile(self):return dict(serverTime=1800000000,currencies=[dict(type=1,quantity=58),dict(type=2,quantity=20),dict(type=15,quantity=100)],energy=[dict(type=1,current=30,maximum=144,regenSeconds=360)])
 def test_farms_only_the_sims_needed_using_available_energy_and_zero_crystals(self):
  profile=self.profile();session=SimpleNamespace(_initial={});row=dict(id='node',energyType=1,cost=6,blocked=None)
  def farm(s,options,progress,enrich_result):
   self.assertEqual(options,dict(nodeId='node',maxSims=2,batchSize=2,crystalLimit=0));profile['currencies'][0]['quantity']+=8000
   return profile,dict(results=[],sims=2,error=None)
  with patch.object(credits.free_rewards,'claim_all_free',return_value=(profile,dict(results=[],error=None))),patch.object(credits.shop,'offers',return_value=[]),patch.object(credits.farming,'nodes',return_value=[row]),patch.dict(credits.activities.MISSIONS,{'node':dict(cap='',cooldown='')}),patch.dict(credits.REWARDS,{'node':4000}),patch.object(credits.farming,'run',side_effect=farm):
   _,result=credits.ensure(session,profile,7600,lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(result['creditsGained'],8000);self.assertEqual(result['creditShortfall'],0);self.assertEqual(result['crystalsSpent'],0)
 def test_credits_already_owned_never_claim_buy_or_farm(self):
  p=self.profile();p['currencies'][0]['quantity']=7600
  with patch.object(credits.free_rewards,'claim_all_free') as claim,patch.object(credits.shop,'buy') as buy,patch.object(credits.farming,'run') as farm:
   _,r=credits.ensure(SimpleNamespace(_initial={}),p,7600,lambda _:None)
  claim.assert_not_called();buy.assert_not_called();farm.assert_not_called();self.assertEqual(r['creditShortfall'],0)
 def test_native_credit_shortfall_funds_the_exact_owned_rank_and_respects_cap_zero(self):
  for cap,allowed in ((0,False),(7599,False),(7600,True),('balance',True)):
   s=Session(energy=0);s.credit=58;s.update();q=conquest.overview(s._initial)
   def earn(session,profile,target,progress):
    self.assertEqual(target,7600);session.credit+=8000;session.update();return session.profile,dict(results=[],creditsGained=8000,error=None,crystalsSpent=0)
   with patch.object(credits,'ensure',side_effect=earn) as obtain:_,r=blind.prepare(s,s.profile,cap,lambda _:None,quote=q,fund_credits=True)
   self.assertEqual(obtain.call_count,int(allowed));self.assertEqual(r['creditsSpent'],7600 if allowed else 0);self.assertIsNone(r['error'])
   if allowed:self.assertEqual(s.credit,458)
 def test_uncertain_free_reward_prevents_later_farming(self):
  p=self.profile()
  with patch.object(credits.free_rewards,'claim_all_free',return_value=(p,dict(results=[],error='unconfirmed reward'))),patch.object(credits.farming,'run') as farm:
   _,r=credits.ensure(SimpleNamespace(_initial={}),p,7600,lambda _:None)
  farm.assert_not_called();self.assertEqual(r['error'],'unconfirmed reward')
 def test_unconfirmed_credit_bundle_prevents_later_credit_farming(self):
  p=self.profile();p['currencies'].append(dict(type=51,quantity=1000));offer=dict(kind='shipment',currency=51,iconType=3,iconId='GRIND',price=500,key='credit-bundle')
  with patch.object(credits.free_rewards,'claim_all_free',return_value=(p,dict(results=[],error=None))),patch.object(credits.shop,'offers',return_value=[offer]),patch.object(credits.shop,'buy',return_value=(p,dict(results=[],error=None,spendingUncertain=True))),patch.object(credits.farming,'run') as farm:
   _,r=credits.ensure(SimpleNamespace(_initial={}),p,7600,lambda _:None)
  farm.assert_not_called();self.assertIn('reconciliation',r['error'])
 def test_zero_cost_nodes_do_not_become_unbounded_credit_farms(self):
  p=self.profile();row=dict(id='node',energyType=1,cost=0,blocked=None)
  with patch.object(credits.farming,'nodes',return_value=[row]),patch.dict(credits.activities.MISSIONS,{'node':dict(cap='',cooldown='')}),patch.dict(credits.REWARDS,{'node':4000}):self.assertEqual(credits.farms({},p,7542),[])
 def test_low_energy_wait_uses_native_regen_and_no_ticket_or_impossible_pool_means_no_schedule(self):
  p=self.profile();p['energy'][0]['current']=0;row=dict(id='node',energyType=1,cost=6,blocked=None)
  with patch.object(credits.farming,'nodes',return_value=[row]),patch.dict(credits.activities.MISSIONS,{'node':dict(cap='',cooldown='')}),patch.dict(credits.REWARDS,{'node':4000}):
   self.assertEqual(credits.credit_wait({},p,7542),12*360)
   p['currencies'][2]['quantity']=0;self.assertIsNone(credits.credit_wait({},p,7542))

 def test_focused_blind_smart_does_not_mutate_unrelated_era_overcharge(self):
  from snapshot_native_fixture import NativeFixture
  import protocol,account_updates
  native_initial=Session(2)._initial
  class NativeConquest(NativeFixture):
   def initial(self):
    value=super().initial();value[71]=native_initial[71];value[21]=native_initial[21];return value
  for focused in (True,False):
   s=NativeConquest()
   def no_op(session,*args,**kwargs):return protocol.account_snapshot(session),dict(results=[],error=None,crystalsSpent=0)
   with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='focused-blind-scope'),patch.object(smart.free_rewards,'claim_all_free',side_effect=no_op),patch.object(blind,'has_work',return_value=False),patch.object(conquest,'smart_availability',return_value=dict(available=False,reason='fixture')),patch.object(smart.era_overcharge,'has_work',return_value=True),patch.object(smart.era_overcharge,'run',side_effect=no_op) as era:
    _,r=smart.run(s,dict(steps=['free','conquest'],autoUpgrades=True,crystalLimit=0,galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,eventsRoutine=False,raidRoutine=False,shipmentRoutine=False,**(dict(conquestFeatId=FEAT) if focused else {})),lambda _:None)
   self.assertIsNone(r['error'])
   if focused:era.assert_not_called()
   else:self.assertGreater(era.call_count,0)

class ResumeTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.path=Path(self.temp.name)/'queue.json'
  self.patch=patch.object(resume,'_path',self.path);self.patch.start();self.addCleanup(self.patch.stop)
  self.s=Session(2,energy=0);self.s.profile['allyCode']='827292159';self.s.profile['energy']=[dict(type=7,current=0,maximum=144,regenSeconds=720)]
  self.s._conquest_window=dict(event=EVENT,difficulty=8,endsAt=self.s.profile['serverTime']+86400)
  blind.refresh(self.s,self.s.profile,conquest.overview(self.s._initial));self.settings=dict(autoPrepare=True,creditLimit='balance',selected=True,enabled=True)
 def item(self):return resume.candidate(self.s,self.s.profile,self.settings,feat_id=FEAT)
 def test_native_energy_wake_is_bound_to_exact_event_and_reward(self):
  item=self.item();self.assertEqual(item['phase'],'energy');self.assertEqual(item['nextRunAt']-self.s.profile['serverTime'],30*720)
  self.assertEqual((item['event'],item['featId']),(EVENT,FEAT))
  self.s._conquest_window['event']='another';self.assertIsNone(self.item())
 def test_claimed_missing_preview_or_expired_window_never_queues(self):
  self.s._initial[21]=[challenge(7,True)];self.assertIsNone(self.item())
  self.s._initial[21]=[challenge()];self.s._conquest_feat_enemies={};self.assertIsNone(self.item())
  self.s._conquest_window['endsAt']=self.s.profile['serverTime']+10;self.assertIsNone(self.item())
 def test_final_reconciliation_is_required_and_uncertain_writes_do_not_register(self):
  local=SimpleNamespace(valid=True,dirty=False);result=dict(conquestAutomation=self.settings,details={})
  with patch.object(resume,'native_session',return_value=True):
   resume.report(self.s,local,self.s.profile,result,reconciled=False);self.assertFalse(self.path.exists())
   resume.report(self.s,local,self.s.profile,dict(result,spendingUncertain=True),reconciled=True);self.assertFalse(self.path.exists())
   resume.report(self.s,local,self.s.profile,result,reconciled=True)
  self.assertEqual(resume.load()['827292159']['status'],'queued');self.assertIn('conquestDeferred',result)
 def test_wake_runs_only_the_exact_feat_with_zero_crystals_and_marks_claimed_complete(self):
  item=dict(self.item(),status='dispatching');resume.save({'827292159':item});self.s.profile['serverTime']=item['nextRunAt']
  def run(s,options,progress):
   self.assertEqual(options['steps'],['free','conquest']);self.assertEqual(options['conquestFeatId'],FEAT);self.assertEqual(options['crystalLimit'],0);self.assertFalse(options['autoEnergyRefills']);self.assertFalse(options['conquestResume'])
   s._initial[21]=[challenge(7,True)];return s.profile,dict(results=[],details={},error=None)
  with patch.object(smart,'run',side_effect=run):_,r=resume.run(self.s,{},lambda _:None)
  self.assertEqual(r['conquestContinuationStatus'],'complete');self.assertEqual(resume.load()['827292159']['status'],'complete')
 def test_expired_or_other_event_does_not_call_smart(self):
  item=dict(self.item(),status='dispatching');resume.save({'827292159':item});self.s.profile['serverTime']=item['expiresAt']
  with patch.object(smart,'run') as run:_,r=resume.run(self.s,{},lambda _:None)
  run.assert_not_called();self.assertEqual(r['conquestContinuationStatus'],'expired')
 def test_failed_dispatch_pauses_without_resending(self):
  item=dict(self.item(),status='dispatching');resume.save({'827292159':item});self.s.profile['serverTime']=item['nextRunAt']
  with patch.object(smart,'run',return_value=(self.s.profile,dict(results=[],error='unknown finish',spendingUncertain=True))) as run:
   _,r=resume.run(self.s,{},lambda _:None);self.assertEqual(r['conquestContinuationStatus'],'paused')
   resume.run(self.s,{},lambda _:None);self.assertEqual(run.call_count,1)
 def test_background_tick_waits_for_idle_and_persists_dispatch_before_worker(self):
  item=self.item();resume.save({'827292159':item});state=dict(busy=False,connected=True);lock=threading.RLock()
  def worker(path,payload,accounts):
   self.assertEqual(path,'/api/action/conquest.resume-feat');self.assertEqual(resume.load()['827292159']['status'],'dispatching');resume._update('827292159',status='complete')
  server=SimpleNamespace(state=state,multi_action_worker=worker)
  with patch.dict(sys.modules,{'__main__':server}),patch.object(resume.runtime_config,'automation_allowed',return_value=True),patch('maintenance_gate.public',return_value=dict(requested=False)),patch('session_store.list_accounts',return_value=[dict(allyCode='827292159')]):
   state['busy']=True;self.assertFalse(resume.tick(state,lock,item['nextRunAt']));state['busy']=False
   self.assertTrue(resume.tick(state,lock,item['nextRunAt']))
  self.assertFalse(state['busy']);self.assertEqual(resume.load()['827292159']['status'],'complete')

if __name__=='__main__':unittest.main()
