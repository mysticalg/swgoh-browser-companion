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
