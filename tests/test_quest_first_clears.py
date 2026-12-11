import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questmissions,campaigns,objectives
from protocol import field
from test_campaign_priority import Session,KEY,IDENT

class QuestFirstClearTests(unittest.TestCase):
 def test_native_whole_stage_scopes_use_only_the_linked_campaign_map(self):
  cases=(
   ('complete_whole_light_node','C01L','M01',4),
   ('lt-hard-diff-lightstage2-complete','C01L','M02',5),
   ('cantina-stage3-complete','C01H','M03',4),
   ('mod_battle_stage_2_complete','C01MB','M02',5),
  )
  for qid,campaign,map_id,difficulty in cases:
   definition=objectives.DATA[qid]
   parent=dict(id=qid,description=objectives.localize(definition['descKey']),current=0,target=1)
   with self.subTest(quest=qid),patch.object(objectives,'overview',return_value=[parent]):
    rows=questmissions.clear_plans({},dict(serverTime=1))
   self.assertEqual(len(rows),1)
   self.assertTrue(rows[0]['nodeIds'])
   self.assertIsNone(rows[0]['blocked'])
   self.assertTrue(all((questmissions.farming.MISSIONS[k]['campaign'],questmissions.farming.MISSIONS[k]['map'],questmissions.farming.MISSIONS[k]['difficulty'])==(campaign,map_id,difficulty) for k in rows[0]['nodeIds']))

 def test_whole_stage_scope_rejects_a_link_for_a_different_map(self):
  qid='complete_whole_light_node';definition=objectives.DATA[qid]
  description=objectives.localize(definition['descKey'])
  scope=questmissions.stage_scope(description,'CAMPAIGN?element_id=C01L:M02:NORMAL_DIFF:N01')
  self.assertTrue(scope['blocked'])
  self.assertEqual(scope['nodeIds'],set())

 def test_focused_node_filter_does_not_start_other_unfinished_nodes(self):
  s=Session(stars=3)
  with patch.object(campaigns,'event_squad',return_value=b'team'),patch.object(campaigns,'enter_and_report_win') as enter:
   _,r=campaigns.run(s,dict(nodeId='C01L:M01:N01:4:Mi02'),lambda _:None)
  enter.assert_not_called();self.assertEqual(r['battlesStarted'],0)
  with self.assertRaises(ValueError):campaigns.run(s,dict(nodeId='unknown'),lambda _:None)
 def test_native_fleet_stage_scope_excludes_other_maps_and_difficulties(self):
  qid='complete_whole_ship_stage01';definition=objectives.DATA[qid]
  parent=dict(id=qid,description=objectives.localize(definition['descKey']),current=0,target=1)
  with patch.object(objectives,'overview',return_value=[parent]):rows=questmissions.clear_plans({},dict(serverTime=1))
  self.assertEqual(len(rows),1);self.assertTrue(rows[0]['nodeIds'])
  self.assertTrue(all((questmissions.farming.MISSIONS[k]['campaign'],questmissions.farming.MISSIONS[k]['map'],questmissions.farming.MISSIONS[k]['difficulty'])==('C01SP','M01',4) for k in rows[0]['nodeIds']))
 def test_paid_and_claimed_quests_never_start_first_clears(self):
  qid='complete_whole_ship_stage01';d=objectives.DATA[qid]
  for flag in ('claimed','ready','passGated','claimBlocked','shardRequirements'):
   parent=dict(id=qid,description=objectives.localize(d['descKey']),current=0,target=1,**{flag:True})
   with patch.object(objectives,'overview',return_value=[parent]):self.assertEqual(questmissions.clear_plans({},dict(serverTime=1)),[])
 def test_actual_campaign_selector_cannot_start_unrelated_mission(self):
  s=Session(stars=3)
  with patch.object(campaigns,'event_squad',return_value=b'team'),patch.object(campaigns,'enter_and_report_win') as enter:
   _,r=campaigns.run(s,{},lambda _:None,included={'different mission'})
  enter.assert_not_called();self.assertEqual(r['battlesStarted'],0)
 def test_server_stars_without_quest_counter_are_not_claimed_as_quest_completion(self):
  s=Session(stars=3);row=dict(parentId='q',id='q',activity='Win Light Side Battle 1-A',nodeIds={KEY},current=0,target=1)
  def clear(session,payload,progress,**kwargs):
   self.assertEqual(kwargs['included'],{KEY});session._initial[62]=[field(1,IDENT)+field(2,7)]
   return session.account(),dict(results=[],battlesStarted=1,crystalsSpent=0)
  with patch.object(questmissions,'clear_plans',return_value=[row]),patch.object(campaigns,'options',return_value=[dict(id=KEY,reason=None)]),patch.object(campaigns,'run',side_effect=clear),patch.object(questmissions,'counter',return_value=dict(current=0)):
   _,r=questmissions.clear_required(s,{},lambda _:None)
  self.assertEqual(r['results'][-1]['status'],'blocked');self.assertIsNone(r['error'])

if __name__=='__main__':unittest.main()
