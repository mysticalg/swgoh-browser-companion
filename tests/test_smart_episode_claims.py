"""Every Smart selection claims all earned free ranks from final native state."""
import copy,unittest
from contextlib import ExitStack
from unittest.mock import patch
from test_episode_point_rewards import EpisodeServer
from test_smart_two_snapshots import KEY,nodes
from protocol import field,decode,first,account_snapshot,RpcError
import smart,smart_snapshot as local,account_updates,farming,free_rewards

OPTIONS=dict(steps=[],galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,eventsRoutine=False,
 autoEnergyRefills=False,autoUpgrades=False,autoResources=False,autoFarming=False,crystalLimit=0)


class ClaimServer(EpisodeServer):
 def __init__(self,code='400000001'):
  self.claims=set();self.claim_requests=[];self.fail=None;self.native_late_points=None
  super().__init__(code)
 def initial(self):
  initial=super().initial();initial[83][0]+=b''.join(field(3,rank) for rank in sorted(self.claims));return initial
 def rpc(self,service,method,payload=b''):
  if method=='GetInitialData' and self.calls.count('GetInitialData')==1 and self.native_late_points is not None:
   self.points=self.native_late_points;self.native_late_points=None
  if (service,method)!=('SagaRpc','ClaimEpisodeTrackReward'):return super().rpc(service,method,payload)
  request=decode(payload)
  if set(request)!={1} or len(request[1])!=1:raise AssertionError('Only an earned free rank may be claimed')
  rank=first(request,1);self.claim_requests.append(rank);self.calls.append(method);self._last_rpc_updates=[]
  if rank in self.claims or rank>self.points:raise AssertionError('Duplicate or locked rank submitted')
  if self.fail=='decline':raise RpcError(9)
  if self.fail!='not-saved':self.claims.add(rank)
  self.credits+=10
  if self.fail=='lost':raise TimeoutError('Fixture accepted the claim but its response was lost')
  return {1:[field(1,field(1,field(1,1)+field(2,10)))]}


