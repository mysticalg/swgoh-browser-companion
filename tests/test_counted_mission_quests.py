import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questmissions as quests
from protocol import field,decode,first
from activities import mission_key

def identifier(campaign,difficulty=4):
 m=next(m for m in quests.farming.MISSIONS.values() if m['campaign']==campaign and m['difficulty']==difficulty and m['map']=='M01')
 return field(1,campaign)+field(2,m['map'])+field(3,m['node'])+field(4,difficulty)+field(5,m['mission'])

class Session:
 def __init__(self,quest='Win_DS_Battles_2',campaign='C01D',target=6,advance=True,energy=1000,difficulty=4):
  self.quest=quest;self.campaign=campaign;self.target=target;self.current=0;self.advance=advance;self.energy=energy;self.calls=[];self.counts=[];self.tickets=100
  meta=quests.objectives.DATA[quest];self.task=(meta.get('task') or [meta])[0].get('id',quest)
  self._initial={62:[field(1,identifier(c,d))+field(2,7) for c,d in [('C01L',4),('C01L',5),('C01D',4),('C01D',5),('C01H',4),('C01SP',4),('C01MB',5)]]}
  self.difficulty=difficulty;self.update()
 def update(self):
  self._initial[21]=[field(1,self.quest)+field(2,int(self.current>=self.target) if self.task!=self.quest else self.current)+field(3,1 if self.task!=self.quest else self.target)]
  if self.task!=self.quest:self._initial[21].append(field(1,self.task)+field(2,self.current)+field(3,self.target))
 def account(self):
  kind=quests.farming.ENERGY_IDS[quests.farming.MISSIONS[mission_key(decode(identifier(self.campaign,self.difficulty)))]['cost'][0]['id']]
  return dict(serverTime=1,roster=[],currencies=[dict(type=2,quantity=300),dict(type=15,quantity=self.tickets)],energy=[dict(type=k,current=self.energy if k==kind else 1000) for k in (1,3,5,6)])
 def rpc(self,service,method,payload):
  if (service,method)!=('BattleRpc','RedeemGrindTicketsMulti'):raise AssertionError('Only an official SIM is permitted')
  request=decode(first(decode(payload),1));key=mission_key(decode(first(request,1)));mission=quests.farming.MISSIONS[key]
  if mission['campaign']!=self.campaign or mission['difficulty']!=self.difficulty or not 1<=first(request,2)<=20:raise AssertionError('Wrong native quest mode or SIM quantity: '+key)
  count=first(request,2);self.counts.append(count);self.calls.append(key);self.energy-=mission['cost'][0]['minQuantity']*count;self.tickets-=count
  if self.advance:self.current+=count
  self.update();return {2:[]}

