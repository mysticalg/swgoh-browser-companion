import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
import events

def roster(stars=4,pilot=True,ships=5):
 units=[field(1,'cap')+field(2,'CAP:FOUR_STAR')+field(8,stars)+field(9,85)]
 units.extend(field(1,'ship'+str(i))+field(2,'S'+str(i)+':FOUR_STAR')+field(8,stars)+field(9,85) for i in range(ships))
 if pilot:units.append(field(1,'pilot')+field(2,'PILOT:SEVEN_STAR')+field(8,7)+field(9,85))
 return {5:[b''.join(field(1,u) for u in units)]}
def catalogue():
 return {'CAP':dict(type=2,capital=True,categories=['capital_required'],crew=['PILOT']),**{'S'+str(i):dict(type=2,capital=False,categories=['allowed_ship'],crew=[]) for i in range(7)}}
def rule():return dict(categoryId=['allowed_ship'],commanderCategoryId=['capital_required'],matchType=2,minimumUnitRarity=4,maximumAllowedUnitQuantity=4,minimumRequiredUnitQuantity=4,maximumReinforcement=2,minimumReinforcement=2)
class FleetEventTest(unittest.TestCase):
 def test_fleet_hard_attempt_scope_includes_individual_mission(self):
  mission=dict(campaign='C01SP',map='M04',node='SHPH01',mission='Mi03',difficulty=5,cap='hard')
  initial={33:[field(1,'PVE:C01SP:M04:HARD_DIFF:SHPH01:Mi03')+field(2,5)+field(5,0)]}
  with patch.dict(events.CATALOGUE,{'dailyCaps':{'hard':{'maxActions':5}}}):
   self.assertEqual(events.entry_limit(initial,mission,1)['attemptsUsed'],5)
   self.assertIsNone(events.entry_limit(initial,dict(mission,mission='Mi04'),1))
 def test_four_star_capital_does_not_use_locked_reinforcement_slots(self):
  r=rule();r['maximumReinforcement']=-1
  with patch.object(events,'UNITS',catalogue()):squad=decode(events.event_squad(roster(ships=7),dict(combat=2,requirements=[r]),15))
  self.assertEqual(len(squad[1]),6)
 def test_capital_starters_and_reinforcements_use_native_slots(self):
  with patch.object(events,'UNITS',catalogue()):squad=decode(events.event_squad(roster(),dict(combat=2,requirements=[rule()]),15))
  cells=[decode(c) for c in squad[1]];self.assertEqual([first(c,3) for c in cells],[0,1,2,3,4,5])
  self.assertEqual([first(c,12) for c in cells],[3,1,1,1,5,5]);self.assertEqual(text(cells[0],2),'CAP:FOUR_STAR')
 def test_missing_crew_or_star_requirement_blocks_entry(self):
  with patch.object(events,'UNITS',catalogue()):
   self.assertIsNone(events.event_squad(roster(pilot=False),dict(combat=2,requirements=[rule()]),15))
   self.assertIsNone(events.event_squad(roster(stars=3),dict(combat=2,requirements=[rule()]),15))
 def test_commander_tags_are_distinct_from_regular_ship_tags(self):
  r=rule();r['commanderCategoryId']=['wrong_capital']
  with patch.object(events,'UNITS',catalogue()):self.assertIsNone(events.event_squad(roster(),dict(combat=2,requirements=[r]),15))
 def test_mandatory_reinforcement_stays_in_requested_slot(self):
  r=rule();r['mandatoryRosterUnit']=[dict(id='S4',slot=4)]
  with patch.object(events,'UNITS',catalogue()):squad=decode(events.event_squad(roster(),dict(combat=2,requirements=[r]),15))
  cells={first(decode(c),3):decode(c) for c in squad[1]};self.assertEqual(text(cells[4],2),'S4:FOUR_STAR');self.assertEqual(first(cells[4],12),5)
if __name__=='__main__':unittest.main()
