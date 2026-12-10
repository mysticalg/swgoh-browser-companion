import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field
import objectives,upgrades,journeys

class QuestUpgradeConditionTests(unittest.TestCase):
 def plan(self,description,roster=(),meta=None,states=()):
  definition=dict(descKey=description,task=[]);definition.update(meta or {})
  initial={21:[field(1,'quest')+field(3,1),*states]}
  with patch.dict(objectives.DATA,{'quest':definition}),patch.object(objectives,'localize',side_effect=lambda value:value),patch.object(journeys,'prerequisite_targets',return_value=[]):
   return objectives.upgrade_targets(initial,dict(serverTime=1,roster=list(roster)))

 def test_named_character_and_ship_star_quests_resolve_exact_units(self):
  cases=[('Get Wicket to 3 Stars or more','WICKET',3),('Promote Scimitar to 7 Stars','SITHINFILTRATOR',7),('Own 7-Star Executrix Capital Ship','CAPITALSTARDESTROYER',7)]
  for description,base,target in cases:
   with self.subTest(description=description):
    rows=self.plan(description)
    self.assertEqual([(r['base'],r['kind'],r['target']) for r in rows],[(base,'star',target)])

 def test_group_training_counts_satisfied_units_and_selects_only_the_missing_number(self):
  roster=[dict(definition='WICKET',level=72),dict(definition='GREEDO',level=70),dict(definition='POE',level=65),dict(definition='CAPITALSTARDESTROYER',level=80)]
  rows=self.plan('Train 2 characters to level 72',roster)
  self.assertEqual([(r['base'],r['target']) for r in rows],[('GREEDO',72)])
  rows=self.plan('Upgrade 1 ships to level 66',roster)
  self.assertEqual(rows,[])
  rows=self.plan('Level 3 characters to level 72',roster)
  self.assertEqual({r['base'] for r in rows},{'GREEDO','POE'})

 def test_completed_tasks_and_pass_rewards_do_not_request_upgrades(self):
  task=dict(id='task',descKey='Get Wicket to 3 Stars or more',actionLinkDef=None)
  self.assertEqual(self.plan('Headline',meta=dict(task=[task]),states=[field(1,'task')+field(2,1)+field(3,1)]),[])
  self.assertEqual(self.plan('Get Wicket to 3 Stars or more',meta=dict(claimRequirement=dict(requirementItem=[dict(type=119)]))),[])
  self.assertEqual(self.plan('Own 9-Star Wicket'),[])
  self.assertEqual(self.plan('Earn 25 total Stars in Territory Battles'),[])

 def test_character_training_uses_existing_cost_planner_and_player_level_cap(self):
  base='WICKET'
  initial={5:[field(1,field(1,'ship')+field(2,base+':FOUR_STAR')+field(8,4)+field(9,30))]}
  profile=dict(level=40,roster=[dict(definition=base)],currencies=[])
  requirement=dict(base=base,name='Scimitar',kind='level',target=66)
  with patch.object(upgrades.traincraft,'promotion',return_value=None),patch.object(upgrades.traincraft,'training',return_value=dict(kind='training',target=40,credits=50,materials=[],equipment=[])) as train:
   rows=upgrades.quotes(initial,profile,'QUESTS',requirements=[requirement])
  self.assertEqual(train.call_args.args[2],40)
  self.assertEqual((rows[0]['unitId'],rows[0]['credits']),('ship',50))

if __name__=='__main__':unittest.main()
