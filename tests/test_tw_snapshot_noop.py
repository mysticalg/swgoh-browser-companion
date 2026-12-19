import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode
import territory_war_enrollment as tw
import test_territory_war_enrollment as enrollment
from test_territory_war_enrollment import Fixture,events,status,NOW,PLAYER,NativeTWFixture,NATIVE_NOW

def future_event(display_start,*,duplicate=False):
 instance=field(1,'future-instance')+field(2,NOW+300000)+field(3,NOW+400000)
 if display_start is not None:instance+=field(4,display_start)
 if duplicate:instance+=field(4,display_start)
 return field(1,'future-event')+field(7,8)+field(12,2)+field(10,instance)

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

 def test_joined_current_and_future_without_map_skip_both_remote_lookups(self):
  session=self.fixture();session._initial[13].append(future_event(NOW+3600))
  with patch.object(tw.time,'time',return_value=NOW):_,result=tw.run(session,{})
  self.assertEqual(session.calls,[])
  self.assertEqual([r['status'] for r in result['results']],['already joined','blocked'])
  self.assertEqual(result['results'][1]['reason'],tw.NOT_VISIBLE)
  self.assertTrue(all(r['source']=='fresh account snapshot' for r in result['results']))

 def test_future_only_instance_is_positive_evidence_without_map_status(self):
  session=self.fixture(False);session._initial[13]=[future_event(NOW+3600)];session._initial.pop(52)
  with patch.object(tw.time,'time',return_value=NOW):_,result=tw.run(session,{})
  self.assertEqual(session.calls,[]);self.assertEqual(result['results'][0]['reason'],tw.NOT_VISIBLE)

 def test_open_current_war_still_joins_even_with_a_hidden_future_instance(self):
  session=self.fixture(False);session._initial[13].append(future_event(NOW+3600))
  with patch.object(tw.time,'time',return_value=NOW):_,result=tw.run(session,{})
  self.assertEqual(result['results'][0]['status'],'joined')
  self.assertEqual([method for _,method,_ in session.calls].count('JoinTerritoryEvent'),1)

 def test_native_tolerance_boundary_and_unknown_display_start_use_fresh_checks(self):
  for display,duplicate in ((NOW+60,False),(NOW+59,False),(None,False),(0,False),(b'unknown',False),(NOW+3600,True)):
   with self.subTest(display=display,duplicate=duplicate):
    session=self.fixture();session._initial[13].append(future_event(display,duplicate=duplicate))
    with patch.object(tw.time,'time',return_value=NOW):tw.run(session,{})
    self.assertEqual(session.calls[0][1],'GetEvents')

 def test_snapshot_elapsed_or_newer_server_clock_cannot_skip_an_opening(self):
  for age,newer in ((1,NOW),(0,NOW+1)):
   session=self.fixture();session._initial[13].append(future_event(NOW+61))
   session.account=lambda:dict(serverTime=NOW,syncedAt=NOW-age,level=85)
   session.server_time=newer
   with patch.object(tw.time,'time',return_value=NOW):tw.run(session,{})
   self.assertEqual(session.calls[0][1],'GetEvents')

 def test_millisecond_display_time_uses_the_native_seconds_clock(self):
  instance=decode(decode(future_event(1797290000000))[10][0])
  self.assertTrue(tw.not_yet_visible(instance,1797289900))
  self.assertFalse(tw.not_yet_visible(instance,1797289940))

 def test_exact_own_participation_needs_no_known_definition(self):
  session=self.fixture();session._initial[52]=[field(1,'event:instance')+field(2,'new-native-map')+field(11,field(1,PLAYER))]
  with patch.object(tw.time,'time',return_value=NOW):_,result=tw.run(session,{})
  self.assertEqual(session.calls,[]);self.assertEqual(result['results'][0]['status'],'already joined')

 def test_smart_joined_plus_future_still_uses_two_snapshots_and_runs_dailies(self):
  session=NativeTWFixture();session.joined=True;original=session.initial
  def initial():
   held=original();held[13]=events(True,deadline=NATIVE_NOW+100)[1]+[field(1,'future-event')+field(7,8)+field(12,2)+field(10,field(1,'future-instance')+field(2,NATIVE_NOW+300000)+field(3,NATIVE_NOW+400000)+field(4,NATIVE_NOW+3600))];return held
  session.initial=initial
  _,result=enrollment.SmartEnrollmentTests().run_smart(session)
  self.assertIsNone(result['error'],result);self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(result['snapshotStats']['fallbacks'],0);self.assertIn('DAILY',session.calls)
  for method in ('GetEvents','GetTerritoryMapStatuses','JoinTerritoryEvent'):self.assertNotIn(method,session.calls)

if __name__=='__main__':unittest.main()
