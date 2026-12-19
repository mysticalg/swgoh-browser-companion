import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,text
import objectives,traincraft,upgrades,fleet

QUEST='ship_upgrade_unlock_requirement_05'
SHIP='TIEADVANCED';OTHER='TIEFIGHTERFIRSTORDER';CHARACTER='WICKET'

def cost(base,stars):return {m['id']:m['quantity'] for m in traincraft.DATA['promotionChains'][base][str(stars)]['materials']}

class Session:
 def __init__(self,advance=(True,True),wrong_ship_cost=False):
  self.calls=[];self.advance=advance;self.wrong_ship_cost=wrong_ship_cost;self.current=84;self.target=100
  self.stars={SHIP:3,OTHER:5,CHARACTER:6};self.materials={id:qty for base,stars in self.stars.items() for id,qty in cost(base,stars).items()};self.snapshot()
 def snapshot(self):
  units=b''.join(field(1,field(1,'unit-'+base)+field(2,base+':THREE_STAR')+field(8,stars)+field(9,50)) for base,stars in self.stars.items())
  mats=b''.join(field(5,field(1,id)+field(2,qty)) for id,qty in self.materials.items())
  self._initial={5:[units+mats],21:[field(1,QUEST)+field(2,self.current)+field(3,self.target)]}
 def account(self):return dict(level=85,serverTime=1,currencies=[dict(type=1,quantity=1000),dict(type=2,quantity=39),dict(type=19,quantity=1000-int(self.wrong_ship_cost and bool(self.calls)))],roster=[dict(definition=base,stars=stars,level=50) for base,stars in self.stars.items()])
 def rpc(self,service,method,payload):
  if (service,method)!=('UnitRpc','PromoteUnit'):raise AssertionError('Only a native promotion is permitted')
  base=text(decode(payload),1).removeprefix('unit-')
  if base not in (SHIP,OTHER):raise AssertionError('A ship quest must not promote a character')
  for id,qty in cost(base,self.stars[base]).items():self.materials[id]-=qty
  self.stars[base]+=1;self.calls.append(base)
  if self.advance[len(self.calls)-1]:self.current+=1
  self.snapshot();return {}

class ShipPromotionQuestTests(unittest.TestCase):
 def fleet_run(self,session,requirements):
  with patch.object(fleet.unlocks,'unlock_quote',return_value=dict(units=[])),patch.object(fleet,'blueprints',side_effect=AssertionError('Quest upgrades must not buy shipments')):
   return fleet.run(session,dict(shipCreditLimit=0),lambda _:None,requirements=requirements)
 def test_native_ship_achievement_selects_affordable_new_ship_promotions_only(self):
  session=Session()
  rows=objectives.upgrade_targets(session._initial,session.account(),quest_ids={QUEST},include_journeys=False)
  self.assertEqual([r['base'] for r in rows],[SHIP,OTHER])
  self.assertTrue(all(r['questCounter']==dict(id=QUEST,current=84,target=100) for r in rows))
 def test_bounded_quest_action_promotes_one_ship_and_verifies_saved_progress(self):
  session=Session();_,result=objectives.promote_one_for_quest(session,dict(questId=QUEST),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(session.calls,[SHIP]);self.assertEqual(result['creditsSpent'],0)
  row=result['results'][0];self.assertEqual((row['questBefore'],row['questCurrent']),(84,85));self.assertTrue(row['questProgressVerified'])
 def test_smart_upgrade_path_refreshes_counter_between_promotions_and_stops_on_no_progress(self):
  for advance in ((True,True),(True,False)):
   with self.subTest(advance=advance):
    session=Session(advance)
    with patch('journeys.prerequisite_targets',return_value=[]):_,result=upgrades.run(session,dict(legendGoal='QUESTS',creditLimit=0),lambda _:None)
    self.assertEqual(session.calls,[SHIP,OTHER]);self.assertEqual(result['results'][1]['questBefore'],85)
    self.assertEqual(bool(result['error']),not advance[1]);self.assertEqual(result['results'][1]['questProgressVerified'],advance[1])
 def test_unexpected_ship_currency_cost_stops_without_another_promotion(self):
  session=Session(wrong_ship_cost=True);_,result=objectives.promote_one_for_quest(session,dict(questId=QUEST),lambda _:None)
  self.assertEqual(session.calls,[SHIP]);self.assertIn('currency 19',result['error']);self.assertEqual(result['results'][0]['status'],'unverified')
 def test_no_owned_blueprints_never_runs_an_unrelated_upgrade(self):
  session=Session();session.materials={};session.snapshot()
  _,result=objectives.promote_one_for_quest(session,dict(questId=QUEST),lambda _:None)
  self.assertEqual(session.calls,[]);self.assertEqual(result['results'],[])
 def test_unknown_quest_does_not_select_other_promotions(self):
  session=Session();_,result=objectives.promote_one_for_quest(session,dict(questId='not-a-current-quest'),lambda _:None)
  self.assertEqual(session.calls,[]);self.assertEqual(result['results'],[])
 def test_fleet_stage_checks_each_saved_counter_and_stops_on_no_progress(self):
  session=Session(advance=(True,False))
  rows=objectives.upgrade_targets(session._initial,session.account(),quest_ids={QUEST},include_journeys=False)
  _,result=self.fleet_run(session,rows)
  self.assertEqual(session.calls,[SHIP,OTHER]);self.assertIn('counter did not advance',result['error'])
  self.assertEqual(result['results'][1]['questProgress'],[dict(questId=QUEST,before=85,current=85,verified=False)])
 def test_fleet_stage_stops_generic_promotions_when_quest_reaches_its_target(self):
  session=Session();session.target=85;session.snapshot()
  rows=objectives.upgrade_targets(session._initial,session.account(),quest_ids={QUEST},include_journeys=False)
  _,result=self.fleet_run(session,rows)
  self.assertIsNone(result['error']);self.assertEqual(session.calls,[SHIP]);self.assertEqual(session.current,85)
 def test_named_ship_requirement_remains_valid_after_generic_quest_is_done(self):
  session=Session();session.target=85;session.snapshot()
  rows=objectives.upgrade_targets(session._initial,session.account(),quest_ids={QUEST},include_journeys=False)
  rows.append(dict(base=OTHER,name='First Order TIE Fighter',kind='star',target=6))
  _,result=self.fleet_run(session,rows)
  self.assertIsNone(result['error']);self.assertEqual(session.calls,[SHIP,OTHER]);self.assertNotIn('questProgress',result['results'][1])
 def test_stale_completed_counter_requirements_do_not_promote_any_ship(self):
  session=Session()
  rows=objectives.upgrade_targets(session._initial,session.account(),quest_ids={QUEST},include_journeys=False)
  session.target=84;session.snapshot();_,result=self.fleet_run(session,rows)
  self.assertIsNone(result['error']);self.assertEqual(session.calls,[])

if __name__=='__main__':unittest.main()
