import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first
import questmissions as quests

QUEST='RETURNING_USER_QUEST_R_CAMPAIGN_5'
TASK=QUEST+'_TASK'
NODE='C01D:M02:N01:4:Mi05'
LINK='CAMPAIGN?element_id=C01D:M02:NORMAL_DIFF:N01:Mi05'
IDENTIFIER=field(1,'C01D')+field(2,'M02')+field(3,'N01')+field(4,4)+field(5,'Mi05')

class Session:
 def __init__(self,advance=True,stars=7,energy=100):
  self.advance=advance;self.current=0;self.energy=energy;self.crystals=300;self.calls=[]
  self._initial={62:[field(1,IDENTIFIER)+field(2,stars)]};self.update_quest()
 def update_quest(self):
  self._initial[21]=[field(1,id)+field(2,self.current)+field(3,1) for id in (QUEST,TASK)]
 def account(self):return dict(serverTime=1,roster=[],currencies=[dict(type=2,quantity=self.crystals)],energy=[dict(type=1,current=self.energy)])
 def rpc(self,service,method,payload):
  self.calls.append((service,method,payload))
  if (service,method)==('StoreRpc','RefreshEnergy'):
   self.energy+=120;self.crystals-=50;return {}
  if (service,method)!=('BattleRpc','RedeemGrindTicketsMulti'):raise AssertionError('Unexpected native call')
  request=decode(first(decode(payload),1))
  if first(request,1)!=IDENTIFIER or first(request,2)!=1:raise AssertionError('SIM must use the exact linked mission once')
  self.energy-=quests.farming.MISSIONS[NODE]['cost'][0]['minQuantity']
  if self.advance:self.current=1;self.update_quest()
  return {2:[]}

class QuestMissionTests(unittest.TestCase):
 def test_native_link_and_description_must_agree(self):
  self.assertEqual(quests.linked_node('Complete Dark Side Battle 2-E',LINK),NODE)
  for description,link in (
   ('Complete Light Side Battle 2-E',LINK),('Complete Dark Side Battle 2-F',LINK),
   ('Defeat 50 enemies in Dark Side Battle 2-E',LINK),
   ('Complete Dark Side Battle 2-E',LINK.replace('NORMAL_DIFF','HARD_DIFF')),
   ('Complete Dark Side Battle 2-E','https://example.com/'+LINK),
   ('Complete Dark Side Battle 2-E',LINK+'&element_id=other'),
  ):
   with self.subTest(description=description,link=link):self.assertIsNone(quests.linked_node(description,link))
 def test_exact_native_sim_verifies_child_counter_before_reporting_progress(self):
  s=Session();_,result=quests.run(s,{},lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(result['sims'],1);self.assertEqual(result['crystalsSpent'],0)
  self.assertEqual(len(s.calls),1);row=result['results'][0]
  self.assertEqual((row['questId'],row['before'],row['current'],row['status']),(TASK,0,1,'progress verified'))
 def test_uncleared_node_is_blocked_without_a_battle_or_fabricated_clear(self):
  s=Session(stars=3);_,result=quests.run(s,{},lambda _:None)
  self.assertEqual(s.calls,[]);self.assertEqual(result['results'][0]['status'],'blocked')
  self.assertIn('three-star',result['results'][0]['reason'])
 def test_successful_sim_without_quest_progress_is_not_repeated(self):
  s=Session(advance=False);_,first_run=quests.run(s,dict(maxSims=100),lambda _:None)
  self.assertEqual(first_run['sims'],1);self.assertIn('counter did not increase',first_run['results'][0]['reason'])
  _,second_run=quests.run(s,{},lambda _:None)
  self.assertEqual(len(s.calls),1);self.assertEqual(second_run['sims'],0);self.assertIn('actual battle',second_run['results'][0]['reason'])
 def test_refill_below_allowance_is_skipped_without_spending(self):
  s=Session(energy=0)
  with patch.object(quests.farming,'refill_quote',return_value=dict(price=50)):
   _,result=quests.run(s,dict(crystalLimit=49),lambda _:None)
  self.assertEqual(s.calls,[]);self.assertEqual(result['crystalsSpent'],0)
 def test_refill_and_exact_sim_stay_within_allowed_budget(self):
  s=Session(energy=0)
  with patch.object(quests.farming,'refill_quote',return_value=dict(price=50)):
   _,result=quests.run(s,dict(crystalLimit=50),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(result['crystalsSpent'],50);self.assertEqual(result['sims'],1)
  self.assertEqual([c[1] for c in s.calls],['RefreshEnergy','RedeemGrindTicketsMulti'])
 def test_invalid_budget_fails_before_any_account_request(self):
  s=Session()
  with patch.object(s,'account',side_effect=AssertionError('Validation must run first')):
   with self.assertRaises(ValueError):quests.run(s,dict(crystalLimit=True),lambda _:None)
 def test_targeting_another_quest_never_runs_this_mission(self):
  s=Session();_,result=quests.run(s,dict(questId='other'),lambda _:None)
  self.assertEqual(s.calls,[]);self.assertEqual(result['results'],[])

if __name__=='__main__':unittest.main()
