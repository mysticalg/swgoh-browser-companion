import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import decode,field
from roster_identity import attach


class RosterIdentityTests(unittest.TestCase):
 def initial(self,units):
  return decode(field(2,field(19,123456789))+field(5,b''.join(field(1,field(1,id)+field(2,base)) for id,base in units)))
 def test_same_snapshot_only_and_exact_instance(self):
  profile=dict(allyCode='123456789',roster=[dict(definition='AHSOKATANO'),dict(definition='HANSOLO')])
  self.assertTrue(attach(self.initial([('actual-owned-unit','AHSOKATANO:SEVEN_STAR')]),profile))
  self.assertEqual(profile['roster'][0]['instanceId'],'actual-owned-unit');self.assertNotIn('instanceId',profile['roster'][1])
 def test_mismatched_account_never_attaches(self):
  profile=dict(allyCode='987654321',roster=[dict(definition='AHSOKATANO')]);self.assertFalse(attach(self.initial([('secret-other-unit','AHSOKATANO')]),profile));self.assertNotIn('instanceId',profile['roster'][0])
 def test_ambiguous_or_absent_identity_is_not_fabricated(self):
  for units in [[],[('one','AHSOKATANO'),('two','AHSOKATANO')],[('','AHSOKATANO')]]:
   profile=dict(allyCode='123456789',roster=[dict(definition='AHSOKATANO',instanceId='stale')]);attach(self.initial(units),profile);self.assertNotIn('instanceId',profile['roster'][0])

if __name__=='__main__':unittest.main()
