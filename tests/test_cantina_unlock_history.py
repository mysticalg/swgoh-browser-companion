import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from cantina_unlock_history import CantinaUnlockHistory

class UnlockHistoryTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'history.sqlite3';self.characters={'VADER','AHSOKATANO','JEDIKNIGHTCONSULAR',*('CHAR'+str(i) for i in range(7))};self.history=CantinaUnlockHistory(self.path,self.characters)
 def tearDown(self):self.tmp.cleanup()
 def sample(self,definitions=('VADER',),revision='r1',at=100,code='111222333',**extra):
  return dict(allyCode=code,roster=[dict(definition=d) for d in definitions],rosterCount=len(definitions),snapshotRevision=revision,syncedAt=at,**extra)
 def test_baseline_is_not_unlock_history_and_reload_preserves_additions(self):
  self.assertEqual(self.history.observe(self.sample())['events'],[])
  result=self.history.observe(self.sample(('VADER','AHSOKATANO'),'r2',101))
  self.assertEqual([e['definition'] for e in result['events']],['AHSOKATANO'])
  self.assertEqual(result['events'][0]['observedAt'],101)
  reloaded=CantinaUnlockHistory(self.path,self.characters)
  self.assertEqual(reloaded.observe(self.sample(('VADER','AHSOKATANO'),'r2',101)),result)
 def test_replay_old_revision_out_of_order_and_reappearance_do_not_add(self):
  self.history.observe(self.sample())
  added=self.history.observe(self.sample(('VADER','AHSOKATANO'),'r2',110))
  for sample in [self.sample(('VADER','JEDIKNIGHTCONSULAR'),'r1',120),self.sample(('VADER','JEDIKNIGHTCONSULAR'),'old',90),self.sample(('VADER',),'r3',111),self.sample(('VADER','AHSOKATANO'),'r4',112)]:
   self.assertEqual(self.history.observe(sample)['events'],added['events'])
 def test_partial_missing_empty_and_invalid_samples_do_not_establish_baseline(self):
  for patch in [dict(rosterCount=2),dict(roster=None),dict(rosterPartial=True),dict(snapshotRevision=''),dict(syncedAt=float('nan')),dict(roster=[]),dict(inspectionCached=True),dict(roster=[dict(definition='VADER'),dict(definition='VADER')],rosterCount=2)]:
   self.assertIsNone(self.history.observe({**self.sample(),**patch}))
  self.assertEqual(self.history.observe(self.sample(('VADER','AHSOKATANO')))['events'],[])
 def test_accounts_and_latest_five_order_are_independent(self):
  definitions=['VADER'];self.history.observe(self.sample(definitions))
  for i in range(7):
   definitions.append('CHAR'+str(i));result=self.history.observe(self.sample(definitions,'r'+str(i+2),101+i))
  self.assertEqual([e['definition'] for e in result['events']],['CHAR6','CHAR5','CHAR4','CHAR3','CHAR2'])
  self.assertEqual(self.history.observe(self.sample(definitions,code='444555666'))['events'],[])
  self.assertEqual(self.history.observe(self.sample(definitions,'r8',107))['events'],result['events'])
 def test_ships_do_not_displace_recent_character_events(self):
  self.history.observe(self.sample())
  first=self.history.observe(self.sample(('VADER','AHSOKATANO'),'r2',101))
  ships=['SHIP'+str(i) for i in range(6)]
  self.assertEqual(self.history.observe(self.sample(['VADER','AHSOKATANO',*ships],'r3',102))['events'],first['events'])
 def test_partial_sample_between_complete_reads_cannot_invent_unlocks(self):
  self.history.observe(self.sample(('VADER','AHSOKATANO')))
  self.assertIsNone(self.history.observe({**self.sample(('VADER',),'partial',101),'rosterCount':2}))
  result=self.history.observe(self.sample(('VADER','AHSOKATANO','JEDIKNIGHTCONSULAR'),'r2',102))
  self.assertEqual([e['definition'] for e in result['events']],['JEDIKNIGHTCONSULAR'])

if __name__=='__main__':unittest.main()
