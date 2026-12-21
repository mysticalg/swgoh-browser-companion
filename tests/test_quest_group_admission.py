"""Squad quests cannot degrade to a win with an unrelated or ship-only roster."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field
import questcombat as combat

DESCRIPTION='Win 10 battles with any Rebel trooper in your squad (any Cassian, Bistan, Cinta, Drogan, Pao, Vel, Hoth Rebel Scout/Soldier, or Scarif Rebel Pathfinder)'
IDENT=field(1,'C01L')+field(2,'M01')+field(3,'N01')+field(4,4)+field(5,'Mi01')

def objective(description=DESCRIPTION):
 return dict(id='ANNIVERSARY_QUEST_5A_1',description=description,current=0,target=10,claimed=False,ready=False,shardRequirements=[],tasks=[])

class GroupAdmission(unittest.TestCase):
 def condition(self,bases,description=DESCRIPTION):
  profile=dict(serverTime=1,roster=[dict(definition=base) for base in bases],energy=[dict(type=1,current=12)])
  initial={62:[field(1,IDENT)+field(2,7)]}
  with patch.object(combat,'overview',return_value=[objective(description)]):return combat.conditions(initial,profile)[0]
 def test_unrelated_rogue_one_character_does_not_qualify_as_a_rebel_trooper(self):
  row=self.condition(['SERGEANTMELSHI'])
  self.assertFalse(row['available']);self.assertIn('unlocked',row['combatReason'])
 def test_a_matching_ship_name_does_not_qualify_as_a_character(self):
  row=self.condition(['UWINGSCARIF'])
  self.assertFalse(row['available']);self.assertIsNone(row['base'])
  bases,_=combat.group_units('any Rebel trooper')
  self.assertNotIn('UWINGSCARIF',bases);self.assertIn('CASSIANANDOR',bases)
 def test_an_owned_qualifying_character_remains_mandatory(self):
  row=self.condition(['CASSIANANDOR','SERGEANTMELSHI'])
  self.assertTrue(row['available'],row);self.assertEqual(row['base'],'CASSIANANDOR')
  self.assertIn('CASSIANANDOR',row['requiredBases'])
 def test_unknown_group_is_an_explicit_blocker(self):
  row=self.condition(['SERGEANTMELSHI'],'Win 10 battles with any Bantha Custodian in your squad')
  self.assertFalse(row['available']);self.assertTrue(row['combatReason'])
 def test_a_missing_squad_constraint_never_reaches_the_battle_selector(self):
  class Session:_initial={62:[field(1,IDENT)+field(2,7)]}
  profile=dict(serverTime=1,energy=[dict(type=1,current=12)])
  condition=dict(kind='squad-win',base=None,requiredBases=[],categoryRequirements=[])
  with patch.object(combat,'event_squad',return_value=b'unrelated squad') as select:
   self.assertIsNone(combat.battle_plan(Session(),profile,condition))
  select.assert_not_called()

if __name__=='__main__':unittest.main()
