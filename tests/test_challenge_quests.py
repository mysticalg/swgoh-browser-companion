import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import challenge_quests,objectives,events,activities
from protocol import field,decode,first,text

PARENT=field(1,'EVENTS')+field(2,'CHALLENGES')+field(3,'XP')+field(4,4)
FIVE=PARENT+field(5,'DIFF05');SIX=PARENT+field(5,'DIFF06')
def quest(current=0,link='TRIALS?event_id=challenge_XP',**extra):
 return dict(id='training',description='Win 2 Tier V Training Droid challenges',current=current,target=2,claimed=False,link=link,**extra)
def fixture():
 initial={62:[field(1,identifier)+field(2,7) for identifier in (FIVE,SIX)]}
 event={1:[field(1,'challenge_XP')+field(12,2)+field(10,field(1,'instance')+field(2,1700000000000)+field(3,1700001000000)+field(7,PARENT))]}
 return initial,event,dict(serverTime=1700000100,energy=[],roster=[],currencies=[dict(type=15,quantity=50)])

class ChallengeQuestTests(unittest.TestCase):
 def test_exact_native_tier_and_event_link_are_required(self):
  for link,expected in (('TRIALS?event_id=challenge_XP',1),('EVENTS?event_id=challenge_XP',1),('EVENTS?event_id=challenge_CREDIT',0),('https://example.com/TRIALS?event_id=challenge_XP',0)):
   with self.subTest(link=link),patch.object(objectives,'overview',return_value=[quest(link=link)]):
    rows=challenge_quests.targets({},1)
    self.assertEqual(len(rows),expected)
    if rows:self.assertEqual(rows[0]['missionKey'],'EVENTS:CHALLENGES:XP:4:DIFF05')
 def test_completed_and_pass_gated_quests_do_not_consume_attempts(self):
  with patch.object(objectives,'overview',return_value=[quest(2),quest(passGated=True)]):
   self.assertFalse(challenge_quests.targets({},1))
   self.assertEqual(len(challenge_quests.targets({},1,include_complete=True)),1)
 def test_planners_prefer_required_tier_five_over_cleared_tier_six(self):
  initial,event,profile=fixture()
  with patch.object(objectives,'overview',return_value=[quest()]):
   self.assertEqual(events.event_plan(initial,event,profile)[0]['identifier'],FIVE)
   self.assertEqual(activities.challenge_options(initial,event,profile['serverTime'])[0]['identifier'],FIVE)
  with patch.object(objectives,'overview',return_value=[quest(2)]):
   self.assertEqual(events.event_plan(initial,event,profile)[0]['identifier'],SIX)
 def test_daily_challenges_do_not_retry_an_unchanged_quest_tier(self):
  class Session:
   def __init__(self):self._initial,self.event,self.profile=fixture();self.sims=[]
   def account(self):return self.profile
   def rpc(self,service,method,payload=b''):
    if method=='GetEvents':return self.event
    assert method=='RedeemGrindTicketsMulti',method
    self.sims.append(first(decode(first(decode(payload),1)),1));return {}
  session=Session()
  def remaining(profile,fragment):return max(0,2-len(session.sims)) if fragment=='complete_challenge_battle' else 0
  with patch.object(objectives,'overview',return_value=[quest()]),patch.object(activities,'remaining',side_effect=remaining):
   _,rows=activities.run_challenge_dailies(session)
  self.assertEqual(session.sims,[FIVE,SIX])
  self.assertEqual(sum(row['status']=='no quest progress' for row in rows),1)
 def test_server_simulation_repeats_only_after_saved_exact_tier_counter_advance(self):
  class Session:
   def __init__(self,advance):self._initial,self.event,self.profile=fixture();self.current=0;self.sims=[];self.advance=advance;self.scans=0
   def account(self):return self.profile
   def rpc(self,service,method,payload=b''):
    if method=='GetEvents':self.scans+=1;return self.event
    assert method=='RedeemGrindTicketsMulti',method
    identifier=first(decode(first(decode(payload),1)),1);self.sims.append(identifier)
    if self.advance and identifier==FIVE:self.current+=1
    return {2:[field(1,field(1,field(1,1)+field(2,50)))]}
  for advance in (False,True):
   session=Session(advance)
   with self.subTest(advance=advance),patch.object(objectives,'overview',side_effect=lambda *a,**k:[quest(session.current)]),patch.object(events,'entry_limit',return_value=None),patch.object(events,'attempt_usage',side_effect=lambda *args:len(session.sims)),patch.object(events,'claim_all_free',return_value=(session.profile,{})):
    _,result,_=events.run_events(session,max_battles=2)
   if advance:
    self.assertEqual(session.sims,[FIVE,FIVE]);self.assertEqual(session.current,2)
    self.assertEqual([r['questProgress'][0]['current'] for r in result['results']],[1,2])
   else:
    self.assertEqual(session.sims.count(FIVE),1)
    self.assertIn('did not advance',result['results'][0]['reason'])
