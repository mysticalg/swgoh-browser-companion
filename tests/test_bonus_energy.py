"""Offline native windows, all-alt wakeups and durable no-replay receipts."""
import copy,json,sys,tempfile,threading,unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import protocol,bonus_energy as energy,bonus_energy_watcher as watcher,free_rewards,job_control
from protocol import field,decode,first

DAY=1798588800
CODE='123456789'


def initial(level=85,offset=0,kinds=(1,3,5,6),last=None,code=CODE):
 p=field(19,int(code))+field(3,level)+field(23,(offset<<1)^(offset>>63))
 p+=b''.join(field(4,field(1,k)+field(2,DAY)+field(3,144)+field(4,360)) for k in kinds)
 p+=b''.join(field(34,field(1,k)+field(2,t)) for k,t in (last or {}).items())
 return {2:[p]}


def ready(data,now,definitions=None):
 return [r for r in energy.windows(data,definitions or free_rewards.CATALOGUE['energy'],now) if r['start']<=now<r['end']]


class NativeWindowTests(unittest.TestCase):
 def test_real_midday_definition_grants_the_three_screenshot_pools(self):
  rows=ready(initial(),DAY+12*3600)
  self.assertEqual({r['type']:r['amount'] for r in rows},{1:45,5:45,6:45})
  plans=[r for r in free_rewards.plan(initial(),DAY+12*3600) if r['category']=='Bonus energy']
  self.assertEqual({first(decode(r['payload']),1) for r in plans},{1,5,6})
  self.assertTrue(all((r['service'],r['method'])==('PlayerRpc','ClaimEnergyReward') for r in plans))

 def test_native_minimum_and_maximum_levels_are_inclusive(self):
  for level,expected in ((1,{1}),(7,{1}),(8,{1,5}),(49,{1,5}),(50,{1,5,6}),(85,{1,5,6}),(86,{1,5})):
   self.assertEqual({r['type'] for r in ready(initial(level),DAY+12*3600)},expected)
  self.assertEqual({r['type'] for r in ready(initial(59),DAY+18*3600)},{1})
  self.assertEqual({r['type'] for r in ready(initial(60),DAY+18*3600)},{1,3})

 def test_unowned_energy_is_never_claimed_even_at_high_level(self):
  self.assertEqual({r['type'] for r in ready(initial(kinds=(1,)),DAY+12*3600)},{1})
  self.assertEqual(energy.windows({},free_rewards.CATALOGUE['energy'],DAY+12*3600),[])

 def test_unknown_and_negated_requirements_fail_closed(self):
  definition=copy.deepcopy(next(r for r in free_rewards.CATALOGUE['energy'] if r['energyType']==5))
  for mutation in ({'type':999},{'negate':True},{'rosterUnitType':99},{'dateParam':'1'},{'id':'unknown'}):
   item=copy.deepcopy(definition);item['showRequirement']['requirementItem'][0].update(mutation)
   self.assertEqual(ready(initial(),DAY+12*3600,[item]),[])
  definition['showRequirement']['evalType']=2
  self.assertEqual(ready(initial(),DAY+12*3600,[definition]),[])

 def test_native_windows_are_half_open_and_late_checks_catch_up(self):
  for hour,expected in ((11.999,0),(12,3),(13.999,3),(14,0),(18,2),(20,0),(21,1),(23,0)):
   self.assertEqual(len(ready(initial(),DAY+hour*3600)),expected)

 def test_offsets_both_signs_and_half_hour_zones_use_account_local_noon(self):
  for offset in (-720,-330,0,330,840):
   start=DAY+12*3600-offset*60
   rows=ready(initial(offset=offset),start)
   self.assertEqual({r['start'] for r in rows},{start})
   self.assertEqual({r['type'] for r in rows},{1,5,6})

 def test_window_spanning_local_midnight_keeps_its_original_claim_key(self):
  definition={'energyType':1,'instance':[dict(type=1,start=23,duration=2,amount=45)]}
  rows=ready(initial(),DAY+86400+1800,[definition])
  self.assertEqual(len(rows),1);self.assertEqual(rows[0]['start'],DAY+23*3600)

 def test_native_claim_timestamps_in_seconds_and_milliseconds_block_duplicates(self):
  now=DAY+12*3600
  for timestamp in (now,now*1000):
   self.assertEqual({r['type'] for r in ready(initial(last={1:timestamp}),now)},{5,6})
  self.assertEqual(len(ready(initial(last={1:now-1}),now)),3)

 def test_empty_or_incomplete_requirement_does_not_authorize_a_claim(self):
  for requirement in ({},{'evalType':1},{'evalType':1,'requirementItem':[]}):
   self.assertFalse(energy.requirement_met(requirement,85))

 def test_screenshot_countdown_schedules_noon_after_midnight_not_host_timezone(self):
  now=DAY+1800;windows=energy.windows(initial(),free_rewards.CATALOGUE['energy'],now)
  self.assertEqual(windows[0]['start']-now,11.5*3600)


