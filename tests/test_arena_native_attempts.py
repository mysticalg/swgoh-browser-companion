"""Native Arena cap records work without obsolete PvP energy pools."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import arena
from protocol import field


def cap(combat='SQUAD',used=4,end=1000):
 return field(1,'PVP_'+combat+'_DAILY_BATTLE_CAP')+field(2,used)+field(4,end)


class Session:
 def __init__(self,rows=(),energy=()):
  self._initial={1:[b'fixture-self'],33:list(rows)};self.rank=100;self.calls=[]
  self.profile=dict(serverTime=100,energy=list(energy),currencies=[])
 def account(self):return self.profile
 def rpc(self,service,method,payload=b''):
  self.calls.append(method)
  if method=='GetPlayerArenaProfile':return {5:[field(1,1)+field(2,self.rank)+field(3,b'fixture-team'),field(1,2)+field(2,self.rank)+field(3,b'fixture-fleet')]}
  if method=='FindPlayer':return {1:[field(1,'fixture-opponent')]}
  raise AssertionError('Unexpected mutation: '+method)


class ArenaNativeAttemptTests(unittest.TestCase):
 def run_session(self,session):
  def win(*args,**kwargs):session.rank-=1;return session.profile,{}
  with patch.object(arena,'enter_and_report_win',side_effect=win) as submit:
   _,report=arena.run(session,dict(maxBattles=5),lambda _:None)
  return report,submit

 def test_native_squad_cap_without_energy_starts_only_remaining_free_attempt(self):
  session=Session([cap()]);report,submit=self.run_session(session)
  self.assertEqual(submit.call_count,1);self.assertEqual(report['results'][0]['status'],'rank improved')
  self.assertIsNone(report['error'])

 def test_native_fleet_cap_without_energy_also_works(self):
  session=Session([cap('FLEET')]);report,submit=self.run_session(session)
  self.assertEqual(submit.call_count,1)
  self.assertTrue(any(r['activity']=='Fleet Arena' and r['status']=='rank improved' for r in report['results']))

 def test_server_cap_takes_precedence_over_stale_legacy_energy(self):
  session=Session([cap(used=5)],energy=[dict(type=2,current=5)])
  report,submit=self.run_session(session)
  submit.assert_not_called();self.assertEqual(session.calls,[])
  self.assertEqual(report['results'][0]['status'],'waiting')

 def test_missing_counter_does_not_assume_five_free_attempts(self):
  session=Session();report,submit=self.run_session(session)
  submit.assert_not_called();self.assertEqual(session.calls,[])
  self.assertFalse(report['results'][0]['attempts']['counterKnown'])

 def test_legacy_counter_remains_supported(self):
  report,submit=self.run_session(Session(energy=[dict(type=2,current=1)]))
  self.assertEqual(submit.call_count,1);self.assertIsNone(report['error'])

 def test_expired_observed_native_status_has_no_uses_in_current_daily_period(self):
  session=Session([cap(end=99)]);report,submit=self.run_session(session)
  self.assertEqual(submit.call_count,5)

 def test_actual_native_feature_id_is_distinct_from_definition_key(self):
  row=field(1,'PVPFLEET')+field(2,4)+field(4,1000)
  session=Session([row]);report,submit=self.run_session(session)
  self.assertEqual(submit.call_count,1)

 def test_expired_status_milliseconds_and_nonexpiring_status_are_distinct(self):
  profile=dict(serverTime=2000000000,energy=[])
  expired=field(1,'PVPFLEET')+field(2,5)+field(4,1999999999000)
  permanent=expired+field(5,0)
  self.assertEqual(arena.availability({33:[expired]},profile)['fleet']['remaining'],5)
  self.assertEqual(arena.availability({33:[permanent]},profile)['fleet']['remaining'],0)

 def test_duplicate_or_conflicting_cap_cannot_fall_back_to_legacy_energy(self):
  for rows in ([cap(),cap()],[cap(),cap(used=5)],[cap()+field(2,5)]):
   session=Session(rows,energy=[dict(type=2,current=5)]);report,submit=self.run_session(session)
   submit.assert_not_called();self.assertFalse(report['results'][0]['attempts']['counterKnown'])

 def test_explicit_batch_bound_is_honored_for_native_caps(self):
  session=Session([cap(used=0)])
  def win(*args,**kwargs):session.rank-=1;return session.profile,{}
  with patch.object(arena,'enter_and_report_win',side_effect=win) as submit:
   arena.run(session,dict(maxBattles=2),lambda _:None)
  self.assertEqual(submit.call_count,2)

 def test_active_native_cooldown_does_not_spend_a_free_attempt(self):
  session=Session([cap('FLEET',used=1)]);session._initial[31]=[field(1,'PVPFLEET')+field(2,200)]
  report,submit=self.run_session(session);submit.assert_not_called();self.assertEqual(session.calls,[])
  row=next(r for r in report['results'] if r['activity']=='Fleet Arena');self.assertEqual(row['status'],'waiting');self.assertEqual(row['retryAt'],200)

 def test_fleet_daily_respects_the_same_native_cooldown(self):
  import activities,battles
  session=Session([cap('FLEET',used=1)]);session._initial[31]=[field(1,'PVPFLEET')+field(2,200)]
  with patch.object(activities,'remaining',return_value=1),patch.object(battles,'enter_and_retreat') as enter:
   _,rows=activities.run_arena_daily(session)
  enter.assert_not_called();self.assertEqual(session.calls,[]);self.assertEqual(rows[0]['retryAt'],200)

 def test_receipt_backed_cooldown_stops_batch_after_one_verified_win(self):
  session=Session([cap('FLEET',used=1)])
  def win(*args,**kwargs):
   session.rank-=1;session._initial[31]=[field(1,'PVPFLEET')+field(2,200)];return None,{}
  with patch.object(arena,'enter_and_report_win',side_effect=win) as submit:
   _,report=arena.run(session,dict(maxBattles=5),lambda _:None)
  self.assertEqual(submit.call_count,1);self.assertIsNone(report['error'])
  self.assertTrue(any(r.get('retryAt')==200 for r in report['results']))

 def test_expired_and_unrelated_cooldowns_do_not_block_valid_fleet_attempts(self):
  session=Session([cap('FLEET')]);session._initial[31]=[field(1,'PVPFLEET')+field(2,99),field(1,'STORE:FREE')+field(2,200)]
  _,submit=self.run_session(session);self.assertEqual(submit.call_count,1)

 def test_duplicate_or_malformed_native_cooldown_prevents_entry(self):
  timer=field(1,'PVPFLEET')+field(2,200)
  for timers in ([timer,timer],[timer+field(2,300)],[field(1,'PVPFLEET')]):
   session=Session([cap('FLEET')]);session._initial[31]=timers
   report,submit=self.run_session(session);submit.assert_not_called()
   self.assertTrue(any(r['activity']=='Fleet Arena' and r['status']=='blocked' for r in report['results']))

 def test_inspection_only_reads_team_and_counter_evidence(self):
  session=Session([cap()]);_,result=arena.inspect_attempts(session,{},lambda _:None)
  self.assertEqual(session.calls,['GetPlayerArenaProfile'])
  self.assertEqual(result['battles'],0);self.assertEqual(result['crystalsSpent'],0)
  self.assertEqual(result['attempts']['squad']['remaining'],1)


if __name__=='__main__':unittest.main()
