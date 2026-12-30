import sys,unittest,tempfile,threading,copy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import coliseum_free_resume as q
CODE='123456789';ID='daily_coliseum_battle_28'
def profile(now=100):return dict(allyCode=CODE,serverTime=now,dailyResetVerified=True,dailyResetAt=1000,dailies=[dict(id=ID,current=0,target=1,claimed=False)])
def cap(left=0,reset=200):return dict(counterKnown=True,remaining=left,used=15-left,maxAttempts=15,resetAt=reset)
class ResumeTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  self.path=patch.object(q,'_path',Path(self.temp.name)/'queue.json');self.path.start();self.addCleanup(self.path.stop)
  self.native=patch.object(q,'native_session',return_value=True);self.native.start();self.addCleanup(self.native.stop)
  self.p=profile();self.s=SimpleNamespace(_initial={},account=lambda:self.p);q._tick_error=False
 def store(self,status='queued'):
  row=dict(questId=ID,nextRunAt=200,expiresAt=1000,status=status);q.save({CODE:row});return row
 def test_queues_only_before_expiry_from_confirmed_free_exhaustion(self):
  with patch.object(q.coliseum_roster,'status',return_value=cap()):
   item=q.record(self.s,self.p,{},confirmed=True)
   self.assertEqual(item['nextRunAt'],200);self.assertTrue(item['freeOnly'])
   self.assertIsNone(q.record(self.s,self.p,{},confirmed=False))
  for state in (cap(left=1),cap(reset=1000),cap(reset=100),dict(cap(),counterKnown=False)):
   with patch.object(q.coliseum_roster,'status',return_value=state):self.assertIsNone(q.candidate({},self.p))
 def test_never_queues_unverified_or_uncertain_results(self):
  for key in ('reconciliationNeeded','accountUnavailable','spendingUncertain','error','stageFailures'):
   with patch.object(q.coliseum_roster,'status',return_value=cap()):self.assertIsNone(q.record(self.s,self.p,{key:True},confirmed=True))
  self.assertFalse(q._path.exists())
 def test_paused_or_dispatched_period_is_not_rearmed_by_another_smart_run(self):
  for status in ('paused','dispatching'):
   self.store(status)
   with patch.object(q.coliseum_roster,'status',return_value=cap()):self.assertIsNone(q.record(self.s,self.p,{},confirmed=True))
   self.assertEqual(q.load()[CODE]['status'],status)
 def test_completed_native_daily_closes_existing_queue(self):
  self.store();self.p['dailies'][0].update(current=1,claimed=True)
  self.assertIsNone(q.record(self.s,self.p,{},confirmed=True));self.assertEqual(q.load()[CODE]['status'],'complete')
 def test_native_due_free_attempts_run_once_with_zero_crystal_options(self):
  self.store('dispatching');self.p['serverTime']=200;after=copy.deepcopy(self.p);after['dailies'][0].update(current=1,claimed=True)
  with patch.object(q.coliseum_roster,'status',return_value=cap(left=5)),patch('smart.run',return_value=(after,dict(error=None,finalDailyProof=dict(verified=True,complete=True)))) as run:
   _,result=q.run(self.s,{},lambda _:None)
   options=run.call_args.args[1];self.assertEqual(options['crystalLimit'],0);self.assertFalse(options['autoEnergyRefills'])
   self.assertEqual(options['steps'],['free','dailies','galacticWar']);self.assertEqual(options['dailyCreditLimit'],'balance')
   self.assertFalse(options['eventsRoutine']);self.assertFalse(options['merrickRoutine']);self.assertFalse(options['shipmentRoutine'])
   self.assertTrue(result['automaticFreeColiseumContinuation']);self.assertEqual(q.load()[CODE]['status'],'complete')
   q.run(self.s,{},lambda _:None);self.assertEqual(run.call_count,1)
 def test_changed_daily_or_period_and_expired_jobs_send_nothing(self):
  for change in ('id','period','expired','missing-period'):
   self.store('dispatching');self.p=profile(200)
   if change=='id':self.p['dailies'][0]['id']='daily_coliseum_battle_85'
   if change=='period':self.p['dailyResetAt']=2000
   if change=='expired':self.p['serverTime']=1000
   if change=='missing-period':self.p['dailyResetVerified']=False
   with patch('smart.run') as run:q.run(self.s,{},lambda _:None);run.assert_not_called()
 def test_missing_or_ambiguous_counters_are_not_reported_as_complete(self):
  for daily_rows in ([],[dict(id=ID,current=0,target=1,claimed=False)]*2):
   self.store('dispatching');self.p=profile(200);self.p['dailies']=daily_rows
   with patch('smart.run') as run:q.run(self.s,{},lambda _:None);run.assert_not_called()
   self.assertEqual(q.load()[CODE]['status'],'paused')
 def test_early_native_clock_requeues_without_a_game_action(self):
  self.store('dispatching')
  with patch.object(q.time,'time',return_value=300),patch('smart.run') as run:q.run(self.s,{},lambda _:None);run.assert_not_called()
  self.assertEqual(q.load()[CODE]['status'],'queued');self.assertEqual(q.load()[CODE]['wakeAt'],400)
 def test_incomplete_or_interrupted_run_pauses_instead_of_replaying(self):
  for failure in (False,True):
   self.store('dispatching');self.p=profile(200)
   with patch.object(q.coliseum_roster,'status',return_value=cap(left=5)),patch('smart.run',side_effect=TimeoutError('lost') if failure else None,return_value=(self.p,dict(error='unconfirmed'))) as run:
    if failure:
     with self.assertRaises(TimeoutError):q.run(self.s,{},lambda _:None)
    else:q.run(self.s,{},lambda _:None)
    self.assertEqual(q.load()[CODE]['status'],'paused');q.run(self.s,{},lambda _:None);self.assertEqual(run.call_count,1)
 def energy_profile(self,now=200,coliseum=True,complete=False):
  p=profile(now);p['dailies'][0].update(current=int(coliseum),claimed=coliseum)
  p['dailies']+=[dict(id='daily_spend_100_energy',current=100 if complete else 60,target=100,claimed=complete),
                dict(id='daily_complete_all_dailies',current=int(complete),target=1,claimed=complete)]
  p.update(currencies=[dict(type=15,quantity=100)],energy=[dict(type=1,current=0,maximum=100,regenSeconds=10)])
  return p
 def test_completed_coliseum_does_not_prematurely_close_remaining_daily_work(self):
  self.store();self.p=self.energy_profile()
  with patch.object(q.coliseum_roster,'status',return_value=cap()):
   q.record(self.s,self.p,{},confirmed=True)
  self.assertEqual(q.load()[CODE]['status'],'queued')
 def test_verified_energy_shortfall_requeues_then_claims_the_entire_daily_bundle(self):
  self.store('dispatching');self.p=profile(200);after=self.energy_profile()
  nodes=[dict(energyType=1,cost=10,blocked=None)]
  result=dict(error=None,finalDailyProof=dict(verified=True,complete=False))
  with patch.object(q.coliseum_roster,'status',return_value=cap(left=5)),patch('farming.nodes',return_value=nodes),patch('smart.run',return_value=(after,result)):
   _,report=q.run(self.s,{},lambda _:None)
  row=q.load()[CODE];self.assertEqual((row['status'],row['phase'],row['nextRunAt']),('queued','energy',600))
  self.assertTrue(report['coliseumDeferred']['finishRemainingDailies']);self.assertEqual(row['energyPasses'],1)
  row['status']='dispatching';q.save({CODE:row});self.p=self.energy_profile(now=600)
  complete=self.energy_profile(now=600,complete=True)
  with patch.object(q.coliseum_roster,'status',side_effect=AssertionError('No second Coliseum attempt admission expected')),patch('smart.run',return_value=(complete,dict(finalDailyProof=dict(verified=True,complete=True)))) as run:
   q.run(self.s,{},lambda _:None)
   self.assertFalse(run.call_args.args[1]['coliseumRoutine']);self.assertEqual(run.call_args.args[1]['crystalLimit'],0)
  self.assertEqual(q.load()[CODE]['status'],'complete')
 def test_energy_wake_requires_usable_native_regeneration_before_daily_expiry(self):
  p=self.energy_profile();nodes=[dict(energyType=1,cost=10,blocked=None)]
  with patch('farming.nodes',return_value=nodes):
   self.assertEqual(q.energy_retry_at({},p,1000),600)
   self.assertIsNone(q.energy_retry_at({},p,500))
   for change in (dict(currencies=[]),dict(energy=[]),dict(energy=[dict(type=1,current=0,maximum=10,regenSeconds=10)]),
                  dict(dailies=p['dailies']+[dict(id='daily_arena',target=1,current=0,claimed=False)])):
    self.assertIsNone(q.energy_retry_at({},dict(p,**change),1000))
  with patch('farming.nodes',return_value=[dict(energyType=1,cost=10,blocked='Mod inventory full')]):self.assertIsNone(q.energy_retry_at({},p,1000))
 def test_unverified_finished_coliseum_and_unknown_other_blockers_do_not_auto_repeat(self):
  for proof,change in ((dict(verified=False,complete=False),{}),(dict(verified=True,complete=False),{'dailies':[dict(id=ID,current=1,target=1,claimed=True),dict(id='daily_unknown',current=0,target=1,claimed=False)]})):
   self.store('dispatching');self.p=profile(200);after=dict(self.energy_profile(),**change)
   with patch.object(q.coliseum_roster,'status',return_value=cap(left=5)),patch('smart.run',return_value=(after,dict(finalDailyProof=proof))):q.run(self.s,{},lambda _:None)
   self.assertEqual(q.load()[CODE]['status'],'paused')
 def test_energy_pass_limit_and_missing_regressed_coliseum_counter_stop_before_actions(self):
  row=self.store('dispatching');row.update(phase='energy',energyPasses=1);q.save({CODE:row});self.p=profile(200)
  with patch('smart.run') as run:q.run(self.s,{},lambda _:None);run.assert_not_called()
  row.update(phase='coliseum',energyPasses=3,status='dispatching');q.save({CODE:row});self.p=profile(200)
  with patch.object(q.coliseum_roster,'status',return_value=cap(left=5)),patch('smart.run',return_value=(self.energy_profile(),dict(finalDailyProof=dict(verified=True,complete=False)))):q.run(self.s,{},lambda _:None)
  self.assertEqual(q.load()[CODE]['status'],'paused')
 def test_claimed_dailies_never_hide_a_failed_mutation(self):
  self.store('dispatching');self.p=profile(200)
  with patch.object(q.coliseum_roster,'status',return_value=cap(left=5)),patch('smart.run',return_value=(self.energy_profile(complete=True),dict(error='Unconfirmed mutation',finalDailyProof=dict(verified=True,complete=True)))):q.run(self.s,{},lambda _:None)
  self.assertEqual(q.load()[CODE]['status'],'paused')
 def tick(self,now=200,busy=False,callback=None,accounts=None):
  state=dict(busy=busy);lock=threading.Lock();worker=callback or (lambda *a:None)
  server=SimpleNamespace(state=state,multi_action_worker=worker)
  with patch.dict(sys.modules,{'__main__':server}),patch.object(q.runtime_config,'automation_allowed',return_value=True),patch('maintenance_gate.public',return_value={}),patch('session_store.list_accounts',return_value=accounts if accounts is not None else [dict(allyCode=CODE,name='Alt')]):value=q.tick(state,lock,now)
  return value,state
 def test_tick_waits_until_due_and_busy_operations_are_preserved(self):
  self.store();self.assertFalse(self.tick(199)[0]);self.assertFalse(self.tick(200,busy=True)[0]);self.assertEqual(q.load()[CODE]['status'],'queued')
 def test_tick_persists_dispatch_before_worker_and_cannot_dispatch_twice(self):
  self.store();calls=[]
  def worker(*args):calls.append(args);self.assertEqual(q.load()[CODE]['status'],'dispatching')
  value,state=self.tick(callback=worker);self.assertTrue(value);self.assertFalse(state['busy']);self.assertEqual(len(calls),1)
  self.assertEqual(calls[0][0],'/api/action/coliseum.resume-daily');self.assertEqual(calls[0][1],{})
  self.assertEqual(q.load()[CODE]['status'],'paused');self.assertFalse(self.tick()[0])
 def test_removed_accounts_and_expired_periods_do_not_dispatch(self):
  self.store();self.assertFalse(self.tick(accounts=[])[0]);self.assertEqual(q.load()[CODE]['status'],'removed')
  self.store();self.assertFalse(self.tick(now=1000)[0]);self.assertEqual(q.load()[CODE]['status'],'expired')
 def test_corrupt_history_is_preserved_and_warning_does_not_repeat(self):
  q._path.write_text('broken')
  with patch('operation_log.emit') as emit:
   self.assertFalse(self.tick()[0]);self.assertFalse(self.tick()[0]);self.assertEqual(emit.call_count,1)
  self.assertEqual(q._path.read_text(),'broken')
if __name__=='__main__':unittest.main()
