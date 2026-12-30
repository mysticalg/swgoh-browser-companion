"""Inspection captures native mod structure without any game mutation."""
import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from test_mod_management import Session,mod
import modmanage as manage
from protocol import field

class ModAudit(unittest.TestCase):
 def test_diagnostic_mode_reads_once_and_never_equips_sells_claims_or_levels(self):
  account=Session()
  with tempfile.TemporaryDirectory() as folder,patch('runtime_config.data_directory',return_value=Path(folder)),patch.object(manage,'equip_quote',return_value=None):
   _,result=manage.run(account,{'diagnose':True},lambda _:None)
   self.assertIsNone(result['error']);self.assertEqual(account.calls,[])
   audit=result['modAudit'];self.assertTrue(audit['inventoryReadable']);self.assertEqual(audit['duplicateIdentities'],0)
   record=json.loads(Path(audit['captureFile']).read_text());self.assertEqual(set(record),{'schema','kind','profile','inventory','diagnostics'})
 def test_duplicate_inventory_and_owner_records_are_retained_for_inspection(self):
  account=Session();account._initial[5][0]+=field(13,mod('good','good'))
  with tempfile.TemporaryDirectory() as folder,patch('runtime_config.data_directory',return_value=Path(folder)):
   _,result=manage.run(account,{'diagnose':True},lambda _:None)
   self.assertFalse(result['modAudit']['inventoryReadable']);self.assertEqual(result['modAudit']['duplicateIdentities'],1)
   self.assertIn('duplicate mod identity',result['modAudit']['reason']);self.assertEqual(account.calls,[])
