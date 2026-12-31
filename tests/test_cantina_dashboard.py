"""Read-only dashboard projections preserve native scores and unknown state."""
import json,sys,tempfile,threading,unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import cantina_dashboard as dashboard,events,activities
from protocol import field

CODE='123456789'


class CantinaDashboardTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  directory=self.stack.enter_context(tempfile.TemporaryDirectory())
  self.stack.enter_context(patch.object(dashboard,'_path',Path(directory)/'dashboard.json'))

 def test_native_board_self_score_is_separate_from_top_players(self):
  status=field(1,116)+field(3,4600)
  rival=field(1,'rival')+field(2,'Other player')+field(14,'portrait_actual')+field(10,field(1,1)+field(3,8000))
  response={5:[field(1,'ERAARENA_ERA11_ROGUEONE_1')+field(2,rival)+field(3,status)]}
  result=dashboard.board_rows(response,15,100)
  self.assertEqual(result[0]['self']['score'],4600);self.assertEqual(result[0]['players'][0]['score'],8000)
  self.assertEqual(result[0]['players'][0]['portraitId'],'portrait_actual')

 def test_absent_self_score_is_not_invented_from_other_players(self):
  result=dashboard.board_rows({5:[field(1,'board')]},15,100)
  self.assertIsNone(result[0]['self'])

 def test_refresh_requests_the_native_grand_arena_event_family(self):
  calls=[]
  class Session:
   _initial={}
   def rpc(self,service,method,payload=b''):
    calls.append((service,method,payload));return {}
  with patch.object(dashboard,'account_snapshot',return_value={'serverTime':100}),patch.object(dashboard,'note_snapshot'):
   dashboard.refresh(Session(),{},lambda _:None)
  self.assertIn(('TerritoryRpc','GetTerritoryMapStatuses',field(1,10)),calls)

 def test_ambiguous_native_numbers_are_rejected(self):
  with self.assertRaises(ValueError):dashboard.board_rows({5:[field(1,'board')+field(3,field(1,1)+field(3,5)+field(3,6))]},15,100)

 def test_all_saved_accounts_appear_even_without_recorded_participation(self):
  saved=[dict(allyCode=CODE,name='Alt',alias='private@example.test'),dict(allyCode='987654321',name='Other')]
  value=dashboard.public({},threading.Lock(),saved=saved)
  self.assertEqual(len(value['accounts']),2)
  self.assertNotIn('private@example.test',json.dumps(value));self.assertNotIn('alias',json.dumps(value))
  self.assertNotIn('score',value['accounts'][0])

 def event(self,mask=7,used=1,confirmed=True):
  identifier=field(1,'EVENTS')+field(2,'CHALLENGES')+field(3,'AGI')+field(4,4)
  instance=field(1,'instance')+field(2,1)+field(3,1000)+field(7,identifier)
  native=field(1,'EVENT')+field(3,'Native event title')+field(10,instance)+field(12,2)
  mission=dict(campaign='EVENTS',map='CHALLENGES',node='AGI',difficulty=4,mission='M01',nameKey='Tier one',cap='CAP',grind=True,conditionalCost=False)
  key='EVENTS:CHALLENGES:AGI:4:M01'
  initial={33:[field(1,'CAP')+field(2,used)+field(4,1000)]}
  if mask is not None:initial[62]=[field(1,identifier+field(5,'M01'))+field(2,mask)]
  planned=[dict(event='EVENT',name='Native event title',reason='Daily attempts used')]
  with patch.object(activities,'MISSIONS',{key:mission}),patch.object(events,'event_plan',return_value=planned),patch.dict(events.CATALOGUE['dailyCaps'],{'CAP':{'maxActions':1}}):
   return dashboard.event_rows(initial,{1:[native]},100,confirmed=confirmed)[0]

 def test_three_star_clear_and_exhausted_native_cap_show_complete_rewards(self):
  row=self.event();self.assertTrue(row['complete']);self.assertTrue(row['rewardsComplete'])
  self.assertEqual(row['title'],'Native event title');self.assertEqual(row['tiers'][0]['stars'],3)

 def test_available_native_reward_remains_incomplete_even_with_three_stars(self):
  self.assertFalse(self.event(used=0)['rewardsComplete'])

 def test_native_one_two_and_three_star_progress_matches_existing_mission_ratings(self):
  for mask,expected in ((3,0),(4,0),(5,1),(6,2),(7,3)):
   with self.subTest(mask=mask):self.assertEqual(self.event(mask=mask)['tiers'][0]['stars'],expected)

 def test_missing_tier_progress_and_projected_results_cannot_be_completed(self):
  self.assertFalse(self.event(mask=None)['complete'])
  self.assertIsNone(self.event(confirmed=False)['complete']);self.assertIsNone(self.event(confirmed=False)['rewardsComplete'])

 def test_guild_projection_keeps_real_member_names_and_roles(self):
  session=type('Session',(),{'server_time':100})()
  dashboard.note_guild(session,dict(id='guild',name='Guild',members=[dict(playerId='player',name='Player',level=85,role='Officer',memberLevel=3,galacticPower=1234,authid='never-publish')]))
  row=dashboard.public({},threading.Lock(),saved=[])['guilds'][0]['members'][0]
  self.assertEqual(row['name'],'Player');self.assertEqual(row['role'],'Officer');self.assertNotIn('authid',row)


if __name__=='__main__':unittest.main()