class SmartEpisodeClaimTests(unittest.TestCase):
 def setUp(self):
  stack=ExitStack();self.addCleanup(stack.close)
  stack.enter_context(patch.object(account_updates,'publish'))
  stack.enter_context(patch.object(account_updates,'publish_projection'))
  stack.enter_context(patch.object(account_updates,'operation_scope',return_value='episode-auto-claims-fixture'))
  self.definition=dict(id='episode-fixture',regularImmediateRankRewardPreview=[dict(rankStart=rank) for rank in (1000,3000,6000)])
  stack.enter_context(patch.dict(free_rewards.CATALOGUE,{'episodes':[self.definition]}))
  stack.enter_context(patch.object(farming,'nodes',nodes))
  stack.enter_context(patch.dict(farming.MISSIONS,{KEY:dict(cap='',cooldown='',cost=[dict(type=8,id='PVE',minQuantity=6,maxQuantity=6)])}))
 def run_smart(self,session,**options):
  return smart.run(session,dict(OPTIONS,**options),lambda _:None)

 def test_all_eleven_alts_claim_new_farming_thresholds_every_time_without_free_or_quests_selected(self):
  for index in range(11):
   session=ClaimServer(str(400000001+index));expected=set()
   for grant,new_ranks in [(3000,{1000,3000}),(3000,{6000}),(0,set())]:
    with self.subTest(alt=index,grant=grant):
     before=len(session.claim_requests);session.grant=grant;session.stored[1]=6;session.tickets=1
     # Zero new points is a separate no-action Smart selection, verifying
     # that saved claims are not repeated in the following run.
     options=dict(steps=['farming'],farmNode=KEY,autoFarming=True) if grant else {}
     profile,result=self.run_smart(session,**options);expected|=new_ranks
     self.assertIsNone(result['error'],result);self.assertFalse(result['stageFailures'])
     self.assertTrue(result['episodeRewardProof']['verified'],result)
     self.assertEqual(result['episodeRewardProof']['remaining'],[])
     self.assertEqual(set(result['episodeRewardProof']['claimedRegularRanks']),expected)
     self.assertEqual(set(session.claim_requests[before:]),new_ranks)
     self.assertEqual(result['episodeRewardPickup']['claimed'],len(new_ranks))
     self.assertEqual(result['snapshotStats']['remoteSnapshots'],3 if new_ranks else 2)
     self.assertEqual(result['crystalsSpent'],0)
     self.assertEqual(profile['allyCode'],session.code)

 def test_points_only_visible_in_final_native_snapshot_are_claimed(self):
  session=ClaimServer();session.native_late_points=3000
  _,result=self.run_smart(session)
  self.assertIsNone(result['error'],result)
  self.assertEqual(session.claim_requests,[1000,3000])
  self.assertTrue(result['episodeRewardProof']['verified'])

 def test_points_from_final_daily_pickup_are_claimed_after_that_pickup(self):
  session=ClaimServer()
  def final_daily(client,owner,profile):
   client.points=3000;client._initial[83]=[field(1,'episode-fixture')+field(2,3000)]
   owner.confirmed_initial=copy.deepcopy(client._initial)
   return profile
  @local.tracked(end_only=True)
  def run(client):
   profile=account_snapshot(client);owner=client._smart_snapshot
   owner.episode_rewards_requested=True;owner.daily_completion_requested=True
   return profile,dict(error=None,results=[],rewards=[],rewardReceipts=0,unparsedRewardFields=[])
  with patch.object(local.daily_finalization,'pickup',side_effect=final_daily):
   _,result=run(session)
  self.assertEqual(session.claim_requests,[1000,3000])
  self.assertTrue(result['episodeRewardProof']['verified'],result)

 def test_all_fifty_unlocked_tiers_are_claimed_once_and_low_points_do_not_claim(self):
  self.definition['regularImmediateRankRewardPreview']=[dict(rankStart=1000*i) for i in range(1,51)]
  session=ClaimServer();session.points=50000
  _,result=self.run_smart(session)
  self.assertIsNone(result['error'],result)
  self.assertEqual(session.claim_requests,list(range(1000,50001,1000)))
  self.assertEqual(result['episodeRewardPickup']['claimed'],50)
  low=ClaimServer();low.points=999
  _,result=self.run_smart(low)
  self.assertIsNone(result['error'],result);self.assertEqual(low.claim_requests,[])
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)

 def test_declined_lost_and_unsaved_claims_are_not_repeated_or_marked_complete(self):
  for failure in ('decline','lost','not-saved'):
   with self.subTest(failure=failure):
    session=ClaimServer();session.points=1000;session.fail=failure
    _,result=self.run_smart(session)
    self.assertTrue(result['error'],result)
    self.assertFalse(result['episodeRewardProof']['verified'])
    self.assertTrue(result['completedWithErrors'])
    self.assertEqual(session.claim_requests,[1000])

 def test_expired_episode_and_already_claimed_ranks_are_not_submitted(self):
  session=ClaimServer();session.points=6000;session.claims={1000,3000,6000}
  _,result=self.run_smart(session)
  self.assertIsNone(result['error'],result);self.assertEqual(session.claim_requests,[])
  self.definition['endTime']=1
  _,result=self.run_smart(session)
  self.assertIsNone(result['error'],result)
  self.assertTrue(result['episodeRewardProof']['verified'])
  self.assertEqual(session.claim_requests,[])

 def test_uncertain_account_defers_claims_and_cannot_report_success(self):
  session=ClaimServer();session.points=1000
  @local.tracked(end_only=True)
  def run(client):
   profile=account_snapshot(client);client._smart_snapshot.episode_rewards_requested=True
   return profile,dict(error=None,spendingUncertain=True,results=[])
  _,result=run(session)
  self.assertEqual(session.claim_requests,[])
  self.assertTrue(result['completedWithErrors'])
  self.assertTrue(result['error'])
  self.assertTrue(result['episodeRewardProof']['deferred'])
  self.assertFalse(result['episodeRewardProof']['verified'])

 def test_deferred_episode_claims_preserve_the_actual_blocking_stage(self):
  session=ClaimServer();session.points=1000
  @local.tracked(end_only=True)
  def run(client):
   profile=account_snapshot(client);client._smart_snapshot.episode_rewards_requested=True
   return profile,dict(error=None,reconciliationNeeded=True,stageFailures=[dict(activity='Mod review',reason='Mod ownership needs confirmation',reconciliationNeeded=True)],results=[])
  _,result=run(session)
  self.assertEqual(session.claim_requests,[]);self.assertIn('Mod review: Mod ownership needs confirmation',result['error'])
  self.assertTrue(result['episodeRewardProof']['deferred'])


if __name__=='__main__':unittest.main()
