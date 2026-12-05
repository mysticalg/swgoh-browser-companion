import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field
import events
PARENT=field(1,'EVENTS')+field(2,'CHALLENGES')+field(3,'CREDIT')+field(4,4)
def fixture(progress=7,start=1700000000):
 initial={62:[field(1,PARENT+field(5,'DIFF02'))+field(2,progress)]}
 event={1:[field(1,'event')+field(12,2)+field(10,field(1,'instance')+field(2,start*1000)+field(3,1700001000000)+field(7,PARENT))]}
 profile=dict(serverTime=1700000100,energy=[],roster=[],currencies=[])
 return initial,event,profile
class EventTest(unittest.TestCase):
 def test_run_refreshes_events_and_picks_up_a_newly_unlocked_event(self):
  class Session:
   def __init__(self):self._initial,self.event,self.profile=fixture();self.scans=0;self.sims=0
   def account(self):return self.profile
   def rpc(self,service,method,payload=b''):
    if method=='GetEvents':
     self.scans+=1
     extra=field(1,'new-event')+field(12,2)+field(10,field(1,'instance')+field(2,1700000000000)+field(3,1700001000000)+field(7,PARENT))
     return {1:self.event[1]+([extra] if self.scans>1 else [])}
    self.sims+=1;return {2:[field(1,field(1,field(1,1)+field(2,50)))]}
  session=Session();_,result,_=events.run_events(session)
  self.assertEqual(session.sims,2);self.assertEqual(session.scans,3);self.assertEqual(len(result['results']),2)
 def test_runner_uses_all_remaining_attempts_from_fresh_server_counters(self):
  class Session:
   def __init__(self):self._initial,self.event,self.profile=fixture();self.sims=0
   def account(self):return self.profile
   def rpc(self,service,method,payload=b''):
    if method=='GetEvents':return self.event
    self.sims+=1
    self._initial[33]=[field(1,'PVE:EVENTS:CHALLENGES:NORMAL_DIFF:CREDIT')+field(2,self.sims)+field(4,1700001000000)]
    return {2:[field(1,field(1,field(1,1)+field(2,50)))]}
  session=Session();_,result,_=events.run_events(session)
  self.assertEqual(session.sims,3);self.assertEqual(len(result['results']),3)
  self.assertEqual(result['rewards'][0]['quantity'],150)
  self.assertEqual(result['preview']['eligible'],0)
 def test_daily_cap_is_shared_by_tiers_and_expires(self):
  initial,event,profile=fixture()
  initial[33]=[field(1,'PVE:EVENTS:CHALLENGES:NORMAL_DIFF:CREDIT')+field(2,3)+field(4,1700001000000)+field(5,1)]
  row=events.event_plan(initial,event,profile)[0]
  self.assertNotIn('identifier',row);self.assertEqual(row['attemptsUsed'],3)
  self.assertEqual(row['resetAt'],1700001000)
  profile['serverTime']=1700001001
  # Keep the event active beyond the cap reset.
  initial,event,profile2=fixture();initial[33]=[field(1,'PVE:EVENTS:CHALLENGES:NORMAL_DIFF:CREDIT')+field(2,3)+field(4,1699999999000)]
  self.assertIn('identifier',events.event_plan(initial,event,profile2)[0])
 def test_partially_used_daily_cap_still_allows_entry(self):
  initial,event,profile=fixture();initial[33]=[field(1,'PVE:EVENTS:CHALLENGES:NORMAL_DIFF:CREDIT')+field(2,2)+field(4,1700001000000)]
  self.assertIn('identifier',events.event_plan(initial,event,profile)[0])
 def test_win_finish_matches_verified_native_sequence_contract(self):
  from battles import win_payload
  from protocol import decode,first
  data=field(1,123)+field(10,0)+field(4,field(3,'1'))+field(4,field(3,'3'))
  request=decode(win_payload(data));state=decode(first(request,2));minimal=decode(first(state,4))
  self.assertEqual(first(state,3),2);self.assertEqual(first(minimal,10),3);self.assertEqual(first(minimal,1),123)
  self.assertEqual(first(request,11),5);self.assertNotIn(4,minimal)
 def test_explicit_win_uses_start_finish_and_checks_server_progress(self):
  class Session:
   def __init__(self):
    self._initial,self.event,self.profile=fixture(progress=3);self.calls=[]
    self.event={1:[field(1,'event')+field(12,2)+field(14,7)+field(10,field(1,'instance')+field(2,1700000000000)+field(3,1700001000000)+field(7,PARENT))]}
   def account(self):return self.profile
   def rpc(self,service,method,payload=b''):
    from protocol import decode,first
    self.calls.append(method)
    if method=='GetEvents':return self.event
    if method=='BattleStart':return {1:[field(1,123)+field(10,0)]}
    if method=='BattleFinish':
     self.assertOutcome=first(decode(payload),3);self._initial[62]=[field(1,PARENT+field(5,'DIFF02'))+field(2,4)];return {}
    raise AssertionError(method)
  session=Session();_,result,_=events.run_events(session)
  self.assertEqual(session.assertOutcome,1);self.assertEqual(session.calls,['GetEvents','BattleStart','BattleFinish','GetEvents']);self.assertEqual(result['results'][0]['status'],'completed')
 def test_only_active_three_star_events_are_selected(self):
  initial,event,profile=fixture();self.assertIn('identifier',events.event_plan(initial,event,profile)[0])
  initial,event,profile=fixture(progress=6);self.assertNotIn('identifier',events.event_plan(initial,event,profile)[0])
  initial,event,profile=fixture(start=1700000200);self.assertEqual(events.event_plan(initial,event,profile),[])
 def test_event_reward_receipt_verifies_simulation_and_is_not_repeated(self):
  class Session:
   def __init__(self):self._initial,self.event,self.profile=fixture();self.sims=0
   def account(self):return self.profile
   def rpc(self,service,method,payload=b''):
    if method=='GetEvents':return self.event
    self.sims+=1
    return {2:[field(1,field(1,field(1,1)+field(2,50)))]}
  session=Session();_,result,_=events.run_events(session)
  self.assertEqual(session.sims,1);self.assertEqual(result['results'][0]['status'],'completed');self.assertEqual(result['rewards'][0]['quantity'],50)
if __name__=='__main__':unittest.main()
