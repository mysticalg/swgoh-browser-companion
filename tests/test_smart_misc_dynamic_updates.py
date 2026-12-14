"""Exact native miscellaneous dynamic updates preserve unrelated state."""
import copy,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import decode,field,first,text
import smart_dynamic_updates as updates

class MiscDynamicUpdateTests(unittest.TestCase):
 def test_game_events_replace_the_named_event_only(self):
  old=field(1,'event-a')+field(12,1);other=field(1,'event-b')+field(12,2);new=field(1,'event-a')+field(12,3)
  data={13:[old,other]};self.assertTrue(updates.apply(data,5,{1:[new]}));self.assertEqual(data[13],[new,other])
 def test_seasons_use_composite_identity_and_both_removal_forms(self):
  def season(instance,points=10,remove=0):return field(1,'season')+field(2,instance)+field(8,points)+field(12,remove)
  data={57:[season('old'),season('current'),season('remove')]};new=season('current',20)
  updates.apply(data,12,{1:[new,season('remove',remove=1)],2:[field(1,'season')+field(2,'old')]})
  self.assertEqual(data[57],[new])
 def test_player_rating_preserves_other_nested_rank_fields(self):
  data={75:[field(1,field(1,123))+field(2,field(1,'league')+field(2,2))]}
  updates.apply(data,14,{2:[field(2,3)]});rating=decode(data[75][0])
  self.assertEqual(first(decode(rating[1][0]),1),123);self.assertEqual(text(decode(rating[2][0]),1),'league');self.assertEqual(first(decode(rating[2][0]),2),3)
 def test_defense_capacity_wrapper_preserves_squads_and_other_zones(self):
  squad=field(1,'squad');zone=field(1,1)+field(2,squad)+field(3,2);other=field(1,2)+field(3,1)
  unrelated=field(1,'other')+field(2,field(1,1)+field(3,10))
  data={76:[field(1,'config')+field(2,zone)+field(2,other),unrelated]}
  updates.apply(data,15,{1:[field(1,'config')+field(2,field(1,1)+field(2,3))]})
  defense=decode(data[76][0]);zones={first(decode(raw),1):decode(raw) for raw in defense[2]}
  self.assertEqual(zones[1][2],[squad]);self.assertEqual(first(zones[1],3),3);self.assertEqual(first(zones[2],3),1)
  self.assertEqual(data[76][1],unrelated)
 def test_datacron_expiration_removes_only_range_and_applies_refund_delta_once(self):
  data={77:[field(1,'old')+field(2,1),field(1,'expired')+field(2,2),field(1,'new')+field(2,4)],5:[field(9,field(1,40)+field(2,100))]}
  delta=field(1,field(1,field(1,40)+field(2,25)))
  updates.apply(data,16,{1:[2],2:[3],3:[delta]})
  self.assertEqual([text(decode(raw),1) for raw in data[77]],['old','new'])
  wallet=decode(decode(data[5][0])[9][0]);self.assertEqual(first(wallet,2),125)
 def test_expiration_with_energy_bonus_is_rejected_atomically(self):
  data={77:[field(1,'expired')+field(2,2)],5:[b'']};before=copy.deepcopy(data)
  delta=field(1,field(15,field(1,1)+field(2,20)))
  with self.assertRaisesRegex(ValueError,'energy bonus'):updates.apply(data,16,{1:[2],2:[2],3:[delta]})
  self.assertEqual(data,before)
 def test_unsupported_or_invalid_push_never_partially_updates_the_account(self):
  data={13:[field(1,'event')],5:[b'']};before=copy.deepcopy(data)
  self.assertFalse(updates.apply(data,18,{1:[b''] }));self.assertEqual(data,before)
  for kind,update in ((5,{1:[field(1,'new')],99:[1]}),(12,{1:[field(8,10)]}),(15,{1:[field(1,'cfg')+field(2,field(1,1)+field(2,2))+field(2,field(1,1)+field(2,3))]}),(16,{1:[3],2:[2]})):
   with self.subTest(kind=kind):
    with self.assertRaises(ValueError):updates.apply(data,kind,update)
    self.assertEqual(data,before)

if __name__=='__main__':unittest.main()
