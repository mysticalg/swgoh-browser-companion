import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from export_roster_models import atomic_json


class ModelPublicationTests(unittest.TestCase):
 def test_windows_reader_lock_keeps_previous_manifest_and_retries_publication(self):
  with tempfile.TemporaryDirectory(prefix='roster-publication-') as directory:
   target=Path(directory)/'manifest.json';target.write_text('{"version": 0}',encoding='utf-8')
   original=Path.replace;attempts=[]
   def replace(path,destination):
    attempts.append(1)
    if len(attempts)<3:
     self.assertEqual(json.loads(target.read_text()),{'version':0})
     raise PermissionError('Simulated Windows HTTP reader')
    return original(path,destination)
   with patch.object(Path,'replace',replace),patch('export_roster_models.time.sleep'):
    atomic_json(target,{'version':1,'models':{}})
   self.assertEqual(len(attempts),3)
   self.assertEqual(json.loads(target.read_text()),{'version':1,'models':{}})


if __name__=='__main__':unittest.main()
