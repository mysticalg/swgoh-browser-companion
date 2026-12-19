import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from build_objective_links import add_links

class ObjectiveLinkTests(unittest.TestCase):
 def test_restores_root_link_without_changing_task_links_or_other_metadata(self):
  meta=dict(nameKey='name',descKey='description',type=2,task=[dict(actionLinkDef=dict(link='child'))],claimDisabled=False)
  source=dict(data=[dict(id='quest',nameKey='name',descKey='description',type=2,actionLinkDef=dict(link='SHIP_PVE',type=1))])
  updated=add_links({'quest':meta},source)['quest']
  self.assertEqual(updated['actionLinkDef'],dict(link='SHIP_PVE',type=1));self.assertEqual(updated['task'],meta['task']);self.assertFalse(updated['claimDisabled']);self.assertNotIn('actionLinkDef',meta)
 def test_mismatched_native_source_fails_before_writing_catalogue(self):
  meta=dict(nameKey='name',descKey='description',type=2)
  for source in (dict(data=[]),dict(data=[dict(id='quest',nameKey='changed',descKey='description',type=2)])):
   with self.subTest(source=source),self.assertRaises(ValueError):add_links({'quest':meta},source)

if __name__=='__main__':unittest.main()
