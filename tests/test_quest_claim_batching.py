import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode
import free_rewards as rewards

class Session:
 def __init__(self,count=12,stalled=False):self.ids=[f'q{i}' for i in range(count)];self.claimed=set();self.calls=[];self.reads=0;self.stalled=stalled;self._initial={}
 def account(self):self.reads+=1;return dict(serverTime=1,roster=[],freeClaims=[])
 def rpc(self,service,method,payload):
  assert (service,method)==('SagaRpc','ClaimQuestsAndHeadlines')
  ids=[x.decode() for x in decode(payload).get(1,[])];self.calls.append(ids)
  if not self.stalled:self.claimed.update(ids)
  return {1:[field(1,field(1,field(1,1)+field(2,len(ids)*10)))]}
 def plan(self,*args):return [dict(key='objective:'+id,category='Completed objectives',title=id,service='SagaRpc',method='ClaimQuestsAndHeadlines',payload=field(1,id)) for id in self.ids if id not in self.claimed]

class QuestClaimBatchingTests(unittest.TestCase):
 def test_singular_challenge_claims_send_twelve_requests_then_one_snapshot(self):
  s=Session()
  def ordinary_plan(*args):return [dict(a,service='ChallengeRpc',method='ClaimChallenge') for a in s.plan()]
  def claim(service,method,payload):
   self.assertEqual((service,method),('ChallengeRpc','ClaimChallenge'))
   ids=[x.decode() for x in decode(payload).get(1,[])];self.assertEqual(len(ids),1)
   s.calls.append(ids);s.claimed.update(ids)
   return {1:[field(1,field(1,field(1,1)+field(2,10)))]}
  s.rpc=claim
  with patch.object(rewards,'plan',side_effect=ordinary_plan):_,r=rewards.claim_all_free(s)
  self.assertEqual((len(s.calls),s.reads,r['claimed']),(12,2,12))
  self.assertEqual(r['verificationRefreshes'],1);self.assertEqual(r['claimRequests'],12)
  self.assertEqual(sum(row['quantity'] for row in r['rewards']),120)
 def test_singular_claim_group_is_bounded_to_twenty_and_never_replays_stalled_ids(self):
  s=Session(25)
  def ordinary_plan(*args):return [dict(a,service='ChallengeRpc',method='ClaimChallenge') for a in s.plan()]
  def claim(service,method,payload):
   ids=[x.decode() for x in decode(payload).get(1,[])];s.calls.append(ids);return {}
  s.rpc=claim
  with patch.object(rewards,'plan',side_effect=ordinary_plan):_,r=rewards.claim_all_free(s)
  self.assertEqual((len(s.calls),s.reads),(25,3));self.assertEqual(r['claimed'],0)
  self.assertEqual(len({id for ids in s.calls for id in ids}),25)
 def test_unknown_response_stops_subsequent_claims_and_verifies_prior_success_once(self):
  s=Session(12)
  def ordinary_plan(*args):return [dict(a,service='ChallengeRpc',method='ClaimChallenge') for a in s.plan()]
  def claim(service,method,payload):
   ids=[x.decode() for x in decode(payload).get(1,[])];s.calls.append(ids)
   if len(s.calls)==2:raise TimeoutError()
   s.claimed.update(ids);return {}
  s.rpc=claim
  with patch.object(rewards,'plan',side_effect=ordinary_plan):_,r=rewards.claim_all_free(s)
  self.assertEqual((len(s.calls),s.reads,r['claimed']),(2,2,1));self.assertTrue(r['error'])
 def test_twelve_ready_quests_use_one_native_claim_and_one_verification(self):
  s=Session()
  with patch.object(rewards,'plan',side_effect=s.plan):_,r=rewards.claim_all_free(s)
  self.assertEqual((len(s.calls),s.reads,r['claimed']),(1,2,12))
  self.assertEqual(sum(row['quantity'] for row in r['rewards']),120)
  self.assertEqual(sum(item['quantity'] for row in r['results'] for item in row['rewards']),120)
  self.assertEqual(len({row['questId'] for row in r['results']}),12)
 def test_batch_size_is_bounded_and_stalled_flags_are_not_replayed(self):
  s=Session(55,stalled=True)
  with patch.object(rewards,'plan',side_effect=s.plan):_,r=rewards.claim_all_free(s)
  self.assertEqual([len(c) for c in s.calls],[50,5]);self.assertEqual(r['claimed'],0)
  self.assertTrue(all(row['status']=='unverified' for row in r['results']))
 def test_categories_are_applied_before_constructing_batch(self):
  s=Session()
  with patch.object(rewards,'plan',side_effect=s.plan):_,r=rewards.claim_all_free(s,categories={'Inbox'})
  self.assertEqual((s.calls,r['claimed']),([],0))

if __name__=='__main__':unittest.main()
