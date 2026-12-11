import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first
import questpacks

class Session:
 def __init__(self,current=9,advance=True,price=250):
  self.current=current;self.advance=advance;self.calls=[];self.profile=dict(serverTime=1,roster=[],currencies=[dict(type=4,quantity=10000),dict(type=2,quantity=75)])
  self._initial={18:[field(1,field(1,'premium-pack-silver')+field(2,field(1,4)+field(2,price))+field(6,10))]};self.save()
 def save(self):self._initial[21]=[field(1,'lt-open-pack')+field(2,self.current)+field(3,10)]
 def account(self):return copy.deepcopy(self.profile)
 def rpc(self,service,method,payload):
  assert (service,method)==('StoreRpc','BuyItem')
  request=decode(payload);assert first(request,2)==4
  count=first(request,9);self.calls.append(count);self.profile['currencies'][0]['quantity']-=250*count
  if self.advance:self.current+=count
  self.save();return {1:[field(2,field(1,field(1,4)+field(2,250*count)))]}

class QuestPackTests(unittest.TestCase):
 def test_native_nine_of_ten_quest_opens_only_one_card_and_verifies_counter(self):
  s=Session();p,r=questpacks.run(s,{},lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual(s.calls,[1]);self.assertEqual(r['cards'],1)
  self.assertEqual(r['allyPointsSpent'],250);self.assertEqual(r['crystalsSpent'],0)
  self.assertEqual(r['results'][-1]['current'],10);self.assertEqual(r['results'][-1]['status'],'progress verified')
 def test_uses_native_batch_only_up_to_remaining_target(self):
  s=Session(current=4);_,r=questpacks.run(s,{},lambda _:None)
  self.assertEqual(s.calls,[6]);self.assertEqual(r['cards'],6)
 def test_maximum_cards_is_shared_and_preserves_partial_progress(self):
  s=Session(current=0);_,r=questpacks.run(s,dict(maxCards=2),lambda _:None)
  self.assertEqual(s.calls,[2]);self.assertEqual(r['results'][-1]['current'],2)
 def test_stalled_counter_never_spends_the_rest_of_the_wallet(self):
  s=Session(advance=False);_,r=questpacks.run(s,{},lambda _:None)
  self.assertEqual(s.calls,[1]);self.assertEqual(r['results'][-1]['status'],'blocked')
 def test_changed_offer_price_and_no_pending_quest_never_purchase(self):
  for s in (Session(price=300),Session(current=10)):
   questpacks.run(s,{},lambda _:None);self.assertEqual(s.calls,[])
 def test_paid_or_blocked_objective_is_not_admitted(self):
  row=dict(id='q',description='Open 10 data cards in the Store',current=0,target=10)
  for flag in ('passGated','claimBlocked','shardRequirements'):
   with patch.object(questpacks.objectives,'overview',return_value=[dict(row,**{flag:True})]):
    self.assertEqual(questpacks.plans({},dict(serverTime=1)),[])

if __name__=='__main__':unittest.main()
