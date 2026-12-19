"""Enrollment timing uses native definition values without guessed defaults."""
import json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from build_grand_arena_catalogue import build

class GacCatalogueTimingTests(unittest.TestCase):
 def test_known_zero_and_unknown_durations_remain_distinct(self):
  rows=[dict(id='known',noJoinDuration=30,matchmakingDuration=300),dict(id='zero',noJoinDuration=0),dict(id='absent'),dict(id='invalid',noJoinDuration=-1,matchmakingDuration=True)]
  with tempfile.TemporaryDirectory() as directory:
   source=Path(directory)/'definitions.json';source.write_text(json.dumps(dict(version='fixture',data=rows)))
   maps=build(source)['maps']
  self.assertEqual(maps['known']['noJoinDuration'],30);self.assertEqual(maps['known']['matchmakingDuration'],300)
  self.assertEqual(maps['zero']['noJoinDuration'],0)
  for key in ('absent','invalid'):
   self.assertNotIn('noJoinDuration',maps[key]);self.assertNotIn('matchmakingDuration',maps[key])

if __name__=='__main__':unittest.main()
