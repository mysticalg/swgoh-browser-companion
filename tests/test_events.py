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
 def test_marquee_single_battle_wording_replays_until_counter_is_complete(self):
  import objectives
  parent=field(1,'EVENTS')+field(2,'MARQUEE')+field(3,'TEST')+field(4,4)
  ident=parent+field(5,'TIER01');key='EVENTS:MARQUEE:TEST:4:TIER01'
  mission=dict(campaign='EVENTS',map='MARQUEE',node='TEST',difficulty=4,mission='TIER01',nameKey='',conditionalCost=False,grind=False,cost=[])
  class Session:
   value=0;starts=0
   _initial={62:[field(1,ident)+field(2,7)]}
   def account(self):return dict(serverTime=1700000100,energy=[],currencies=[],roster=[])
   def rpc(self,service,method,payload=b''):
    if method=='GetEvents':return {1:[field(1,'marquee')+field(12,2)+field(10,field(1,'instance')+field(2,1700000000000)+field(3,1700001000000)+field(7,parent))]}
    if method=='BattleStart':self.starts+=1;return {1:[field(1,1)+field(10,1)]}
    if method=='BattleFinish':self.value+=1;return {}
    raise AssertionError(method)
  session=Session()
  def overview(*a,**k):return [dict(id='quest',description='Win a Marquee battle',current=session.value,target=3,claimed=False)]
  with patch.object(events,'MISSIONS',{key:mission}),patch.object(events,'entry_limit',return_value=None),patch.object(events,'attempt_usage',return_value=None),patch.object(events,'event_squad',return_value=b''),patch.object(objectives,'overview',side_effect=overview),patch.object(events,'claim_all_free',return_value=(session.account(),{})):
   _,result,_=events.run_events(session,max_battles=10)
  self.assertEqual(session.starts,3)
  self.assertEqual([r['questProgress'][0]['current'] for r in result['results']],[1,2,3])
  self.assertTrue(all(r['status']=='completed' for r in result['results']))

 def test_marquee_shard_claim_gate_does_not_block_battle_progress(self):
  import objectives
  row=dict(id='q',description='Complete 5 Marquee battles',current=2,target=5,claimed=False,claimBlocked='Requires 180 shards')
  with patch.object(objectives,'overview',return_value=[row]):
   self.assertIn('q',events.marquee_quests({},dict(serverTime=1)))
  with patch.object(objectives,'overview',return_value=[dict(row,passGated=True)]):
   self.assertFalse(events.marquee_quests({},dict(serverTime=1)))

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
 def battle_session(self,saved_progress=7,rewards=False):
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
     self.assertOutcome=first(decode(payload),3);self.requestedRating=first(decode(payload),11)
     self._initial[62]=[field(1,PARENT+field(5,'DIFF02'))+field(2,saved_progress)]
     self._initial[33]=[field(1,'PVE:EVENTS:CHALLENGES:NORMAL_DIFF:CREDIT')+field(2,1)+field(4,1700001000000)]
     return {1:[field(1,field(1,field(1,1)+field(2,50)))]} if rewards else {}
    raise AssertionError(method)
  return Session()
 def test_explicit_win_targets_three_stars_and_checks_server_progress(self):
  session=self.battle_session();_,result,_=events.run_events(session,max_battles=1)
  self.assertEqual(session.assertOutcome,1);self.assertEqual(session.requestedRating,7)
  self.assertEqual(session.calls,['GetEvents','BattleStart','BattleFinish','GetEvents'])
  row=result['results'][0]
  self.assertEqual(row['status'],'completed');self.assertTrue(row['threeStarComplete']);self.assertEqual(row['stars'],3)
 def test_default_journey_first_clear_uses_saved_server_rating(self):
  import journeys
  session=self.battle_session()
  key='EVENTS:CHALLENGES:CREDIT:4:DIFF02'
  with patch.object(journeys,'TIERS',{key}):
   _,result,_=events.run_events(session,max_battles=1)
  self.assertEqual(session.calls.count('BattleStart'),1)
  self.assertEqual(result['results'][0]['status'],'completed')
  self.assertEqual(result['results'][0]['serverProgress'],7)
  self.assertIn('native turn mechanics unverified',result['results'][0]['mechanicsEvidence'])
 def test_reward_receipt_with_one_star_is_partial_and_does_not_repeat(self):
  session=self.battle_session(saved_progress=5,rewards=True);_,result,_=events.run_events(session)
  row=result['results'][0]
  self.assertEqual(row['status'],'partial');self.assertTrue(row['rewardsVerified'])
  self.assertFalse(row['threeStarComplete']);self.assertFalse(row['simReady']);self.assertEqual(row['targetStars'],3)
  self.assertIn('1/3 stars',row['reason']);self.assertEqual(session.calls.count('BattleStart'),1)
 def test_two_star_server_result_is_not_complete(self):
  session=self.battle_session(saved_progress=6);_,result,_=events.run_events(session)
  row=result['results'][0]
  self.assertEqual(row['status'],'partial');self.assertEqual(row['stars'],2)
  self.assertFalse(row['threeStarComplete']);self.assertEqual(session.calls.count('BattleStart'),1)
 def test_planner_prioritizes_two_star_tier_before_already_three_star_tier(self):
  initial,event,profile=fixture(progress=6)
  initial[62].append(field(1,PARENT+field(5,'DIFF03'))+field(2,7))
  with patch.object(events,'event_squad',return_value=b''):
   row=events.event_plan(initial,event,profile)[0]
  self.assertEqual(row['progress'],6);self.assertEqual(row['mode'],'win')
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
