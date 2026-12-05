import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
from war import war_quotes,execute
import actions

ID='ship.NORMAL_DIFF';NOW=1796400000
def snapshot(complete=False,sim=True,cap_used=0,expiry=1796421600,claim=False):
 nodes=[]
 for i in range(24):nodes.append(field(2,field(1,ID+':'+str(i))+field(3,5 if complete else 4 if claim and i==1 else 5 if claim and i==0 else 3 if i==0 else 2)))
 return {35:[field(1,ID)+b''.join(nodes)+field(5,85)+field(6,int(sim))+field(7,68)],33:[field(1,'WAR:'+ID)+field(2,cap_used)+field(4,expiry*1000)]}
class Session:
 def __init__(self,initial):self._initial=initial;self.calls=[]
 def account(self):return {'serverTime':NOW}
 def rpc(self,service,method,payload):
  self.calls.append((service,method,payload))
  if method=='RedeemGrindTicketsMulti':self._initial=snapshot(complete=True)
  elif method=='ResetWar':self._initial=snapshot(cap_used=1)
  elif method=='ClaimWarChest':self._initial=snapshot()
  return {2:[field(1,field(1,field(1,1)+field(2,100)))]}

class WarTest(unittest.TestCase):
 def test_quote_counts_battles_and_chests_separately(self):
  q=war_quotes(snapshot(complete=True,cap_used=1),NOW)[0]
  self.assertEqual((q['battlesCompleted'],q['battlesTotal'],q['chestsClaimed'],q['chestsTotal']),(12,12,12,12));self.assertFalse(q['resetAvailable']);self.assertFalse(q['simAvailable'])
 def test_incomplete_war_is_never_reset(self):
  session=Session(snapshot())
  with self.assertRaises(ValueError):execute(session,{'warId':ID},lambda _:None,'restart')
  self.assertEqual(session.calls,[])
 def test_expired_daily_cap_allows_free_completed_war_restart(self):
  self.assertTrue(war_quotes(snapshot(complete=True,cap_used=1,expiry=NOW-1),NOW)[0]['resetAvailable'])
 def test_simulation_matches_native_war_request_and_verifies_progress(self):
  session=Session(snapshot());_,r=execute(session,{'warId':ID},lambda _:None,'sim')
  request=decode(session.calls[0][2]);inner=decode(first(request,1));self.assertEqual(first(request,2),3);self.assertEqual(first(inner,2),12);self.assertEqual(text(inner,3),ID);self.assertNotIn(1,inner)
  self.assertEqual(r['results'][0]['status'],'completed');self.assertEqual(r['rewards'][0]['quantity'],100)
 def test_server_simulation_flag_is_required(self):
  session=Session(snapshot(sim=False))
  with self.assertRaises(ValueError):execute(session,{'warId':ID},lambda _:None,'sim')
  self.assertEqual(session.calls,[])
 def test_foreign_war_and_unknown_payload_fields_are_rejected(self):
  for payload in ({'warId':'foreign'},{'warId':ID,'service':'OtherRpc'}):
   session=Session(snapshot())
   with self.assertRaises(ValueError):execute(session,payload,lambda _:None,'claim')
   self.assertEqual(session.calls,[])
 def test_unknown_action_cannot_select_arbitrary_method(self):
  session=Session(snapshot())
  with self.assertRaises(ValueError):actions.execute('__import__',session,{},lambda _:None)
  self.assertEqual(session.calls,[])
if __name__=='__main__':unittest.main()
