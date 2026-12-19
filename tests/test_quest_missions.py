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
MOD_QUEST='Mods_Battles_Table_9_ABC'
MOD_TASK=quests.objectives.DATA[MOD_QUEST]['task'][0]['id']
MOD_NODE='C01MB:M02:N01:5:Mi01'
MOD_IDENTIFIER=field(1,'C01MB')+field(2,'M02')+field(3,'N01')+field(4,5)+field(5,'Mi01')

class Session:
 def __init__(self,advance=True,stars=7,energy=100):
  self.advance=advance;self.current=0;self.energy=energy;self.crystals=300;self.calls=[]
  self._initial={62:[field(1,IDENTIFIER)+field(2,stars)]};self.update_quest()
 def update_quest(self):
  self._initial[21]=[field(1,id)+field(2,self.current)+field(3,1) for id in (QUEST,TASK)]
 def account(self):return dict(serverTime=1,roster=[],currencies=[dict(type=2,quantity=self.crystals),dict(type=15,quantity=100)],energy=[dict(type=1,current=self.energy)])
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

class NativeNamedSession:
 def __init__(self,quest,key,stars=7,advance=True):
  self.quest=quest;self.key=key;self.advance=advance;self.current=0;self.energy=100;self.tickets=10;self.calls=[]
  meta=quests.objectives.DATA[quest];self.task=(meta.get('task') or [meta])[0].get('id',quest)
  campaign,map_id,node,difficulty,mission=key.split(':')
  self.identifier=field(1,campaign)+field(2,map_id)+field(3,node)+field(4,int(difficulty))+field(5,mission)
  self._initial={62:[field(1,self.identifier)+field(2,stars)]};self.update()
 def update(self):self._initial[21]=[field(1,id)+field(2,self.current)+field(3,1) for id in dict.fromkeys((self.quest,self.task))]
 def account(self):return dict(serverTime=1,roster=[],currencies=[dict(type=2,quantity=300),dict(type=15,quantity=self.tickets)],energy=[dict(type=1,current=self.energy)])
 def rpc(self,service,method,payload):
  if (service,method)!=('BattleRpc','RedeemGrindTicketsMulti'):raise AssertionError('Only official SIM requests are allowed')
  request=decode(first(decode(payload),1))
  if first(request,1)!=self.identifier or first(request,2)!=1:raise AssertionError('Incorrect named quest mission or quantity')
  self.calls.append(self.key);self.energy-=quests.farming.MISSIONS[self.key]['cost'][0]['minQuantity'];self.tickets-=1
  if self.advance:self.current=1
  self.update();return {2:[]}

