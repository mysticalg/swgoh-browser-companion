"""Scheduling fixtures; these do not establish authentic battle execution."""
import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field
import campaigns,smart,questcomplete

IDENT=field(1,'C01L')+field(2,'M01')+field(3,'N01')+field(4,4)+field(5,'Mi01')
KEY='C01L:M01:N01:4:Mi01'

class Session:
 def __init__(self,level=85,stars=7):
  self.profile=dict(level=level,xp=100,allyCode='fixture',serverTime=1,roster=[],dailies=[],currencies=[dict(type=2,quantity=1000)],energy=[dict(type=1,current=100)])
  self._initial={62:[field(1,IDENT)+field(2,stars)]}
 def account(self):return copy.deepcopy(self.profile)
 def rpc(self,*args):raise AssertionError('This scheduling check must not send a game request')

class CampaignPriorityTests(unittest.TestCase):
 def test_quest_level_unlocks_resume_campaigns_before_farming_with_remaining_limits(self):
  s=Session(level=29);order=[];budgets=[];limits=[]
  def clear(session,payload,*args):
   order.append('campaign');budgets.append(payload['crystalLimit']);limits.append((payload['maxBattles'],payload['maxSims']))
   session.profile['currencies'][0]['quantity']-=50
   return session.account(),dict(results=[],battlesStarted=2,sims=min(3,payload['maxSims']),crystalsSpent=50)
  def quest(session,*args,**kwargs):
   order.append('quests');session.profile['level']=30;return session.account(),dict(results=[])
  def farm(session,payload,*args):
   order.append('farm');self.assertEqual(payload['crystalLimit'],200);return session.account(),dict(results=[])
  with ExitStack() as stack:
   stack.enter_context(patch.object(smart.campaigns,'priority_run',side_effect=clear))
   stack.enter_context(patch.object(smart.questcombat,'run',side_effect=lambda session,*a,**k:(session.account(),dict(results=[]))))
   stack.enter_context(patch.object(questcomplete,'run',side_effect=quest))
   stack.enter_context(patch.object(smart.free_rewards,'claim_all_free',side_effect=lambda session:(session.account(),dict(results=[]))))
   stack.enter_context(patch.object(smart.farming,'run',side_effect=farm))
   _,r=smart.run(s,dict(steps=['campaigns','quests','farming'],farmNode='fixture',autoResources=False,autoFarming=True,autoEnergyRefills=True,prioritizeQuests=True,crystalLimit=300),lambda _:None)
  self.assertIsNone(r['error'],r);self.assertEqual(order,['campaign','quests','campaign','farm'])
  self.assertEqual(budgets,[300,250]);self.assertEqual(limits,[(1000,0),(998,1000)])
  self.assertEqual(r['crystalsSpent'],100)
 def test_a_declined_node_stays_excluded_after_level_up_without_stopping_other_work(self):
  s=Session(level=29);exclusions=[];level_calls=[]
  def clear(session,payload,progress,excluded=None):
   exclusions.append(set(excluded or ()))
   return session.account(),dict(results=[dict(activity=KEY,status='server-declined')] if len(exclusions)==1 else [])
  def level(session,profile,payload,progress,**kwargs):
   level_calls.append(payload['targetLevel'])
   if len(level_calls)==1:session.profile['level']+=1
   return session.account(),dict(results=[],sims=1 if len(level_calls)==1 else 0,reason='No energy')
  with patch.object(campaigns,'run',side_effect=clear),patch.object(campaigns,'level_player',side_effect=level):
   _,r=campaigns.priority_run(s,{},lambda _:None)
  self.assertEqual(exclusions,[set(),{KEY}]);self.assertEqual(level_calls,[30,31]);self.assertIsNone(r['error'])
 def test_the_actual_clear_selector_does_not_retry_an_excluded_node(self):
  s=Session(stars=3)
  with patch.object(campaigns,'event_squad',return_value=b'team'),patch.object(campaigns,'enter_and_report_win') as battle:
   _,r=campaigns.run(s,{},lambda _:None,excluded={KEY})
  battle.assert_not_called();self.assertEqual(r['battlesStarted'],0);self.assertIn('declined',r['remaining'][0]['reason'])
 def test_star_totals_count_saved_missions_once_and_ignore_parent_ratings(self):
  s=Session();s._initial[62]+=[field(1,IDENT)+field(2,7),field(1,field(1,'C01H'))+field(2,7)]
  totals=campaigns.star_totals(s._initial)
  light=next(r for r in totals if r['campaign']=='C01L' and r['difficulty']==4)
  cantina=next(r for r in totals if r['campaign']=='C01H')
  self.assertEqual(light['threeStars'],1);self.assertEqual(cantina['threeStars'],0);self.assertEqual(cantina['total'],63)
 def test_locked_native_parent_is_respected_and_other_accounts_and_modes_are_unaffected(self):
  for state in (1,2,3):
   s=Session(stars=3);s._initial[62].append(field(1,field(1,'C01L')+field(2,'M01'))+field(2,state))
   with self.subTest(state=state),patch.object(campaigns,'event_squad',return_value=b'team'):
    row=campaigns.options(s,s.account())[0]
   self.assertEqual(bool(row['reason']),state<3)
  s=Session(stars=3);s._initial[62].append(field(1,field(1,'C01D'))+field(2,2))
  with patch.object(campaigns,'event_squad',return_value=b'team'):self.assertIsNone(campaigns.options(s,s.account())[0]['reason'])

 def test_native_three_star_node_is_excluded_from_battles_and_eligible_for_sims(self):
  s=Session()
  with patch.object(campaigns,'enter_and_report_win',side_effect=AssertionError('Already cleared')):
   _,result=campaigns.priority_run(s,dict(crystalLimit=300),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(result['battlesStarted'],0);self.assertEqual(result['sims'],0)
  self.assertEqual(campaigns.options(s,s.account()),[])
  self.assertIn(KEY,[r['id'] for r in campaigns.level_mission_options(s._initial,s.account())])

 def test_star_ratings_are_account_specific_and_uncleared_nodes_cannot_be_simmed(self):
  cleared=Session(stars=7);unfinished=Session(stars=6)
  with patch.object(campaigns,'event_squad',return_value=b'team'):
   self.assertEqual(campaigns.options(cleared,cleared.account()),[])
   self.assertEqual([r['id'] for r in campaigns.options(unfinished,unfinished.account())],[KEY])
  self.assertEqual(campaigns.level_mission_options(unfinished._initial,unfinished.account()),[])

 def test_level_up_returns_to_clears_with_one_shared_spend_and_sim_limit(self):
  s=Session(level=29);calls=[]
  def clear(session,payload,progress,**kwargs):
   calls.append(('clear',session.profile['level'],payload['crystalLimit'],payload['maxBattles']))
   session.profile['currencies'][0]['quantity']-=50
   return session.account(),dict(results=[],crystalsSpent=50,battlesStarted=1,remaining=[])
  def level(session,profile,payload,progress,**kwargs):
   calls.append(('sim',payload['targetLevel'],payload['crystalLimit'],payload['maxSims']))
   session.profile['currencies'][0]['quantity']-=50;session.profile['level']+=1
   return session.account(),dict(results=[],crystalsSpent=50,sims=2)
  with patch.object(campaigns,'run',side_effect=clear),patch.object(campaigns,'level_player',side_effect=level):
   _,r=campaigns.priority_run(s,dict(crystalLimit=150,maxSims=2,maxBattles=10),lambda _:None)
  self.assertEqual(calls,[('clear',29,150,10),('sim',30,100,2),('clear',30,50,9)])
  self.assertEqual((r['crystalsSpent'],r['sims'],r['battlesStarted']),(150,2,2));self.assertIsNone(r['error'])

 def test_no_level_progress_or_declined_entry_does_not_spin(self):
  for declined in (False,True):
   s=Session(level=29);rows=[dict(status='server-declined')] if declined else []
   with self.subTest(declined=declined),patch.object(campaigns,'run',return_value=(s.account(),dict(results=rows))) as clear,patch.object(campaigns,'level_player',return_value=(s.account(),dict(results=[],sims=1,reason='Energy exhausted'))) as level:
    _,r=campaigns.priority_run(s,{},lambda _:None)
   clear.assert_called_once();self.assertEqual(level.call_count,1)
   self.assertIn('Energy exhausted',r['reason']);self.assertIsNone(r['error'])

 def test_unverified_clear_stops_before_sim_spending(self):
  s=Session(level=29)
  with patch.object(campaigns,'run',return_value=(s.account(),dict(results=[dict(status='unverified')]))) as clear,patch.object(campaigns,'level_player') as level:
   _,r=campaigns.priority_run(s,dict(crystalLimit=300),lambda _:None)
  level.assert_not_called();self.assertIn('could not be confirmed',r['error'])

 def test_campaign_limit_stops_before_xp_sims(self):
  s=Session(level=29)
  with patch.object(campaigns,'run',return_value=(s.account(),dict(results=[],battlesStarted=1))),patch.object(campaigns,'level_player') as level:
   _,r=campaigns.priority_run(s,dict(maxBattles=1),lambda _:None)
  level.assert_not_called();self.assertEqual(r['battlesStarted'],1);self.assertIn('limit',r['reason'])

 def test_smart_campaigns_then_quests_then_farming_with_remaining_budget(self):
  s=Session();order=[];value=lambda:(s.account(),dict(results=[]))
  def clear(session,payload,*args):
   order.append('campaigns');self.assertEqual(payload['crystalLimit'],300)
   s.profile['currencies'][0]['quantity']-=50
   return s.account(),dict(results=[],crystalsSpent=50,battlesStarted=1)
  def quest(*args,**kwargs):order.append('quests');return value()
  def farm(session,payload,*args):
   order.append('farming');self.assertEqual(payload['crystalLimit'],250);return value()
  with ExitStack() as stack:
   stack.enter_context(patch.object(smart.campaigns,'priority_run',side_effect=clear))
   stack.enter_context(patch.object(smart.questcombat,'run',side_effect=quest))
   stack.enter_context(patch.object(questcomplete,'run',side_effect=lambda *a,**k:value()))
   stack.enter_context(patch.object(smart.free_rewards,'claim_all_free',side_effect=lambda *a:value()))
   stack.enter_context(patch.object(smart.farming,'run',side_effect=farm))
   stack.enter_context(patch.object(smart.objectives,'overview',return_value=[]))
   _,r=smart.run(s,dict(steps=['campaigns','quests','farming'],farmNode='fixture',autoFarming=True,autoResources=False,autoEnergyRefills=True,crystalLimit=300),lambda _:None)
  self.assertEqual(order,['campaigns','quests','farming']);self.assertIsNone(r['error'],r)
  self.assertEqual(r['crystalsSpent'],50)
  self.assertIn('Campaign unlock reward pickup',r['details'])

 def test_completed_campaign_scan_does_not_add_another_free_reward_request(self):
  s=Session()
  with patch.object(smart.free_rewards,'claim_all_free',return_value=(s.account(),dict(results=[]))) as rewards:
   _,r=smart.run(s,dict(steps=['campaigns','free'],autoResources=False),lambda _:None)
  rewards.assert_called_once();self.assertNotIn('Campaign unlock reward pickup',r['details']);self.assertIsNone(r['error'])

if __name__=='__main__':unittest.main()