class ChallengeFirstClearTests(unittest.TestCase):
 def test_unfinished_required_tier_gets_one_entry_then_native_sim(self):
  class Session:
   def __init__(self):
    self._initial,self.event,self.profile=fixture();self._initial[62][0]=field(1,FIVE)+field(2,3);self.current=0;self.calls=[]
   def account(self):return self.profile
   def rpc(self,service,method,payload=b''):
    self.calls.append(method)
    if method=='GetEvents':return self.event
    if method=='BattleStart':return {1:[field(1,123)+field(10,1)]}
    self.current+=1;self._initial[62][0]=field(1,FIVE)+field(2,7)
    return {(1 if method=='BattleFinish' else 2):[field(1,field(1,field(1,1)+field(2,50)))]}
  session=Session()
  with patch.object(objectives,'overview',side_effect=lambda *a,**k:[quest(session.current)]),patch.object(events,'entry_limit',return_value=None),patch.object(events,'event_squad',return_value=field(4,4)),patch.object(events,'attempt_usage',side_effect=lambda *a:session.current),patch.object(events,'claim_all_free',return_value=(session.profile,{})):
   _,result,_=events.run_events(session,event_filter=lambda row:row['mission']=='DIFF05',max_battles=2)
  self.assertEqual(session.current,2)
  self.assertEqual([r['mode'] for r in result['results']],['win','sim'])
  self.assertEqual(session.calls.count('BattleStart'),1);self.assertEqual(session.calls.count('RedeemGrindTicketsMulti'),1)

class ChallengeAfterDailyTests(unittest.TestCase):
 def run_daily(self,advance=True,open_event=True):
  class Session:
   def __init__(self):self._initial,self.event,self.profile=fixture();self.current=0;self.calls=[];self.sims=[]
   def account(self):return self.profile
   def rpc(self,service,method,payload=b''):
    self.calls.append(method)
    if method=='GetEvents':return self.event if open_event else {}
    assert method=='RedeemGrindTicketsMulti'
    identifier=first(decode(first(decode(payload),1)),1);self.sims.append(identifier)
    if advance:self.current+=1
    return {2:[field(1,field(1,field(1,1)+field(2,50)))]}
  session=Session()
  with patch.object(objectives,'overview',side_effect=lambda *a,**k:[quest(session.current)]),patch.object(activities,'remaining',return_value=0):
   _,rows=activities.run_challenge_dailies(session)
  return session,rows
 def test_finishes_exact_tier_after_daily_already_completed(self):
  session,rows=self.run_daily()
  self.assertEqual(session.sims,[FIVE,FIVE]);self.assertEqual(session.current,2)
  self.assertEqual(session.calls.count('GetEvents'),1)
  self.assertEqual([r['current'] for r in rows if r.get('questId')],[1,2])
  self.assertTrue(all(r['status']!='unverified' for r in rows))
  self.assertEqual(sum(r['rewards'][0]['quantity'] for r in rows if r.get('rewards')),100)
 def test_stalled_exact_counter_does_not_retry_or_sim_unrelated_tier(self):
  session,rows=self.run_daily(advance=False)
  self.assertEqual(session.sims,[FIVE]);self.assertEqual(session.current,0)
  self.assertEqual(sum(r['status']=='no quest progress' for r in rows),1)
 def test_closed_challenge_does_not_issue_sim_or_battle(self):
  session,rows=self.run_daily(open_event=False)
  self.assertEqual(session.calls,['GetEvents']);self.assertEqual(rows,[])

class ChallengeActionTests(unittest.TestCase):
 def test_unknown_spending_options_are_rejected_before_any_work(self):
  with self.assertRaises(ValueError):challenge_quests.run(object(),{'crystalLimit':100},lambda _:None)
 def test_only_required_event_tiers_run_and_rewards_are_combined(self):
  session=type('Session',(),{'_initial':{},'account':lambda self:{'serverTime':1}})();profile=session.account()
  pending=[dict(event='challenge_XP',missionKey='EVENTS:CHALLENGES:XP:4:DIFF05',current=0,target=2)]
  result=dict(results=[dict(status='completed',questProgress=[dict(before=0,current=2)])],rewardReceipts=2,rewards=[dict(category='Currencies',id='1',name='Credits',quantity=50)])
  claims=dict(claimed=1,rewardReceipts=1,rewards=[dict(category='Currencies',id='2',name='Crystals',quantity=5)])
  with patch.object(events,'run_events',return_value=(profile,result,claims)) as run,patch.object(challenge_quests,'targets',side_effect=[pending,[]]):
   _,out=challenge_quests.run(session,{},lambda _:None)
  self.assertEqual(run.call_args.kwargs['max_battles'],2)
  include=run.call_args.kwargs['event_filter']
  self.assertTrue(include(dict(event='challenge_XP',identifier=FIVE)));self.assertFalse(include(dict(event='challenge_XP',identifier=SIX)))
  self.assertEqual(out['claimed'],1);self.assertIsNone(out['error'])
  self.assertEqual(out['rewardReceipts'],3)
  self.assertEqual({r['id']:r['quantity'] for r in out['rewards']},{'1':50,'2':5})
 def test_missing_event_leaves_quests_pending_with_no_claim_asserted(self):
  session=type('Session',(),{'_initial':{},'account':lambda self:{'serverTime':1}})();pending=[dict(event='challenge_XP',missionKey='EVENTS:CHALLENGES:XP:4:DIFF05',current=0,target=2)]
  with patch.object(events,'run_events',return_value=(session.account(),{},{})),patch.object(challenge_quests,'targets',return_value=pending):
   _,out=challenge_quests.run(session,{},lambda _:None)
  self.assertEqual(out['results'],[]);self.assertEqual(out['pending'],pending);self.assertEqual(out['claimed'],0)
  self.assertIn('no battle or SIM was sent',out['unavailable'][0]['reason'])
 def test_no_pending_quest_does_not_fetch_events_or_scan_rewards(self):
  session=type('Session',(),{'_initial':{},'account':lambda self:{'serverTime':1}})()
  with patch.object(events,'run_events') as run,patch.object(challenge_quests,'targets',return_value=[]):
   _,out=challenge_quests.run(session,{},lambda _:None)
  run.assert_not_called();self.assertEqual(out['results'],[])

if __name__=='__main__':unittest.main()
