import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,text
import events

def unit(base,level,stars=3):return field(1,base+'-owned')+field(2,base+':THREE_STAR')+field(8,stars)+field(9,level)+field(19,1)

class LegacyCampaignSquadTests(unittest.TestCase):
 def setUp(self):
  self.entry=dict(combat=1,requirements=[dict(categoryId=['alignment_light'],matchType=2)])
  self.initial={84:[field(1,'ERA11_ROGUEONE')],5:[field(1,unit('MOROFF',35))+field(1,unit('EDRIOTWOTUBES',35))+field(1,unit('OLDBENKENOBI',13))+field(1,unit('ANAKINKNIGHT',9))]}
 def test_standard_campaign_excludes_current_era_units_even_when_they_sort_strongest(self):
  squad=events.event_squad(self.initial,events.legacy_entry(self.initial,self.entry),2)
  bases=[text(decode(c),2).split(':')[0] for c in decode(squad).get(1,[])]
  self.assertEqual(bases,['OLDBENKENOBI','ANAKINKNIGHT'])
 def test_other_event_and_explicit_era_requirements_are_preserved(self):
  self.assertIs(events.legacy_entry({},self.entry),self.entry)
  era=dict(self.entry,requirements=[dict(eraExclusive=True)])
  self.assertIs(events.legacy_entry(self.initial,era),era)
 def test_original_entry_metadata_is_not_modified(self):
  events.legacy_entry(self.initial,self.entry)
  self.assertEqual(len(self.entry['requirements']),1)

if __name__=='__main__':unittest.main()
