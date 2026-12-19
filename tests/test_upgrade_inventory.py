import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import upgrade_inventory as inv
from protocol import field

class UpgradeInventoryTests(unittest.TestCase):
 def test_owned_tokens_are_read_from_native_inventory_fourteen_not_material_counts(self):
  definition=next(iter(inv.DATA['tokens']));initial={5:[field(14,field(1,'owned-token')+field(3,definition))]}
  r=inv.overview(initial,dict(serverTime=1,currencies=[]));self.assertEqual(len(r['lightspeedTokens']),1);self.assertTrue(r['lightspeedTokens'][0]['knownDefinition']);self.assertEqual(r['lightspeedTokens'][0]['id'],'owned-token')
 def test_native_datacron_fields_preserve_level_set_and_pending_roll_state(self):
  definition=next(iter(inv.DATA['templates'].values()));id=definition['id'];set_id=definition['setId']
  initial={77:[field(1,'owned-datacron')+field(2,set_id)+field(3,id)+field(5,b'')+field(5,b'')+field(9,b'')]}
  r=inv.overview(initial,dict(serverTime=1,currencies=[dict(type=40,quantity=120000)]));d=r['datacrons'][0]
  self.assertEqual((d['level'],d['rerollPending'],d['knownDefinition'],r['datacronCurrency']),(2,True,True,120000))
 def test_unknown_or_expired_tokens_are_not_misrepresented_as_known_active(self):
  initial={5:[field(14,field(1,'token')+field(2,500)+field(3,'future-unknown'))]}
  t=inv.overview(initial,dict(serverTime=1000,currencies=[]))['lightspeedTokens'][0];self.assertTrue(t['expired']);self.assertFalse(t['knownDefinition'])
 def test_inspection_sends_no_mutation(self):
  class Session:
   _initial={}
   def account(self):return dict(serverTime=1,currencies=[])
   def rpc(self,*a):raise AssertionError('No mutation')
  _,r=inv.scan(Session(),{},lambda _:None);self.assertEqual(r['lightspeedTokens'],[])
 def test_catalogue_cost_and_token_tables_share_a_content_version(self):
  self.assertEqual(len({r['version'] for r in inv.DATA['sources'].values()}),1);self.assertGreater(len(inv.DATA['tokens']),600)

if __name__=='__main__':unittest.main()
