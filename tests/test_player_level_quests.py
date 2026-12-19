import sys,unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first
import questlevels,campaigns,questcomplete

QUEST='Main_Reach_Level_6';TASK=QUEST+'_1'
IDENTIFIER=field(1,'C01L')+field(2,'M01')+field(3,'N01')+field(4,4)+field(5,'Mi01')

class Session:
 def __init__(self,energy=100,advance=True,counter=True,receipt=True,crystal_debit=0,tickets=1000,level_bonus=50):
  self.level=4;self.xp=114;self.energy=energy;self.calls=[];self.advance=advance;self.counter=counter;self.receipt=receipt;self.crystals=75;self.crystal_debit=crystal_debit;self.tickets=tickets;self.level_bonus=level_bonus;self.snapshot()
 def snapshot(self):
  current=self.level if self.counter else 4
  self._initial={62:[field(1,IDENTIFIER)+field(2,7)],21:[field(1,QUEST)+field(2,int(current>=6))+field(3,1),field(1,TASK)+field(2,current)+field(3,6)]}
 def account(self):return dict(level=self.level,xp=self.xp,serverTime=1,allyCode='fixture',roster=[],currencies=[dict(type=2,quantity=self.crystals),dict(type=15,quantity=self.tickets)],energy=[dict(type=1,current=self.energy)])
 def rpc(self,service,method,payload):
  if (service,method)!=('BattleRpc','RedeemGrindTicketsMulti'):raise AssertionError('Only owned-energy native SIMs are permitted')
  request=decode(first(decode(payload),1));count=first(request,2)
  if first(request,1)!=IDENTIFIER:raise AssertionError('Uncleared or different mission')
  if count>self.tickets:raise AssertionError('SIM request exceeds the owned ticket balance')
  self.calls.append(count);old_level=self.level;self.energy-=6*count;self.crystals-=self.crystal_debit;self.tickets-=count
  if self.advance:self.xp+=6*count
  # Native player-level-1 XP table: level 5 at 115, level 6 at 160.
  self.level=6 if self.xp>=160 else 5 if self.xp>=115 else 4
  bonus=self.level_bonus if self.level>old_level else 0;self.energy+=bonus;self.snapshot()
  return {2:[field(1,field(15,field(1,1)+field(2,bonus)))]} if bonus and self.receipt else {2:[]}

class RefillSession(Session):
 def __init__(self,refill_debit=50,refill_gain=120,**kwargs):
  super().__init__(**kwargs);self.refill_debit=refill_debit;self.refill_gain=refill_gain;self.refill_calls=[]
 def rpc(self,service,method,payload):
  if (service,method)==('StoreRpc','RefreshEnergy'):
   self.refill_calls.append(first(decode(payload),1));self.crystals-=self.refill_debit;self.energy+=self.refill_gain;return {}
  return super().rpc(service,method,payload)

