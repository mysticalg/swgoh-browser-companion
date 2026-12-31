"""Pending manual work stays visible even after a long run's terminal history."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import live_controls

class PublicCommandHistoryTests(unittest.TestCase):
 def test_queued_and_running_commands_survive_more_than_fifty_later_results(self):
  rows=[dict(id='queued-guild',allyCode='111222333',kind='guild.manage',status='queued'),
        dict(id='running-view',allyCode='444555666',kind='guild.view',status='running')]
  rows += [dict(id='finished-'+str(i),allyCode='777888999',kind='refresh',status='finished')for i in range(70)]
  with patch.object(live_controls,'_rows',rows):
   result=live_controls.public();ids=[r['id']for r in result['commands']]
  self.assertEqual(ids[:2],['queued-guild','running-view']);self.assertEqual(len(ids),52)
  self.assertNotIn('finished-0',ids);self.assertEqual(ids[-1],'finished-69')
  result['commands'][0]['status']='cancelled'
  self.assertEqual(rows[0]['status'],'queued')

if __name__=='__main__':unittest.main()
