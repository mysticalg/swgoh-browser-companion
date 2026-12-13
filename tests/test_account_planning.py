"""Real native read/cache wrappers with offline transport and no durable writes."""
import copy,sys,unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import account_updates as updates,account_planning as planning,protocol,smart,actions
from protocol import field,account_snapshot,finish_snapshot

class NativePlanSession(protocol.Session):
 def __init__(self):
  self.wallet=1000;self.reads=0;self.enrichments=0;self.calls=[];self.fail=False;self.server_time=100
  self.connection_source='offline';self.saved_session=True
 def wire(self):
  return {2:[field(7,'Offline fixture')+field(19,123456789)+field(3,85)+field(2,20)+field(4,field(1,1)+field(2,100)+field(3,144)+field(4,360))],5:[field(9,field(1,2)+field(2,self.wallet))]}
 def rpc(self,service,method,payload=b''):
  self.calls.append((service,method))
  if method=='GetInitialData':self.reads+=1;return self.wire()
  if self.fail:raise TimeoutError('offline fixture')
  if method=='Craft':self.wallet-=10
  return {}
 def enrich_profile(self,profile):
  self.enrichments+=1;profile['displayRevision']=profile.get('balanceRevision');return profile

class AccountPlanningTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.stack.enter_context(patch.object(updates,'operation_scope',return_value='offline-plan'))
  self.stack.enter_context(patch.object(updates,'publish'))
  self.stack.enter_context(patch('account_inspection.install_session'))
  self.stack.enter_context(patch('telemetry_history.record_snapshot'))
  self.stack.enter_context(patch('operation_log.emit'))
  updates.install(NativePlanSession);self.s=NativePlanSession()
 def test_nested_task_reads_and_finalizers_do_one_read_and_one_full_display_build(self):
  @planning.planning
  def child(s):
   p=s.account();finish_snapshot(s,p);return s.account(),dict(error=None)
  @planning.planning
  def parent(s):
   for _ in range(5):p,_=child(s)
   return p,dict(error=None)
  profile,result=parent(self.s)
  self.assertEqual((self.s.reads,self.s.enrichments),(1,1))
  self.assertEqual(result['accountCalls']['fullAccountReads'],1)
  self.assertEqual(result['accountCalls']['previewBuilds'],1)
  self.assertEqual(result['accountCalls']['deferredPreviewBuilds'],5)
  self.assertEqual(profile['displayRevision'],profile['balanceRevision'])
 def test_real_smart_and_registry_share_the_same_outer_planning_boundary(self):
  def task(s,*args,**kwargs):
   p=s.account();finish_snapshot(s,p);return s.account(),dict(results=[],error=None)
  with patch.object(smart.free_rewards,'claim_all_free',side_effect=task),patch.object(smart.shop,'buy',side_effect=task),patch.object(smart.guild,'claim_rewards',side_effect=task):
   profile,result=actions.execute('smart.run',self.s,dict(steps=['free','shop','raids'],autoResources=False,autoUpgrades=False,crystalLimit=0),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual((self.s.reads,self.s.enrichments),(1,1))
  self.assertEqual(result['accountCalls']['fullAccountReads'],1)
  self.assertEqual(result['accountCalls']['previewBuilds'],1)
  self.assertIn('displayRevision',profile)
 def test_mutation_forces_one_new_read_but_no_extra_preview_build(self):
  @planning.planning
  def task(s):
   s.account();s.rpc('CraftingRpc','Craft');p=s.account();finish_snapshot(s,p);return s.account(),dict(error=None)
  p,r=task(self.s)
  self.assertEqual((self.s.reads,self.s.enrichments),(2,1))
  self.assertEqual(r['accountCalls']['fullAccountReads'],2)
  self.assertEqual(p['currencies'][0]['quantity'],990)
 def test_read_only_lookup_does_not_throw_away_the_account_snapshot(self):
  @planning.planning
  def task(s):
   s.account();s.rpc('PlayerRpc','GetPlayerArenaProfile');return s.account(),dict(error=None)
  task(self.s);self.assertEqual((self.s.reads,self.s.enrichments),(1,1))
 def test_repeated_finalizers_use_the_enrichment_cache_and_do_not_alias(self):
  p=account_snapshot(self.s);a=finish_snapshot(self.s,p);b=finish_snapshot(self.s,p)
  a['currencies'][0]['quantity']=0
  self.assertEqual((self.s.reads,self.s.enrichments),(1,1));self.assertEqual(b['currencies'][0]['quantity'],1000)
 def test_resource_only_receipt_requires_one_complete_state_read_at_final_boundary(self):
  @planning.planning
  def task(s):
   p=s.account();s.rpc('StoreRpc','RefreshEnergy');s.wallet=950
   p['currencies'][0]['quantity']=950;p['balanceRevision']='refill:fixture'
   s._initial=s.wire();s._account_read_cache=('offline-plan',updates.time.monotonic(),copy.deepcopy(p))
   return p,dict(error=None)
  p,r=task(self.s)
  self.assertEqual((self.s.reads,self.s.enrichments),(2,1));self.assertEqual(p['snapshotRevision'],p['balanceRevision'])
  self.assertEqual(r['accountCalls']['fullAccountReads'],2)
 def test_preview_cache_is_not_reused_after_balance_revision_changes(self):
  p=account_snapshot(self.s);finish_snapshot(self.s,p)
  p['balanceRevision']='changed';p['snapshotRevision']='changed'
  finish_snapshot(self.s,p);self.assertEqual(self.s.enrichments,2)
 def test_failure_restores_planning_depth_without_building_unconfirmed_display(self):
  @planning.planning
  def task(s):s.account();raise TimeoutError('offline fixture')
  with self.assertRaises(TimeoutError):task(self.s)
  self.assertEqual(self.s._account_planning_depth,0);self.assertEqual(self.s.enrichments,0)
  self.assertIn('displayRevision',self.s.account())

if __name__=='__main__':unittest.main()