class PlayerLevelQuestTests(unittest.TestCase):
 def test_stops_at_native_quest_target_and_accounts_for_receipted_levelup_energy(self):
  session=Session();profile,result=questlevels.run(session,{},lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(session.calls,[16])
  self.assertEqual((profile['level'],profile['xp'],profile['energy'][0]['current']),(6,210,54))
  self.assertEqual(result['results'][-1]['status'],'progress verified');self.assertEqual(result['results'][-1]['current'],6)
  self.assertEqual(result['crystalsSpent'],0)
 def test_galactic_war_unlock_wording_uses_actual_player_level_and_saved_counter(self):
  session=Session()
  original=questlevels.objectives.overview
  def overview(*args,**kwargs):
   rows=original(*args,**kwargs)
   for q in rows:
    if q['id']==QUEST:
     for task in q.get('tasks',[]):
      if task['id']==TASK:task['description']='Reach level 6 to unlock Galactic War'
   return rows
  with patch.object(questlevels.objectives,'overview',side_effect=overview):
   profile,result=questlevels.run(session,dict(crystalLimit=0),lambda _:None)
  self.assertEqual(profile['level'],6);self.assertIsNone(result['error'],result)
  self.assertEqual(result['results'][-1]['status'],'progress verified')
  self.assertEqual(result['results'][-1]['activity'],'Reach level 6 to unlock Galactic War')
 def test_plain_player_level_wording_is_supported_but_unit_level_and_other_actions_are_not(self):
  for description in ('Reach level 40','Reach Player Level 40','Reach level 40 to unlock Galactic War'):
   self.assertEqual(int(questlevels.LEVEL.fullmatch(description)[1]),40)
  for description in ('Reach level 40 with Cal Kestis','Train a character to Level 40','Upgrade an ability to level 4','Win 40 battles'):
   self.assertIsNone(questlevels.LEVEL.fullmatch(description))
 def test_no_energy_is_a_visible_block_without_a_request_or_refill(self):
  session=Session(energy=1);_,result=questlevels.run(session,{},lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(session.calls,[]);self.assertEqual(result['results'][-1]['status'],'blocked')
 def test_no_xp_progress_stops_after_one_sim(self):
  session=Session(advance=False);_,result=questlevels.run(session,{},lambda _:None)
  self.assertEqual(session.calls,[16]);self.assertIn('XP did not advance',result['error'])
 def test_level_target_without_saved_quest_counter_is_not_completion(self):
  session=Session(counter=False);_,result=questlevels.run(session,{},lambda _:None)
  self.assertEqual(session.level,6);self.assertIn('quest counter could not be confirmed',result['error'])
  self.assertEqual(result['results'][-1]['status'],'unverified')
 def test_unreceipted_energy_increase_is_not_assumed_to_be_a_free_levelup_reward(self):
  session=Session(receipt=False);_,result=questlevels.run(session,{},lambda _:None)
  self.assertEqual(session.calls,[16]);self.assertIn('energy use did not match',result['error'])
 def test_unexpected_crystal_debit_stops_and_is_reported(self):
  session=Session(crystal_debit=1);_,result=questlevels.run(session,{},lambda _:None)
  self.assertEqual(session.calls,[16]);self.assertEqual(result['crystalsSpent'],1);self.assertIn('crystals unexpectedly',result['error'])
 def test_sim_limit_preserves_partial_xp_and_does_not_claim_completion(self):
  session=Session();_,result=questlevels.run(session,dict(maxSims=2),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual((session.level,len(session.calls)),(5,1));self.assertEqual(session.calls,[2]);self.assertEqual(result['results'][-1]['status'],'in progress')
 def test_unit_training_is_not_misclassified_as_player_leveling(self):
  self.assertIsNone(questlevels.LEVEL.fullmatch('Train a character to Level 50 to qualify them for Mods'))
 def test_batch_is_capped_to_owned_sim_tickets_instead_of_server_code_40(self):
  session=Session(tickets=3,level_bonus=0)
  _,result=campaigns.level_player(session,session.account(),dict(maxSims=20,targetLevel=6),lambda _:None)
  self.assertEqual(session.calls,[3]);self.assertIsNone(result['error']);self.assertEqual(result['sims'],3)
  self.assertIn('No SIM tickets',result['reason'])
 def test_no_tickets_does_not_buy_unusable_energy(self):
  session=RefillSession(energy=0,tickets=0)
  with patch.object(campaigns,'refill_quote',return_value=dict(price=50)):
   _,result=questlevels.run(session,dict(crystalLimit=300),lambda _:None)
  self.assertEqual(session.refill_calls,[]);self.assertEqual(session.calls,[]);self.assertEqual(result['crystalsSpent'],0)
 def test_zero_or_insufficient_limit_never_buys_a_refill(self):
  for budget in (0,49):
   session=RefillSession(energy=0)
   with self.subTest(budget=budget),patch.object(campaigns,'refill_quote',return_value=dict(price=50)):
    _,result=questlevels.run(session,dict(crystalLimit=budget),lambda _:None)
   self.assertEqual(session.refill_calls,[]);self.assertEqual(result['crystalsSpent'],0)
 def test_verified_refill_reaches_nearest_quest_level_within_cap(self):
  session=RefillSession(energy=0)
  with patch.object(campaigns,'refill_quote',return_value=dict(price=50)):
   profile,result=questlevels.run(session,dict(crystalLimit=50),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(session.refill_calls,[1]);self.assertEqual(session.calls,[20])
  self.assertEqual(result['crystalsSpent'],50);self.assertEqual(profile['level'],6);self.assertEqual(profile['energy'][0]['current'],50)
  self.assertEqual(result['results'][-1]['status'],'progress verified')
 def test_does_not_refill_until_owned_energy_has_been_used(self):
  session=RefillSession(energy=6,level_bonus=0)
  with patch.object(campaigns,'refill_quote',return_value=dict(price=50)):
   _,result=campaigns.level_player(session,session.account(),dict(maxSims=1,targetLevel=6,crystalLimit=50),lambda _:None)
  self.assertEqual(session.calls,[1]);self.assertEqual(session.refill_calls,[]);self.assertEqual(result['crystalsSpent'],0)
 def test_one_budget_is_not_reset_for_each_refill(self):
  session=RefillSession(energy=0,level_bonus=0,refill_gain=6);session.crystals=1000
  with patch.object(campaigns,'refill_quote',return_value=dict(price=50)):
   _,result=questlevels.run(session,dict(crystalLimit=100),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(session.refill_calls,[1,1]);self.assertEqual(session.calls,[1,1])
  self.assertEqual(result['crystalsSpent'],100);self.assertIn('remaining crystal limit',result['reason'])
 def test_refill_cost_or_energy_mismatch_stops_without_a_sim_or_retry(self):
  for settings in (dict(refill_debit=51),dict(refill_gain=0)):
   session=RefillSession(energy=0,**settings)
   with self.subTest(settings=settings),patch.object(campaigns,'refill_quote',return_value=dict(price=50)):
    _,result=questlevels.run(session,dict(crystalLimit=50),lambda _:None)
   self.assertEqual(session.refill_calls,[1]);self.assertEqual(session.calls,[]);self.assertIn('did not match',result['error'])
   self.assertEqual(result['crystalsSpent'],settings.get('refill_debit',50))
 def test_refill_error_is_not_retried(self):
  session=RefillSession(energy=0)
  with patch.object(campaigns,'refill_quote',return_value=dict(price=50)),patch.object(session,'rpc',side_effect=TimeoutError) as request:
   _,result=questlevels.run(session,dict(crystalLimit=50),lambda _:None)
  self.assertEqual(request.call_count,1);self.assertIn('could not be confirmed',result['error'])
 def test_invalid_crystal_allowances_are_rejected(self):
  for budget in (-1,True,1.5,100001):
   with self.subTest(budget=budget),self.assertRaises(ValueError):questlevels.run(Session(),dict(crystalLimit=budget),lambda _:None)
 def test_complete_all_runs_level_target_with_farming_and_upgrades_disabled(self):
  session=Session();empty=lambda *a,**k:(session.account(),dict(results=[]))
  with ExitStack() as stack:
   for module,name in ((questcomplete.objectives,'run'),(questcomplete.questcombat,'run'),(questcomplete.questmissions,'run'),(questcomplete.smart,'run')):stack.enter_context(patch.object(module,name,side_effect=empty))
   for module,name in ((questcomplete.objective_resources,'farm'),(questcomplete.shop,'buy'),(questcomplete.upgrades,'run')):stack.enter_context(patch.object(module,name,side_effect=AssertionError('Optional preparation is disabled')))
   _,result=questcomplete.run(session,dict(prioritizeQuests=True,autoUpgrades=False,autoFarming=False,autoResources=False,maxPasses=1),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(session.level,6);self.assertEqual(session.calls,[16])
  self.assertEqual(result['details']['Pass 1: player-level quest requirements']['results'][-1]['status'],'progress verified')
 def test_complete_all_shares_remaining_budget_between_leveling_and_later_steps(self):
  session=RefillSession(energy=0);session.crystals=125;claimed=False;later_limits=[]
  empty=lambda *a,**k:(session.account(),dict(results=[]))
  def claim(*args,**kwargs):
   nonlocal claimed
   if not claimed:session.crystals-=50;claimed=True
   return session.account(),dict(results=[])
  def mission(s,payload,*args,**kwargs):
   later_limits.append(payload['crystalLimit']);return empty()
  with ExitStack() as stack:
   stack.enter_context(patch.object(questcomplete.objectives,'run',side_effect=claim))
   stack.enter_context(patch.object(questcomplete.questmissions,'run',side_effect=mission))
   for module,name in ((questcomplete.questcombat,'run'),(questcomplete.smart,'run')):stack.enter_context(patch.object(module,name,side_effect=empty))
   stack.enter_context(patch.object(campaigns,'refill_quote',return_value=dict(price=50)))
   _,result=questcomplete.run(session,dict(crystalLimit=100,prioritizeQuests=True,autoUpgrades=False,autoFarming=False,autoResources=False,maxPasses=1),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(result['crystalsSpent'],100);self.assertEqual(session.refill_calls,[1]);self.assertEqual(later_limits,[0])

if __name__=='__main__':unittest.main()
