import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field
import quest_toast_feed as feed

class Fake:
 def __init__(self):self._initial={21:[field(1,'quest')+field(2,3)+field(3,10)+field(5,123)],5:[b''],83:[]}
 def rpc(self,*args):raise AssertionError('No RPC permitted')
class Tests(unittest.TestCase):
 def profile(self,revision='epoch:1'):return dict(allyCode='111222333',snapshotRevision=revision,syncedAt=100,serverTime=100)
 def test_complete_feed_keeps_claim_gate_nested_identity_and_expiry_without_rpc(self):
  s=Fake();rows=[dict(id='quest',name='Quest',description='Battle',current=3,target=10,ready=False,claimed=False,claimBlocked='Pass required',passGated=True,tasks=[dict(id='child',current=0,target=3)])]
  with patch('objectives.overview',return_value=rows) as overview:
   profile=self.profile();value=feed.attach(s,profile)
  self.assertEqual(value['source'],'confirmed-objectives');self.assertEqual(value['allyCode'],profile['allyCode']);self.assertEqual(value['quests'][0]['expiresAt'],123);self.assertTrue(value['quests'][0]['passGated']);self.assertEqual(value['quests'][0]['tasks'][0]['parentId'],'quest');overview.assert_called_once()
 def test_cached_rows_reuse_metadata_work_but_keep_fresh_revision_and_copies(self):
  s=Fake()
  with patch('objectives.overview',return_value=[dict(id='quest',current=3,target=10)]) as overview:
   first=feed.attach(s,self.profile());first['quests'][0]['current']=999
   second=feed.attach(s,self.profile('epoch:2'))
   self.assertEqual(overview.call_count,1);self.assertEqual(second['quests'][0]['current'],3);self.assertEqual(second['revision'],'epoch:2')
   s._initial[21]=[field(1,'quest')+field(2,4)+field(3,10)];feed.attach(s,self.profile('epoch:3'));self.assertEqual(overview.call_count,2)
 def test_missing_partial_malformed_state_never_looks_like_empty_or_breaks_job(self):
  s=Fake();s._initial.pop(21);self.assertIsNone(feed.attach(s,self.profile()))
  s=Fake();s._initial[21]=[object()];self.assertIsNone(feed.attach(s,self.profile()))
  with patch('objectives.overview',side_effect=RuntimeError('UI-only error')):self.assertIsNone(feed.attach(Fake(),self.profile()))
  profile=self.profile();profile['syncedAt']=float('nan');self.assertIsNone(feed.attach(Fake(),profile))
if __name__=='__main__':unittest.main()
