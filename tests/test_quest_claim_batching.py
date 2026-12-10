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
