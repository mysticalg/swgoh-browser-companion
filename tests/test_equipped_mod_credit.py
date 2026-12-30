"""Native StatMod credits must preserve equipped ownership and unique identities."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import smart_snapshot as snapshot,modmanage
from protocol import decode,field,first,text

def mod(identity='mod',level=1,definition='old'):
 return field(1,identity)+field(2,definition)+field(4,level)+field(5,1)

class EquippedModCredit(unittest.TestCase):
 def initial(self,bag=False):
  unit=field(1,'owner')+field(2,'UNIT:SEVEN_STAR')+field(9,85)+field(21,mod())
  return {5:[field(1,unit)+(field(13,mod()) if bag else b'')]}
 def test_level_credit_updates_the_equipped_record_without_adding_a_bag_copy(self):
  initial=self.initial();snapshot.inventory_delta(initial,field(1,field(16,mod(level=3))))
  inventory=modmanage.inventory(initial);self.assertEqual(len(inventory),1)
  record,owner=inventory['mod'];self.assertEqual(owner,'owner');self.assertEqual(first(record,4),3)
  self.assertFalse(decode(initial[5][0]).get(13))
  issues=[];self.assertTrue(snapshot._check_reviewed_mods(initial,initial,{'mod'},lambda *args:issues.append(args)));self.assertEqual(issues,[])
 def test_slice_credit_can_change_definition_without_losing_its_owner(self):
  initial=self.initial();snapshot.inventory_delta(initial,field(1,field(16,mod(level=15,definition='six-dot'))))
  record,owner=modmanage.inventory(initial)['mod'];self.assertEqual((text(record,2),owner),('six-dot','owner'))
 def test_new_mod_credits_still_enter_the_bag(self):
  initial=self.initial();snapshot.inventory_delta(initial,field(1,field(16,mod('new'))))
  records=modmanage.inventory(initial);self.assertEqual(set(records),{'mod','new'});self.assertIsNone(records['new'][1])
 def test_existing_bag_mod_keeps_bag_ownership_when_leveled(self):
  initial={5:[field(13,mod())]};snapshot.inventory_delta(initial,field(1,field(16,mod(level=6))))
  record,owner=modmanage.inventory(initial)['mod'];self.assertIsNone(owner);self.assertEqual(first(record,4),6)
 def test_ambiguous_bag_and_equipped_duplicates_are_never_silently_repaired(self):
  with self.assertRaisesRegex(ValueError,'Ambiguous credited mod ownership'):
   snapshot.inventory_delta(self.initial(bag=True),field(1,field(16,mod(level=3))))