class FakeSession(protocol.Session):
 """An isolated local server. No real session or network is involved."""
 endpoint='https://offline.invalid'
 def __init__(self,code=CODE,now=DAY+12*3600,offset=0):
  self.code=code;self.now=now;self.wall=now;self.offset=offset;self.last={};self.calls=[];self.reads=0;self.fail=None;self.save_claim=True
  self._initial=initial(offset=offset,code=code)
 def account(self,compact=False):
  self.reads+=1;self._initial=initial(offset=self.offset,last=self.last,code=self.code)
  profile=dict(allyCode=self.code,serverTime=self.now,roster=[],freeClaims=free_rewards.public_plan(self._initial,self.now))
  watcher.record_snapshot(self,profile,now=self.wall)
  return profile
 def rpc(self,service,method,payload):
  self.calls.append((service,method,first(decode(payload),1)))
  if self.fail:raise self.fail
  if self.save_claim:self.last[first(decode(payload),1)]=self.now
  return {1:[first(initial(last=self.last,code=self.code),2)]}


class WatcherTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  folder=self.stack.enter_context(tempfile.TemporaryDirectory())
  self.stack.enter_context(patch.object(watcher,'_path',Path(folder)/'bonus.json'))
  self.stack.enter_context(patch.object(watcher,'_tick_error',False))
  self.state={'busy':False,'linkStatus':{},'connected':True};self.lock=threading.Lock();self.sessions={CODE:FakeSession()}
  self.accounts=[dict(allyCode=CODE,name='Fixture')]
  self.server=SimpleNamespace(state=self.state,multi_action_worker=self.worker)
  self.stack.enter_context(patch.dict(sys.modules,{'__main__':self.server}))
  self.stack.enter_context(patch.object(watcher.runtime_config,'automation_allowed',return_value=True))
  self.stack.enter_context(patch('maintenance_gate.public',return_value={'requested':False}))
  self.stack.enter_context(patch('session_store.list_accounts',side_effect=lambda:self.accounts))

 def worker(self,path,payload,accounts):
  self.assertEqual(path,watcher.ACTION);self.assertEqual(payload,{})
  self.results={}
  for account in accounts:
   code=account['allyCode'];_,self.results[code]=watcher.run(self.sessions[code],{},lambda _:None)

 def test_new_alt_claims_all_three_available_free_bonuses_and_schedules_evening(self):
  self.assertTrue(watcher.tick(self.state,self.lock,DAY+12*3600))
  self.assertEqual({r[2] for r in self.sessions[CODE].calls},{1,5,6})
  self.assertEqual(self.results[CODE]['claimed'],3);self.assertEqual(self.results[CODE]['crystalsSpent'],0)
  row=watcher.load()[CODE]
  self.assertEqual(row['status'],'scheduled');self.assertEqual(row['nextRunAt'],DAY+18*3600)
  self.assertTrue(all(r['status']=='verified' for r in row['claims'].values()))
  self.assertFalse(self.state['busy'])

 def test_before_window_one_initial_check_then_no_minute_polling(self):
  session=self.sessions[CODE];session.now=DAY+1800;session.wall=session.now
  self.assertTrue(watcher.tick(self.state,self.lock,session.wall))
  reads=session.reads
  for minute in range(1,600):self.assertFalse(watcher.tick(self.state,self.lock,session.wall+minute*60))
  self.assertEqual(session.reads,reads);self.assertEqual(session.calls,[])
  self.assertEqual(watcher.load()[CODE]['nextRunAt'],DAY+12*3600)

 def test_restart_uses_saved_deadline_and_claim_receipts_without_replaying(self):
  watcher.tick(self.state,self.lock,DAY+12*3600)
  # A new Session and on-disk schedule reproduce a helper restart.
  self.sessions[CODE]=FakeSession();self.sessions[CODE].last={1:DAY+12*3600,5:DAY+12*3600,6:DAY+12*3600}
  self.assertFalse(watcher.tick(self.state,self.lock,DAY+12*3600+60))
  self.assertEqual(self.sessions[CODE].calls,[])

 def test_all_daily_windows_repeat_next_day_without_repeating_previous_claims(self):
  session=self.sessions[CODE]
  for day,hour,total,next_hour in ((0,12,3,18),(0,18,5,21),(0,21,6,36),(1,12,9,42)):
   session.now=DAY+day*86400+hour*3600;session.wall=session.now
   self.assertTrue(watcher.tick(self.state,self.lock,session.now))
   self.assertEqual(len(session.calls),total)
   self.assertEqual(watcher.load()[CODE]['nextRunAt'],DAY+next_hour*3600)
   self.assertFalse(watcher.tick(self.state,self.lock,session.now+60))

 def test_busy_linking_maintenance_and_disallowed_runtime_do_not_refresh(self):
  for changes in (dict(busy=True),dict(linkStatus={'running':True})):
   with patch.dict(self.state,changes):self.assertFalse(watcher.tick(self.state,self.lock,DAY))
  with patch('maintenance_gate.public',return_value={'requested':True}):self.assertFalse(watcher.tick(self.state,self.lock,DAY))
  with patch.object(watcher.runtime_config,'automation_allowed',return_value=False):self.assertFalse(watcher.tick(self.state,self.lock,DAY))
  self.assertEqual(self.sessions[CODE].reads,0);self.assertFalse(watcher._path.exists())

 def test_unbound_test_or_nonserver_state_never_touches_real_saved_accounts(self):
  self.server.state={}
  self.assertFalse(watcher.tick(self.state,self.lock,DAY))
  self.assertFalse(watcher._path.exists())

 def test_maintenance_request_arriving_under_busy_lock_blocks_dispatch(self):
  with patch('maintenance_gate.public',side_effect=[{'requested':False},{'requested':True}]):
   self.assertFalse(watcher.tick(self.state,self.lock,DAY))
  self.assertEqual(self.sessions[CODE].reads,0)

 def test_all_accounts_use_their_own_timezone_and_new_accounts_are_discovered(self):
  self.sessions[CODE].now=DAY+12*3600;self.sessions[CODE].wall=self.sessions[CODE].now
  watcher.tick(self.state,self.lock,DAY+12*3600)
  second='987654321';self.accounts.append(dict(allyCode=second,name='New alt'))
  self.sessions[second]=FakeSession(second,now=DAY+12*3600,offset=330)
  self.assertTrue(watcher.tick(self.state,self.lock,DAY+12*3600))
  self.assertEqual(self.sessions[second].calls,[])
  self.assertEqual(watcher.load()[second]['nextRunAt'],DAY+18*3600-330*60)
  self.assertEqual(len(self.sessions[CODE].calls),3)

 def test_overdue_wakeup_never_submits_an_expired_window(self):
  session=self.sessions[CODE];session.now=DAY+1800;session.wall=session.now
  watcher.tick(self.state,self.lock,session.now)
  session.now=DAY+15*3600;session.wall=session.now
  watcher.tick(self.state,self.lock,session.now)
  self.assertEqual(session.calls,[]);self.assertEqual(watcher.load()[CODE]['nextRunAt'],DAY+18*3600)

 def test_due_host_deadline_still_waits_for_native_server_window(self):
  session=self.sessions[CODE];session.now=DAY+11*3600;session.wall=DAY+12*3600
  self.assertTrue(watcher.tick(self.state,self.lock,session.wall))
  self.assertEqual(session.calls,[])
  self.assertEqual(watcher.load()[CODE]['wakeAt'],DAY+13*3600)

 def test_late_idle_slot_still_claims_during_active_window(self):
  session=self.sessions[CODE];session.now=DAY+13*3600;session.wall=session.now
  self.assertTrue(watcher.tick(self.state,self.lock,session.now))
  self.assertEqual(len(session.calls),3)

 def test_uncertain_submission_is_held_across_new_session_and_fresh_snapshot(self):
  session=self.sessions[CODE];session.fail=TimeoutError('offline')
  watcher.tick(self.state,self.lock,session.now)
  self.assertEqual(len(session.calls),1);self.assertEqual(watcher.load()[CODE]['status'],'paused')
  self.assertFalse(watcher.tick(self.state,self.lock,session.now+60))
  other=FakeSession();other.account()
  _,result=free_rewards.claim_all_free(other,categories={'Bonus energy'},enrich_result=False)
  self.assertEqual(other.calls,[]);self.assertTrue(result['error'])

 def test_native_timestamp_reconciles_an_uncertain_accepted_claim(self):
  session=self.sessions[CODE];session.fail=TimeoutError('offline')
  watcher.tick(self.state,self.lock,session.now)
  key=next(iter(watcher.load()[CODE]['claims']));kind=int(key.split(':')[1])
  other=FakeSession();other.last[kind]=other.now;other.account()
  _,result=watcher.run(other,{},lambda _:None)
  self.assertEqual(len(other.calls),2);self.assertFalse(result['error'])
  self.assertEqual(watcher.load()[CODE]['claims'][key]['status'],'verified')

 def test_missing_claim_timestamp_is_unverified_not_a_success_at_expiry(self):
  session=self.sessions[CODE];session.save_claim=False
  _,result=watcher.run(session,{},lambda _:None)
  self.assertEqual(result['claimed'],0);self.assertEqual(watcher.load()[CODE]['status'],'paused')
  self.assertTrue(result['error'])
  self.assertEqual(len(session.calls),3)

 def test_cancellation_keeps_pre_request_journal_and_never_auto_retries(self):
  session=self.sessions[CODE];session.fail=job_control.JobCancelled('cancelled')
  with self.assertRaises(job_control.JobCancelled):watcher.tick(self.state,self.lock,session.now)
  self.assertFalse(self.state['busy']);self.assertEqual(watcher.load()[CODE]['status'],'paused')
  self.assertEqual(next(iter(watcher.load()[CODE]['claims'].values()))['status'],'submitting')
  self.assertFalse(watcher.tick(self.state,self.lock,session.now+60))

 def test_crash_in_dispatch_without_handler_never_retries_each_minute(self):
  self.server.multi_action_worker=lambda *args:None
  watcher.tick(self.state,self.lock,DAY)
  self.assertEqual(watcher.load()[CODE]['status'],'paused')
  self.assertFalse(watcher.tick(self.state,self.lock,DAY+60))

 def test_corrupt_journal_blocks_mutation_and_preserves_the_original_file(self):
  watcher._path.write_text('{broken',encoding='utf8')
  self.assertFalse(watcher.tick(self.state,self.lock,DAY))
  self.assertEqual(self.sessions[CODE].calls,[]);self.assertEqual(watcher._path.read_text(),'{broken')

 def test_full_snapshot_hook_excludes_response_only_publications(self):
  import account_updates
  with patch.object(account_updates,'_state',None),patch.object(watcher,'note_snapshot') as note:
   account_updates.publish(self.sessions[CODE],dict(allyCode=CODE),confirmation='response')
   note.assert_not_called()

 def test_manual_or_smart_free_claims_share_the_background_replay_guard(self):
  session=self.sessions[CODE];session.fail=TimeoutError('offline');session.account()
  free_rewards.claim_all_free(session,categories={'Bonus energy'},enrich_result=False)
  self.assertEqual(len(session.calls),1)
  other=FakeSession();other.account()
  _,result=watcher.run(other,{},lambda _:None)
  self.assertEqual(other.calls,[]);self.assertTrue(result['error'])

 def test_removed_accounts_are_not_dispatched(self):
  watcher.tick(self.state,self.lock,DAY+12*3600)
  self.accounts.clear()
  self.assertFalse(watcher.tick(self.state,self.lock,DAY+18*3600))
  self.assertEqual(len(self.sessions[CODE].calls),3)

 def test_rejected_session_can_resume_after_explicit_valid_native_refresh(self):
  session=self.sessions[CODE];session.fail=free_rewards.RpcError(5)
  watcher.tick(self.state,self.lock,session.now)
  self.assertEqual(len(session.calls),1);self.assertEqual(watcher.load()[CODE]['status'],'paused')
  other=FakeSession();other.account()
  _,result=watcher.run(other,{},lambda _:None)
  self.assertEqual(len(other.calls),3);self.assertFalse(result['error'])

 def test_wall_clock_deadline_maps_to_native_time_without_early_mutation(self):
  session=self.sessions[CODE];session.now=DAY+1800;session.wall=session.now+300
  watcher.run(session,{},lambda _:None)
  self.assertFalse(watcher.tick(self.state,self.lock,DAY+12*3600+299))
  self.assertEqual(watcher.load()[CODE]['wakeAt'],DAY+12*3600+300)


if __name__=='__main__':unittest.main()
