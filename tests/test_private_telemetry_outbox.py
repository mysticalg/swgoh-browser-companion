import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from telemetry_history import TelemetryHistory
from private_journal import PrivateJournal

class PrivateTelemetryOutboxTests(unittest.TestCase):
 def test_durable_files_and_unlimited_server_index(self):
  with tempfile.TemporaryDirectory() as temporary:
   root=Path(temporary);journal=PrivateJournal(root/'logs');history=TelemetryHistory(root/'events.sqlite3',per_account=0,total=0,journal=journal)
   for n in range(12):history.grants('111222333',f'receipt-{n}',[dict(id='gear-a',category='Gear',quantity=2)],1800000000+n)
   self.assertEqual(len(history.history()['events']),12);self.assertEqual(len(journal.read_events('111222333')['events']),12)
   history.close();history=TelemetryHistory(root/'events.sqlite3',per_account=0,total=0,journal=PrivateJournal(root/'logs'))
   self.assertFalse(history.grants('111222333','receipt-0',[dict(id='gear-a',category='Gear',quantity=2)],1800000000))
   self.assertEqual(len(journal.read_events('111222333')['events']),12);history.close()
 def test_append_failure_survives_restart_without_replaying_action(self):
  class Unavailable:
   def append(self,event):raise OSError('Synthetic full disk')
  with tempfile.TemporaryDirectory() as temporary:
   root=Path(temporary);history=TelemetryHistory(root/'events.sqlite3',journal=Unavailable())
   with self.assertRaises(OSError):history.grants('111222333','receipt-a',[dict(id='a',category='Gear',quantity=3)],1800000000)
   history.close();journal=PrivateJournal(root/'logs');reopened=TelemetryHistory(root/'events.sqlite3',journal=journal)
   self.assertEqual(len(reopened.history()['events']),1);self.assertEqual(len(journal.read_events('111222333')['events']),1)
   self.assertEqual(reopened.flush_journal(),0);reopened.close()

if __name__=='__main__':unittest.main()
