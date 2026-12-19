import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import native_effects as ne
from protocol import field

class NativeEffectTests(unittest.TestCase):
 def test_owned_skill_tier_not_maximum_description_selects_effect(self):
  ability=dict(unit='UNIT',skill='skill',ability='special',name='Real skill',descriptions=['Deal damage.','Deal damage and inflict Armor Shred for the rest of the battle.'])
  profile=dict(roster=[dict(definition='UNIT',level=60)])
  def initial(rank):return {5:[field(1,field(2,'UNIT:FOUR_STAR')+field(16,field(1,'skill')+field(2,rank)))]}
  with patch.object(ne,'DATA',{'abilities':[ability]}),patch.object(ne,'UNITS',{'UNIT':{'type':1}}):
   self.assertEqual(ne.options(initial(0),profile),[])
   row=ne.options(initial(1),profile)[0]
   self.assertEqual(row['effects'],['armorshred_effect']);self.assertEqual(row['displayRank'],2)
   self.assertIn('inflict Armor Shred',row['description'])
   self.assertEqual(ne.options(initial(9),profile),[])
 def test_unowned_ship_and_missing_skill_do_not_become_candidates(self):
  ability=dict(unit='SHIP',skill='skill',ability='special',name='Ship',descriptions=['Inflict Target Lock for 2 turns.'])
  with patch.object(ne,'DATA',{'abilities':[ability]}),patch.object(ne,'UNITS',{'SHIP':{'type':2}}):
   self.assertEqual(ne.options({},dict(roster=[dict(definition='SHIP',level=85)])),[])
 def test_supported_effect_tags_are_planning_only(self):
  self.assertEqual(ne.effects('Grant all allies Offense Up for 2 turns.'),['offense_up'])
  self.assertEqual(ne.effects('Inflict Target Lock for 3 turns.'),['target_lock'])
  self.assertEqual(ne.effects('Deal Physical damage.'),[])

if __name__=='__main__':unittest.main()