class CountedMissionQuestTests(unittest.TestCase):
 def test_counted_sims_probe_once_then_batch_with_one_total_limit(self):
  session=Session(target=50)
  _,result=quests.run(session,dict(maxSims=40),lambda _:None)
  self.assertEqual(session.counts,[1,20,19]);self.assertEqual(result['sims'],40)
  self.assertEqual(session.current,40);self.assertIsNone(result['error'])
 def test_partial_batch_counter_advance_pauses_further_spending(self):
  class Partial(Session):
   def rpc(self,service,method,payload):
    before=self.current;response=super().rpc(service,method,payload)
    self.current=before+1;self.update();return response
  session=Partial();_,result=quests.run(session,{},lambda _:None)
  self.assertEqual(session.counts,[1,5]);self.assertEqual(session.current,2)
  self.assertIn('did not match the batch',result['results'][-1]['reason'])
  _,again=quests.run(session,{},lambda _:None)
  self.assertEqual(session.counts,[1,5]);self.assertEqual(again['sims'],0)
 def test_native_finish_a_dark_side_battle_lesson_preserves_its_campaign(self):
  id='complete_first_dark_node';meta=quests.objectives.DATA[id]
  self.assertEqual(quests.objectives.localize(meta['descKey']),'Finish a Dark Side Battle')
  session=Session(id,'C01D',target=1)
  _,result=quests.run(session,dict(questId=id),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(result['sims'],1);self.assertEqual(session.current,1)
  self.assertTrue(all(key.startswith('C01D:') for key in session.calls))
 def test_singular_lesson_without_a_three_star_node_cannot_skip_its_first_clear(self):
  session=Session('complete_first_dark_node','C01D',target=1)
  session._initial[62]=[field(1,identifier('C01D'))+field(2,3)]
  _,result=quests.run(session,dict(questId=session.quest),lambda _:None)
  self.assertEqual(session.calls,[]);self.assertEqual(result['sims'],0);self.assertIn('three-star',result['results'][0]['reason'])
 def test_native_root_navigation_links_are_available_for_campaign_fleet_and_mod_quests(self):
  for id,expected in [('Ships_PvE_1','SHIP_PVE'),('Mods_Challenges_2_1','CAMPAIGN?element_id=C01MB')]:
   self.assertEqual(quests.objectives.DATA[id]['actionLinkDef']['link'],expected)
 def test_native_dark_side_hard_battle_uses_hard_campaign_scope(self):
  id='Main_Dark_Battles_5';description=quests.objectives.localize(quests.objectives.DATA[id]['task'][0]['descKey'])
  self.assertEqual(description,'Win 1 Dark Side Hard Battle')
  scope=quests.counted_scope(description,quests.objectives.DATA[id]['task'][0]['actionLinkDef']['link'])
  self.assertEqual((scope['campaign'],scope['difficulty'],scope['map']),('C01D',5,'M01'))
  session=Session(id,'C01D',target=1,difficulty=5)
  _,result=quests.run(session,dict(questId=id),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(result['sims'],1)
  self.assertTrue(all(key.startswith('C01D:') and ':5:' in key for key in session.calls))
 def test_generic_sim_lesson_uses_only_its_native_campaign_link(self):
  id='Protocol_Sim_Battles_9';description=quests.objectives.localize(quests.objectives.DATA[id]['task'][0]['descKey'])
  self.assertEqual(description,'Sim 1 Battle')
  scope=quests.counted_scope(description,quests.objectives.DATA[id]['task'][0]['actionLinkDef']['link'])
  self.assertEqual(scope['campaign'],'C01L');self.assertIsNone(scope['blocked'])
  session=Session(id,'C01L',target=1)
  _,result=quests.run(session,dict(questId=id),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(result['sims'],1)
  self.assertTrue(all(key.startswith('C01L:') for key in session.calls))
 def test_light_and_dark_side_journey_counters_repeat_only_their_own_campaign(self):
  for id,campaign in [('Win_LS_Battles_1','C01L'),('Win_DS_Battles_2','C01D')]:
   session=Session(id,campaign)
   with self.subTest(quest=id):
    _,result=quests.run(session,dict(questId=id),lambda _:None)
    self.assertIsNone(result['error'],result);self.assertEqual(result['sims'],6);self.assertEqual(session.current,6)
    self.assertTrue(all(key.startswith(campaign+':') for key in session.calls));self.assertTrue(all(r['status']=='progress verified' for r in result['results']))
 def test_fleet_wins_use_native_fleet_node_and_fleet_energy(self):
  session=Session('Ships_PvE_1','C01SP',5);before=session.account();profile,result=quests.run(session,{},lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(result['sims'],5);self.assertEqual(session.current,5)
  for kind in (1,5,6):self.assertEqual(quests.farming.energy(profile,kind),quests.farming.energy(before,kind))
  cost=quests.farming.MISSIONS[session.calls[0]]['cost'][0]['minQuantity']
  self.assertEqual(quests.farming.energy(before,3)-quests.farming.energy(profile,3),cost*5)
 def test_native_episode_complete_mod_wording_resolves_the_exact_scope(self):
  id='questline_episode_era08_ep1_1771837308101_1771839333483_challenge';meta=quests.objectives.DATA[id]
  description=quests.objectives.localize(meta['descKey']);self.assertIsNotNone(quests.COUNTED_BATTLES.fullmatch(description))
  scope=quests.counted_scope(description,meta['actionLinkDef']['link'])
  self.assertIsNone(scope['blocked']);self.assertEqual((scope['campaign'],scope['map'],scope['node'],scope['difficulty'],scope['mission']),('C01MB','M01','N01',5,'Mi01'))
 def test_unowned_episode_pass_objective_does_not_start_any_sim(self):
  id='questline_episode_era08_ep1_1771837308101_1771839333483_challenge'
  session=Session(id,'C01MB',10,difficulty=5);_,result=quests.run(session,{},lambda _:None)
  self.assertEqual(session.calls,[]);self.assertEqual(result['sims'],0)
 def test_hard_difficulty_requires_an_actual_hard_node(self):
  id=next(id for id,m in quests.objectives.DATA.items() if quests.objectives.localize(m['descKey'])=='Complete 15 battles on Hard difficulty')
  link=quests.objectives.DATA[id]['actionLinkDef']['link'];scope=quests.counted_scope('Complete 15 battles on Hard difficulty',link)
  self.assertEqual(scope['difficulty'],5)
  session=Session(id,scope['campaign'],15,difficulty=5);_,result=quests.run(session,dict(maxSims=2),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(result['sims'],2)
  self.assertTrue(all(quests.farming.MISSIONS[key]['difficulty']==5 for key in session.calls))
 def test_general_campaign_quest_preserves_its_native_map_node_and_difficulty_scope(self):
  id='questline_episode_era08_ep1_1771838441137_1771846308079_challenge'
  session=Session(id,'C01L',15);_,result=quests.run(session,dict(maxSims=2),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(result['sims'],2)
  self.assertEqual(session.calls,['C01L:M01:N01:4:Mi01']*2)
 def test_wrong_campaign_or_external_link_is_blocked_instead_of_ignoring_scope(self):
  for link in ('CAMPAIGN?element_id=C01L','https://example.com/CAMPAIGN?element_id=C01D','CAMPAIGN?element_id=C01D&element_id=C01L'):
   with self.subTest(link=link):self.assertTrue(quests.counted_scope('Win 6 Dark Side Battles',link)['blocked'])
 def test_extra_squad_or_ability_qualifications_are_not_misclassified(self):
  for label in ('Win 6 Dark Side Battles with Rebels','Complete 10 Mod battles without using specials','Win 5 Fleet Battles with no losses'):
   self.assertIsNone(quests.counted_scope(label,''))
 def test_native_count_does_not_move_after_one_sim_pauses_that_quest(self):
  session=Session(advance=False);_,result=quests.run(session,{},lambda _:None)
  self.assertEqual(len(session.calls),1);self.assertIn('counter did not increase',result['results'][0]['reason'])
  _,again=quests.run(session,{},lambda _:None);self.assertEqual(len(session.calls),1);self.assertEqual(again['sims'],0)
 def test_other_campaign_energy_is_not_a_substitute_for_exhausted_quest_energy(self):
  session=Session(energy=0);_,result=quests.run(session,dict(crystalLimit=0),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(session.calls,[]);self.assertEqual(result['sims'],0)
 def test_sim_limit_keeps_verified_partial_progress(self):
  session=Session();_,result=quests.run(session,dict(maxSims=2),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual((result['sims'],session.current),(2,2))

if __name__=='__main__':unittest.main()
