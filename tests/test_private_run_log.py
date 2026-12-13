import json,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'));import private_run_log as log
class PrivateRunLogTests(unittest.TestCase):
 def test_private_only_and_allowlisted_observation_without_raw_auth_payloads(self):
  with tempfile.TemporaryDirectory() as temporary:
   root=Path(temporary)
   with patch.object(log,'server_mode',return_value=False),patch.object(log,'data_directory',return_value=root):log.append(dict(id=1,time=1800000000,message='no write'))
   self.assertFalse(list(root.iterdir()))
   with patch.object(log,'server_mode',return_value=True),patch.object(log,'data_directory',return_value=root):
    for i in range(3):log.append(dict(id=i,time=1800000000,message='Battle entry token=synthetic-secret https://invalid.example/?auth=secret',level='info',accountName='Synthetic',request={'token':'secret'}))
   rows=[json.loads(line) for line in next(root.rglob('*.jsonl')).read_text(encoding='utf-8').splitlines()]
   self.assertEqual(len(rows),3);self.assertEqual(len({r['eventId'] for r in rows}),3)
   self.assertNotIn('synthetic-secret',json.dumps(rows));self.assertNotIn('request',rows[0]);self.assertEqual(rows[0]['source'],'companion-observation')
if __name__=='__main__':unittest.main()
