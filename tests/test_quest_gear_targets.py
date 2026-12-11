import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import objectives,questcombat
from events import UNITS
from protocol import field

def targets(description,roster):
 initial={21:[field(1,'quest')+field(2,0)+field(3,12)]}
 meta=dict(descKey=description,task=[])
 with patch.dict(objectives.DATA,{'quest':meta}),patch.object(objectives,'localize',side_effect=lambda text:text),patch('journeys.prerequisite_targets',return_value=[]):
  return objectives.upgrade_targets(initial,dict(serverTime=1,roster=roster))

class QuestGearTargetTests(unittest.TestCase):
 def test_general_investment_wordings_count_existing_qualified_characters(self):
  roster=[dict(definition='COUNTDOOKU',gear=10,level=85,stars=7),dict(definition='ANAKINKNIGHT',gear=9,level=80,stars=7),dict(definition='JEDIKNIGHTCONSULAR',gear=8,level=75,stars=7),dict(definition='AHSOKATANO',gear=7,level=70,stars=6),dict(definition='REY',gear=6,level=60,stars=5),dict(definition='KYLORENUNMASKED',gear=5,level=50,stars=4),dict(definition='SITHINFILTRATOR',gear=13,level=85,stars=7)]
  for description in ('Power up 5 Characters to Gear tier X','Reach Gear X with 5 Characters','Power up 5 Characters to Gear 10.','Get 5 Characters to Gear tier X'):
   rows=targets(description,roster)
   self.assertEqual({r['base'] for r in rows},{'ANAKINKNIGHT','JEDIKNIGHTCONSULAR','AHSOKATANO','REY'});self.assertTrue(all(r['target']==10 for r in rows))
 def test_completed_investment_does_not_prepare_extra_characters(self):
  roster=[dict(definition=base,gear=4,level=40,stars=4) for base in ('COUNTDOOKU','ANAKINKNIGHT','JEDIKNIGHTCONSULAR','AHSOKATANO','REY')]+[dict(definition='KYLORENUNMASKED',gear=1,level=1,stars=1)]
  self.assertEqual(targets('Power up 5 Characters to Gear tier IV',roster),[])
 def test_alignment_training_counts_only_matching_characters_and_keeps_qualified_members(self):
  roster=[dict(definition='COUNTDOOKU',level=25),dict(definition='VADER',level=20),dict(definition='DARKTROOPER',level=1),dict(definition='ANAKINKNIGHT',level=36),dict(definition='SITHINFILTRATOR',level=36)]
  rows=targets('Train 3 Dark Side Characters to level 25',roster)
  self.assertEqual({r['base'] for r in rows},{'VADER','DARKTROOPER'});self.assertTrue(all(r['kind']=='level' and r['target']==25 for r in rows))
  self.assertEqual(targets('Train 1 Light Side character to level 33',roster),[])
 def test_invalid_tiers_counts_and_unsupported_ship_wording_do_not_upgrade(self):
  roster=[dict(definition='COUNTDOOKU',gear=1,level=85,stars=7)]
  for description in ('Power up 0 Characters to Gear tier IV','Reach Gear XIV with 5 Characters','Reach Gear X with 5 Ships'):
   self.assertEqual(targets(description,roster),[])
 def test_native_raid_and_hyperdrive_gear_descriptions_produce_correct_targets(self):
  roster=[dict(definition='COUNTDOOKU',gear=1,level=85,stars=7)]
  for id,tier in [('Guild_Rancor_Tier_1',4),('Guild_Rancor_Tier_6',9),('Hyperdrive_Bundle_Quest_CharacterGear10_005',10),('Hyperdrive_Bundle_Quest_CharacterGear12_005',12)]:
   initial={21:[field(1,id)+field(3,5)]}
   rows=objectives.upgrade_targets(initial,dict(serverTime=1,roster=roster),include_journeys=False)
   self.assertEqual([(r['base'],r['target']) for r in rows],[('COUNTDOOKU',tier)])
 def test_gear_tier_word_is_optional_in_native_achievement_descriptions(self):
  for description in ('Get Count Dooku to Gear XII','Get Count Dooku to Gear tier XII'):
   with self.subTest(description=description):
    rows=targets(description,[dict(definition='COUNTDOOKU',gear=8)])
    self.assertEqual([(r['base'],r['kind'],r['target']) for r in rows],[('COUNTDOOKU','gear',12)])
 def test_faction_count_uses_native_categories_and_prefers_closest_owned_characters(self):
  bases,_=questcombat.group_units('Sith')
  characters=[base for base in bases if UNITS.get(base,{}).get('type')==1][:7]
  ships=[base for base in bases if UNITS.get(base,{}).get('type')==2]
  roster=[dict(definition=base,gear=index+1,level=85,stars=7) for index,base in enumerate(characters)]
  roster.extend(dict(definition=base,gear=13,level=85,stars=7) for base in ships)
  result=targets('Get 5 Sith to Gear tier XII',roster)
  self.assertEqual({r['base'] for r in result},set(characters[-5:]))
  self.assertTrue(all(r['kind']=='gear' and r['target']==12 for r in result))
 def test_jedi_and_rebels_wordings_work_and_unknown_faction_is_ignored(self):
  roster=[dict(definition=base,gear=1,level=50,stars=3) for base in ('JEDIKNIGHTCONSULAR','ANAKINKNIGHT','COUNTDOOKU','LUKESKYWALKER','PRINCESSLEIA')]
  for description,expected in (('Get 10 Jedi to Gear tier XII',{'ANAKINKNIGHT','JEDIKNIGHTCONSULAR'}),('Get 5 Rebels characters to Gear tier XII',{'LUKESKYWALKER','PRINCESSLEIA'}),('Get 5 invented characters to Gear tier XII',set())):
   with self.subTest(description=description):
    self.assertEqual({r['base'] for r in targets(description,roster)},expected)

if __name__=='__main__':unittest.main()
