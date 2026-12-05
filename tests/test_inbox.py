import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
from inbox import messages,claim_all
def message(id,kind=1,attachment=True,expiry=0):
 raw=field(1,id)+field(3,'Test subject')+field(5,'Test body')+field(8,kind)+field(6,expiry)
 if attachment:raw+=field(7,field(1,'PREMIUM')+field(2,3)+field(4,25)+field(5,25))
 return raw
def initial(*raw):return {16:[b''.join(field(1,m) for m in raw)]}
class InboxTest(unittest.TestCase):
 def test_only_active_ordinary_rewards_are_claimable(self):
  m=messages(initial(message('reward'),message('invite',2),message('purchase',26),message('info',attachment=False),message('expired',expiry=50)),100)
  self.assertEqual(len(m),4);self.assertEqual([x['id'] for x in m if x['claimable']],['reward']);self.assertEqual(m[0]['rewards'][0]['name'],'Crystals')
 def test_generic_reward_receipts_are_claimable(self):
  self.assertTrue(messages(initial(message('conversion',20)),100)[0]['claimable'])
 def test_claim_uses_fresh_ids_accept_action_and_verifies_removal(self):
  class Fake:
   def __init__(self):self.items=[dict(id='one',claimable=True,type=4),dict(id='invite',claimable=False,type=2)];self.calls=[]
   def account(self):return {'inbox':[dict(i) for i in self.items]}
   def rpc(self,service,method,payload):
    self.calls.append((service,method,decode(payload)));self.items=self.items[1:];return {}
  s=Fake();after,result=claim_all(s);self.assertEqual(result['claimed'],1);self.assertEqual(result['remaining'],0);self.assertEqual(s.calls[0][:2],('PlayerRpc','UpdateInbox'));self.assertEqual(first(s.calls[0][2],2),0);self.assertEqual(text(s.calls[0][2],1),'one');self.assertEqual(first(s.calls[0][2],4),4);self.assertEqual(after['inbox'][0]['id'],'invite')
 def test_ambiguous_failure_stops_without_retry(self):
  class Fake:
   calls=0
   def account(self):return {'inbox':[dict(id=i,claimable=True,type=1) for i in ['one','two']]}
   def rpc(self,*args):self.calls+=1;raise TimeoutError()
  s=Fake();_,r=claim_all(s);self.assertEqual(s.calls,1);self.assertEqual(r['claimed'],0);self.assertTrue(r['error'])
 def test_successful_response_without_removal_is_not_claimed(self):
  class Fake:
   def account(self):return {'inbox':[dict(id='one',claimable=True,type=1)]}
   def rpc(self,*args):return {}
  _,r=claim_all(Fake());self.assertEqual(r['claimed'],0);self.assertEqual(r['unverified'],1)
 def test_empty_inbox_sends_no_accept_request(self):
  class Fake:
   def account(self):return {'inbox':[]}
   def rpc(self,*args):raise AssertionError('No claim expected')
  _,r=claim_all(Fake());self.assertEqual(r['claimed'],0);self.assertEqual(r['eligible'],0)
if __name__=='__main__':unittest.main()
