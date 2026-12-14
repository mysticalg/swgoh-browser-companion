import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field
import territory_war_enrollment as tw
from test_territory_war_enrollment import Fixture,events,status,NOW,PLAYER

class SnapshotNoopTests(unittest.TestCase):
 def fixture(self,joined=True,round=0):
  session=Fixture();session.joined=joined;session.options['round']=round
  session._initial[13]=events()[1];session._initial[52]=[status(joined,round=round)]
  session.account=lambda:dict(serverTime=NOW,syncedAt=NOW,level=85)
  return session
 def test_fresh_exact_joined_or_closed_snapshot_sends_no_lookup_or_mutation(self):
  for joined,round in ((True,0),(False,1)):
   session=self.fixture(joined,round)
   with patch.object(tw.time,'time',return_value=NOW):_,result=tw.run(session,{})
   self.assertEqual(session.calls,[]);self.assertEqual(result['results'][0]['source'],'fresh account snapshot')
 def test_explicit_absence_generic_join_and_open_state_require_fresh_lookup(self):
  for mode in ('events','map','generic','open','stale','ambiguous','missingEnd'):
   session=self.fixture(False)
   if mode=='events':session._initial.pop(13)
   elif mode=='map':session._initial.pop(52)
   elif mode=='generic':session._initial[13]=events(joined=True)[1]
   elif mode=='stale':session.account=lambda:dict(serverTime=NOW,syncedAt=NOW-301,level=85)
   elif mode=='ambiguous':session._initial[52].append(status(True))
   elif mode=='missingEnd':session._initial[13]=[field(1,'event')+field(7,8)+field(10,field(1,'instance'))]
   with patch.object(tw.time,'time',return_value=NOW):tw.run(session,{})
   self.assertEqual(session.calls[0][1],'GetEvents',mode)
 def test_expired_events_and_disagreeing_guild_status_fail_closed_to_lookup(self):
  session=self.fixture();session._initial[13]=[field(1,'event')+field(7,8)+field(10,field(1,'instance')+field(2,1)+field(3,2))]
  with patch.object(tw.time,'time',return_value=NOW):self.assertIsNone(tw.snapshot_noop(session,session.account(),PLAYER))
  session=self.fixture();session._initial[40]=[field(1,field(1,'guild'))+field(11,status(False))]
  with patch.object(tw.time,'time',return_value=NOW):self.assertIsNone(tw.snapshot_noop(session,session.account(),PLAYER))

if __name__=='__main__':unittest.main()
