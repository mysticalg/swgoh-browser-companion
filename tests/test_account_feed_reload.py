import sys,unittest,importlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import account_balances
class FeedReloadTests(unittest.TestCase):
 def test_summary_reload_retains_confirmed_roster_and_quest_feed_without_install_wrapper(self):
  importlib.reload(account_balances)
  profile=dict(allyCode='111222333',roster=[dict(definition='VADER')],rosterCount=1,snapshotRevision='r1',questToasts=dict(source='confirmed-objectives',complete=True,quests=[]),cantinaUnlockHistory=dict(source='confirmed-owned-additions',events=[]))
  result=account_balances.summary(profile)
  for key in ('roster','rosterCount','snapshotRevision','questToasts','cantinaUnlockHistory'):self.assertEqual(result[key],profile[key])
  result['roster'].clear();self.assertEqual(len(profile['roster']),1)
if __name__=='__main__':unittest.main()
