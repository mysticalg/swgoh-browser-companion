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
  cases=[('Get Wicket to 3 Stars or more','WICKET',3),('Promote Scimitar to 7 Stars','SITHINFILTRATOR',7),('Own 7-Star Executrix Capital Ship','CAPITALSTARDESTROYER',7),('Promote Ahsoka Tano (Snips) to 2-Star','AHSOKATANO',2),('Promote Obi-Wan Kenobi (Old Ben) to 3-Star','OLDBENKENOBI',3)]
  for description,base,target in cases:
   with self.subTest(description=description):
    rows=self.plan(description)
    self.assertEqual([(r['base'],r['kind'],r['target']) for r in rows],[(base,'star',target)])
 def test_native_intro_training_quests_target_the_linked_base_including_the_article(self):
  for identifier,base,target in [('Combat_Snowtrooper','DARKTROOPER',28),('Combat_Talia','MOFFGIDEONS1',20),('Combat_Jedi_Healing','AHSOKATANO',7)]:
   meta=objectives.DATA[identifier];task=meta['task'][0]['id']
   initial={21:[field(1,identifier)+field(3,1),field(1,task)+field(2,1)+field(3,target)]}
   with self.subTest(quest=identifier):rows=objectives.upgrade_targets(initial,dict(serverTime=1,roster=[]),include_journeys=False)
   self.assertEqual([(r['base'],r['kind'],r['target']) for r in rows],[(base,'level',target)])
 def test_native_unit_reference_wins_over_ambiguous_display_names(self):
  import rewards
  description='Train Shared name to Level 7'
  link=dict(actionLinkDef=dict(link='UNIT_DETAILS?unit_meta=BASE_ID&base_id=GREEDO'))
  with patch.dict(rewards.CATALOGUE['units'],{'WICKET':'Shared name','GREEDO':'Shared name'}):
   self.assertEqual(self.plan(description),[])
   rows=self.plan(description,meta=link)
  self.assertEqual([(r['base'],r['kind'],r['target']) for r in rows],[('GREEDO','level',7)])
 def test_malformed_or_conflicting_native_unit_links_do_not_fall_back_to_another_character(self):
  links=['https://example.com/UNIT_DETAILS?base_id=WICKET','UNIT_DETAILS?base_id=WICKET&base_id=GREEDO','UNIT_DETAILS?unit_meta=INSTANCE_ID&base_id=WICKET','UNIT_DETAILS?base_id=UNKNOWN_UNIT','UNIT_DETAILS?base_id=WICKET&extra=1']
  for link in links:
   with self.subTest(link=link):self.assertEqual(self.plan('Train Wicket to Level 7',meta=dict(actionLinkDef=dict(link=link))),[])
  tasks=[dict(id=str(i),descKey='Train Wicket to Level 7',actionLinkDef=dict(link='UNIT_DETAILS?base_id='+base)) for i,base in enumerate(('WICKET','GREEDO'))]
  self.assertEqual(self.plan('Headline',meta=dict(task=tasks),states=[field(1,str(i))+field(3,7) for i in range(2)]),[])
 def test_article_fallback_preserves_characters_whose_real_name_begins_with_the(self):
  rows=self.plan('Train the Dark Trooper to Level 28');self.assertEqual(rows[0]['base'],'DARKTROOPER')
  rows=self.plan('Train The Mandalorian to Level 28');self.assertEqual(rows[0]['base'],'THEMANDALORIAN')

 def test_faction_rarity_lesson_counts_existing_qualified_members(self):
  roster=[dict(definition='ANAKINKNIGHT',stars=7),dict(definition='JEDIKNIGHTCONSULAR',stars=3),dict(definition='OLDBENKENOBI',stars=2),dict(definition='AHSOKATANO',stars=2),dict(definition='MACEWINDU',stars=1),dict(definition='POE',stars=7)]
  rows=self.plan("Promote 5 Jedi to 3 Stars to use in Grand Master Yoda's Journey",roster)
  self.assertEqual({(r['base'],r['kind'],r['target']) for r in rows},{('OLDBENKENOBI','star',3),('AHSOKATANO','star',3),('MACEWINDU','star',3)})
  for unit in roster:unit['stars']=7
  self.assertEqual(self.plan("Promote 5 Jedi to 5 Stars to use in Grand Master Yoda's Journey",roster),[])

 def test_faction_rarity_lesson_unlocks_only_currently_obtainable_missing_member(self):
  roster=[dict(definition=base,stars=3) for base in ('ANAKINKNIGHT','JEDIKNIGHTCONSULAR','OLDBENKENOBI','AHSOKATANO')]
  with patch('unlocks.unlock_quote',return_value=dict(units=[dict(base='MACEWINDU')])) as unlock:
   rows=self.plan("Promote 5 Jedi to 3 Stars to use in Grand Master Yoda's Journey",roster)
  self.assertEqual([(r['base'],r['target']) for r in rows],[('MACEWINDU',3)])
  self.assertIn('MACEWINDU',unlock.call_args.kwargs['bases'])

 def test_rebel_rarity_lesson_excludes_unrelated_units_and_does_not_invent_promotion_actions(self):
  roster=[dict(definition='LUKESKYWALKER',stars=7),dict(definition='PRINCESSLEIA',stars=2),dict(definition='COUNTDOOKU',stars=7)]
  with patch('unlocks.unlock_quote',return_value=dict(units=[])):
   rows=self.plan("Promote 5 Rebels to 3 Stars to use in Emperor Palpatine's Journey",roster)
  self.assertEqual([(r['base'],r['target']) for r in rows],[('PRINCESSLEIA',3)])
  self.assertEqual(self.plan('Promote 5 Units to 7*',roster),[])

 def test_group_training_counts_satisfied_units_and_selects_only_the_missing_number(self):
  roster=[dict(definition='WICKET',level=72),dict(definition='GREEDO',level=70),dict(definition='POE',level=65),dict(definition='CAPITALSTARDESTROYER',level=80)]
  rows=self.plan('Train 2 characters to level 72',roster)
  self.assertEqual([(r['base'],r['target']) for r in rows],[('GREEDO',72)])
  rows=self.plan('Upgrade 1 ships to level 66',roster)
  self.assertEqual(rows,[])
  rows=self.plan('Level 3 characters to level 72',roster)
  self.assertEqual({r['base'] for r in rows},{'GREEDO','POE'})

 def test_mod_unlock_training_lesson_targets_one_character_and_stops_when_qualified(self):
  roster=[dict(definition='WICKET',level=30),dict(definition='GREEDO',level=40),dict(definition='CAPITALSTARDESTROYER',level=60)]
  description='Train a character to Level 50 to qualify them for Mods'
  rows=self.plan(description,roster)
  self.assertEqual([(r['base'],r['kind'],r['target']) for r in rows],[('GREEDO','level',50)])
  roster[1]['level']=50
  self.assertEqual(self.plan(description,roster),[])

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
