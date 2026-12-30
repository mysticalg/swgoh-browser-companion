import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import events,job_control
from protocol import RpcError
from test_marquee_replays import Session

class DeclinedSession(Session):
 def __init__(self):super().__init__(stars=7);self.reads=0
 def account(self):self.reads+=1;return super().account()
 def rpc(self,service,method,payload=b''):
  if method=='RedeemGrindTicketsMulti':self.battles+=1;raise RpcError(9)
  return super().rpc(service,method,payload)

class DeclinedEventTests(unittest.TestCase):
 def test_rejected_entry_is_not_repeated_by_later_passes_or_followed_by_reward_sweep(self):
  s=DeclinedSession();token=dict(id='run1')
  with patch.object(events,'event_squad',return_value=b''),patch.object(events,'claim_all_free') as claim,patch.object(job_control,'current',return_value=token):
   events.run_events(s);_,r,_=events.run_events(s)
  self.assertEqual(s.battles,1);self.assertEqual(s.finishes,0);self.assertEqual(s.reads,2)
  self.assertEqual(r['results'][0]['status'],'skipped');claim.assert_not_called()
 def test_changed_level_and_new_run_each_allow_a_fresh_attempt(self):
  s=DeclinedSession();token=dict(id='run1')
  with patch.object(events,'event_squad',return_value=b''),patch.object(events,'claim_all_free'),patch.object(job_control,'current',side_effect=lambda:token):
   events.run_events(s);s.profile['level']=30;events.run_events(s)
   token['id']='run2';events.run_events(s)
  self.assertEqual(s.battles,3)

if __name__=='__main__':unittest.main()