class QuestMissionTests(unittest.TestCase):
 def test_native_plural_dark_side_and_hard_journey_links_use_actual_mission_ids(self):
  cases=[('Combat_Ewok_Quest_1','C01D:M03:N01:4:Mi09'),('Main_Win_1_Light_Side_Battles_5b','C01L:M01:N01:5:Mi02')]
  for identifier,expected in cases:
   meta=quests.objectives.DATA[identifier];task=(meta.get('task') or [meta])[0]
   description=quests.objectives.localize(task['descKey']);link=task['actionLinkDef']['link']
   with self.subTest(description=description):self.assertEqual(quests.linked_node(description,link),expected)
 def test_hard_journey_description_cannot_select_normal_or_another_hard_letter(self):
  description='Win Light Side Battle 1-A Hard';link='CAMPAIGN?element_id=C01L:M01:HARD_DIFF:N01:Mi02'
  for wrong_description,wrong_link in [(description,link.replace('HARD_DIFF','NORMAL_DIFF')),(description,link.replace('Mi02','Mi01')),('Win Light Side Battle 1-B Hard',link),('Win Light Side Battle 1-A',link)]:
   with self.subTest(description=wrong_description,link=wrong_link):self.assertIsNone(quests.linked_node(wrong_description,wrong_link))
 def test_plural_and_hard_quest_sims_verify_their_native_root_or_child_counter(self):
  for identifier,key in [('Combat_Ewok_Quest_1','C01D:M03:N01:4:Mi09'),('Main_Win_1_Light_Side_Battles_5b','C01L:M01:N01:5:Mi02')]:
   with self.subTest(quest=identifier):
    s=NativeNamedSession(identifier,key);_,result=quests.run(s,dict(questId=identifier,crystalLimit=0),lambda _:None)
    self.assertIsNone(result['error']);self.assertEqual(result['sims'],1);self.assertEqual(result['crystalsSpent'],0)
    self.assertEqual(s.calls,[key]);self.assertEqual(result['results'][0]['status'],'progress verified');self.assertEqual(s.current,1)
 def test_unfinished_hard_node_is_not_simmed_and_stalled_named_counter_is_not_retried(self):
  for options in [dict(stars=1),dict(advance=False)]:
   s=NativeNamedSession('Main_Win_1_Light_Side_Battles_5b','C01L:M01:N01:5:Mi02',**options)
   quests.run(s,dict(crystalLimit=0),lambda _:None);quests.run(s,dict(crystalLimit=0),lambda _:None)
   self.assertEqual(len(s.calls),0 if 'stars' in options else 1)
 def test_early_journey_links_resolve_all_seven_native_legacy_node_addresses(self):
  count=0
  for meta in quests.objectives.DATA.values():
   for task in meta.get('task',[]):
    description=quests.objectives.localize(task.get('descKey',''));link=(task.get('actionLinkDef') or {}).get('link','')
    if not quests.NAMED_NODE.fullmatch(description) or 'element_id=' not in link or len(link.split('element_id=')[1].split(':'))!=4:continue
    node=quests.linked_node(description,link)
    self.assertIsNotNone(node,(description,link));self.assertEqual(quests.objectives.localize(quests.farming.MISSIONS[node]['nameKey']),description.split()[-1]);count+=1
  self.assertEqual(count,7)
 def test_legacy_link_cannot_resolve_a_different_letter_or_ambiguous_native_label(self):
  link='CAMPAIGN?element_id=C01L:M01:NORMAL_DIFF:N05'
  self.assertEqual(quests.linked_node('Win Light Side Battle 1-E',link),'C01L:M01:N01:4:Mi05')
  self.assertIsNone(quests.linked_node('Win Light Side Battle 1-D',link))
  duplicate=dict(quests.farming.MISSIONS['C01L:M01:N01:4:Mi05'])
  with patch.dict(quests.farming.MISSIONS,{'ambiguous-duplicate':duplicate}):self.assertIsNone(quests.linked_node('Win Light Side Battle 1-E',link))
 def test_no_pending_sim_objective_skips_mission_and_cooldown_planning(self):
  rows=[dict(id='mod-upgrade',description='Slice a Rarity 5 Tier A mod to Rarity 6 Tier E',claimed=False,ready=False,current=0,target=1,tasks=[])]
  with patch.object(quests.objectives,'overview',return_value=rows),patch.object(quests.farming,'nodes',side_effect=AssertionError('No SIM objective needs mission planning')):
   self.assertEqual(quests.plans({},dict(serverTime=1)),[])
 def test_multiple_pending_named_nodes_share_one_mission_plan(self):
  tasks=[dict(id=id,description='Complete Dark Side Battle 2-E',link=LINK,current=0,target=1) for id in ('first','second')]
  rows=[dict(id='parent',claimed=False,ready=False,tasks=tasks)]
  with patch.object(quests.objectives,'overview',return_value=rows),patch.object(quests.farming,'nodes',return_value=[dict(id=NODE,blocked=None)]) as nodes:
   result=quests.plans({},dict(serverTime=1))
  self.assertEqual(len(result),2);nodes.assert_called_once()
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

