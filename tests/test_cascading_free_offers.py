"""Native cascading step selection; no paid purchase or future free previews."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,Session
import free_rewards as f

def item(id,currency=13,limit=1,limit_id=''):
 return field(1,id)+field(2,field(1,currency)+field(2,0 if currency==13 else 199))+field(7,limit)+field(63,limit_id)

def state(items,purchased=(),extra=b'',start=1,end=200,requirement=b''):
 chain=field(1,'chain')+b''.join(field(2,id) for id,currency in items)+field(6,start)+field(7,end)+field(3,requirement)
 return {18:[b''.join(field(1,item(id,currency)) for id,currency in items)+field(21,chain)+extra],19:[b''.join(field(1,field(1,id)+field(2,count)) for id,count in purchased)],2:[field(3,85)]}

class CascadingFreeOfferTests(unittest.TestCase):
 def keys(self,initial):return [a['key'] for a in f.plan(initial,100)]
 def test_only_current_free_step_is_counted_then_paid_step_blocks_future_freebies(self):
  initial=state([('first',13),('paid',3),('future',13)],extra=field(1,item('bronzium')))
  self.assertEqual(self.keys(initial),['store:first','store:bronzium'])
  initial[19]=[field(1,field(1,'first')+field(2,1))]
  self.assertEqual(self.keys(initial),['store:bronzium'])
  initial[19][0]+=field(1,field(1,'paid')+field(2,1))
  self.assertEqual(self.keys(initial),['store:future','store:bronzium'])
 def test_current_paid_chain_makes_no_buy_request_for_any_future_free_step(self):
  initial=state([('paid',3),('free2',13),('free3',13)])
  class Fake:
   _initial=initial
   def account(self):return dict(serverTime=100,freeClaims=f.public_plan(self._initial,100))
   def rpc(self,*args):raise AssertionError('A locked free preview was attempted')
  _,result=f.claim_all_free(Fake());self.assertEqual(result['claimed'],0);self.assertEqual(result['results'],[])
 def test_chain_time_gate_and_native_level_gate_are_respected(self):
  req=field(1,1)+field(2,field(1,20)+field(3,85))
  initial=state([('first',13)],requirement=req)
  self.assertEqual(self.keys(initial),['store:first'])
  initial[2]=[field(3,84)];self.assertEqual(self.keys(initial),[])
  self.assertEqual(self.keys(state([('first',13)],start=101)),[])
  self.assertEqual(self.keys(state([('first',13)],end=99)),[])
  unknown=field(2,field(1,999)+field(3,1))
  self.assertEqual(self.keys(state([('first',13)],requirement=unknown)),[])
 def test_missing_predecessor_is_not_guessed_as_purchased(self):
  initial=state([('missing',3),('later',13)])
  store=decode(initial[18][0]);initial[18]=[field(1,item('later'))+field(21,store[21][0])]
  self.assertEqual(self.keys(initial),[])
 def test_chain_advances_after_one_purchase_not_the_entire_purchase_limit(self):
  initial=state([('first',13),('second',13)],purchased=[('first',1)])
  store=decode(initial[18][0]);initial[18]=[field(1,item('first',limit=3))+field(1,item('second'))+field(21,store[21][0])]
  self.assertEqual(self.keys(initial),['store:second'])
 def test_native_purchase_count_uses_max_of_id_and_shared_limit_plus_ea_entitlements(self):
  initial={19:[field(1,field(1,'pack')+field(2,1))+field(1,field(1,'shared')+field(2,2))]}
  def message(kind,store_id='pack',end=200):return field(8,kind)+field(35,field(1,store_id))+field(6,end)
  initial[16]=[b''.join(field(1,m) for m in [message(26),message(26,'other'),message(23),message(26,end=99)])]
  self.assertEqual(f.store_purchase_count(initial,decode(item('pack',limit_id='shared')),100),3)
 def session(self,after,response=None,error=False):
  class Fake:
   def __init__(self):self._initial={18:[field(1,item('pack'))]};self.calls=0
   def account(self):return dict(serverTime=100,freeClaims=f.public_plan(self._initial,100))
   def rpc(self,service,method,payload):
    self.calls+=1;assert first(decode(payload),2)==13
    self._initial=after
    if error:raise f.RpcError(9)
    return response or {}
  return Fake()
 def test_price_change_or_disappearance_alone_never_counts_as_a_claim(self):
  for after in ({18:[field(1,item('pack',3))]},{}):
   session=self.session(after);_,result=f.claim_all_free(session)
   self.assertEqual(session.calls,1);self.assertEqual(result['claimed'],0);self.assertEqual(result['results'][0]['status'],'unverified')
 def test_purchase_counter_or_receipt_verifies_a_free_claim(self):
  after={19:[field(1,field(1,'pack')+field(2,1))]}
  for session in (self.session(after),self.session({},response={1:[field(1,field(1,field(1,1)+field(2,5)))]})):
   _,result=f.claim_all_free(session);self.assertEqual(result['claimed'],1);self.assertEqual(session.calls,1)
 def test_server_rejection_after_tier_changes_is_skipped_without_false_claim_or_retry(self):
  session=self.session({18:[field(1,item('pack',3))]},error=True)
  _,result=f.claim_all_free(session)
  self.assertEqual(result['claimed'],0);self.assertEqual(result['results'][0]['status'],'skipped')
  self.assertEqual(session._free_declined,{});self.assertEqual(session.calls,1)
 def test_obsolete_declines_are_removed_from_available_free_summary(self):
  import activities,unlocks
  session=SimpleNamespace(_initial={},_free_declined={'store:future':dict(key='store:future',until=200)},connection_source='test',saved_session=False)
  profile=dict(serverTime=100,freeClaims=[])
  with patch.object(activities,'bronzium_quote',return_value={}),patch.object(unlocks,'unlock_quote',return_value={}),patch.dict(sys.modules,{'actions':SimpleNamespace(enrich=lambda *a:None)}):
   result=Session.enrich_profile(session,profile)
  self.assertEqual(result['freeUnavailable'],[])
 def test_idle_reload_filters_an_older_session_summary_without_dropping_real_declines(self):
  initial=state([('paid',3),('future',13)],extra=field(1,item('ordinary')))
  profile=dict(serverTime=100,freeUnavailable=[dict(key='store:future'),dict(key='store:ordinary')])
  f.filter_unavailable(initial,profile)
  self.assertEqual(profile['freeUnavailable'],[dict(key='store:ordinary')])

if __name__=='__main__':unittest.main()
