import sys,unittest,importlib
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import activities,protocol

class ChallengeResourceTests(unittest.TestCase):
 def test_no_tickets_skips_native_sim_calls(self):
  class Session:
   _initial={}
   def account(self):return dict(serverTime=1,currencies=[dict(type=15,quantity=0)])
   def rpc(self,service,method,*args):
    if method!='GetEvents':raise AssertionError('No tickets')
    return {}
  with patch.object(activities,'remaining',return_value=2):_,rows=activities.run_challenge_dailies(Session())
  self.assertEqual(len(rows),2);self.assertTrue(all('No SIM tickets' in r['reason'] for r in rows))
 def test_insufficient_resource_code_stops_this_challenge_without_aborting_other_work_after_reload(self):
  importlib.reload(protocol)
  class Session:
   _initial={}
   calls=[]
   def account(self):return dict(serverTime=1,currencies=[dict(type=15,quantity=5)])
   def rpc(self,service,method,*args):
    self.calls.append(method)
    if method=='RedeemGrindTicketsMulti':raise protocol.RpcError(40)
    return {}
  s=Session();option=dict(event='e',instance='i',identifier=b'',mission={'mission':'Mi01'})
  with patch.object(activities,'remaining',side_effect=lambda p,fragment:2 if fragment=='complete_challenge_battle' else 0),patch.object(activities,'challenge_options',return_value=[option]):_,rows=activities.run_challenge_dailies(s)
  self.assertEqual(s.calls.count('RedeemGrindTicketsMulti'),1);self.assertEqual(rows[0]['status'],'blocked');self.assertIn('code 40',rows[0]['reason'])

if __name__=='__main__':unittest.main()