class ModSession:
 def __init__(self,generic=False,energy=100):
  self.generic=generic;self.current=0;self.target=5 if generic else 1;self.energy=energy;self.calls=[];self.nodes=[]
  self._initial={62:[field(1,MOD_IDENTIFIER)+field(2,7)]};self.update_quest()
 def update_quest(self):
  ids=['Mods_Challenges_2_1'] if self.generic else [MOD_QUEST,MOD_TASK]
  self._initial[21]=[field(1,id)+field(2,self.current)+field(3,self.target) for id in ids]
 def account(self):return dict(serverTime=1,roster=[],currencies=[dict(type=2,quantity=300),dict(type=15,quantity=100)],energy=[dict(type=6,current=self.energy)])
 def rpc(self,service,method,payload):
  if (service,method)!=('BattleRpc','RedeemGrindTicketsMulti'):raise AssertionError('Only an eligible native SIM is allowed')
  request=decode(first(decode(payload),1));identifier=first(request,1)
  from activities import mission_key
  node=mission_key(decode(identifier))
  count=first(request,2)
  if not 1<=count<=(20 if self.generic else 1) or quests.farming.MISSIONS[node]['campaign']!='C01MB':raise AssertionError('Invalid Mod Battle batch')
  if not self.generic and identifier!=MOD_IDENTIFIER:raise AssertionError('Wrong named Mod Battle')
  self.calls.append((service,method));self.nodes.append(node);self.energy-=quests.farming.MISSIONS[node]['cost'][0]['minQuantity']*count
  self.current+=count;self.update_quest();return {2:[]}

class ModMissionTests(unittest.TestCase):
 def test_six_native_mod_journey_links_preserve_hard_difficulty_and_exact_node(self):
  count=0
  for id,meta in quests.objectives.DATA.items():
   if not id.startswith('Mods_Battles_Table_9_'):continue
   for task in meta['task']:
    description=quests.objectives.localize(task['descKey'])
    node=quests.linked_node(description,task['actionLinkDef']['link'])
    self.assertIsNotNone(node,(id,description));self.assertTrue(node.startswith('C01MB:M02:N01:5:'));count+=1
  self.assertEqual(count,6)
 def test_named_mod_sim_spends_mod_energy_and_advances_specific_child_counter(self):
  session=ModSession();_,result=quests.run(session,dict(questId=MOD_QUEST),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(session.nodes,[MOD_NODE]);self.assertEqual(session.energy,88)
  row=result['results'][0];self.assertEqual((row['questId'],row['before'],row['current']),(MOD_TASK,0,1))
  self.assertEqual(row['status'],'progress verified');self.assertEqual(result['crystalsSpent'],0)
 def test_mod_win_counter_repeats_cheapest_eligible_mod_node_until_target(self):
  session=ModSession(generic=True)
  cheap=field(1,'C01MB')+field(2,'M01')+field(3,'N01')+field(4,5)+field(5,'Mi01')
  session._initial[62].append(field(1,cheap)+field(2,7))
  _,result=quests.run(session,dict(questId='Mods_Challenges_2_1'),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(result['sims'],5);self.assertEqual(session.current,5);self.assertEqual(session.energy,50)
  self.assertEqual(session.nodes,['C01MB:M01:N01:5:Mi01']*2)
 def test_mod_win_count_limit_stops_with_partial_verified_progress(self):
  session=ModSession(generic=True);_,result=quests.run(session,dict(maxSims=2),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual((result['sims'],session.current),(2,2))
 def test_no_mod_nodes_never_substitutes_a_different_campaign(self):
  session=ModSession(generic=True);session._initial[62]=[field(1,IDENTIFIER)+field(2,7)]
  _,result=quests.run(session,{},lambda _:None)
  self.assertEqual(session.calls,[]);self.assertIn('Mod Battle SIM',result['results'][0]['reason'])
 def test_exhausted_mod_energy_with_zero_crystal_limit_sends_no_request(self):
  session=ModSession(generic=True,energy=0);_,result=quests.run(session,dict(crystalLimit=0),lambda _:None)
  self.assertEqual(session.calls,[]);self.assertEqual(result['crystalsSpent'],0)

if __name__=='__main__':unittest.main()
