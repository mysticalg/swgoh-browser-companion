import sys,unittest,tempfile,threading,copy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import coliseum_free_resume as q
from protocol import field
CODE='123456789';ID='daily_coliseum_battle_28'
NATIVE_NOW=1797200000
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
  with patch.object(q.time,'time',return_value=300),patch('smart.run') as run:
   _,result=q.run(self.s,{},lambda _:None);run.assert_not_called()
  self.assertEqual(q.load()[CODE]['status'],'queued');self.assertEqual(q.load()[CODE]['wakeAt'],400)
  self.assertIsNone(result['error']);self.assertEqual(result['coliseumDeferred']['status'],'queued')
  self.assertTrue(result['coliseumDeferred']['finishRemainingDailies'])
 def test_queued_native_wait_is_not_a_failed_or_finished_multi_account_result(self):
  import multi_account as multi
  self.store('dispatching')
  with patch('smart.run') as smart:
   _,result=q.run(self.s,{},lambda _:None);smart.assert_not_called()
  class Session:
   def __init__(self,record):pass
   def active(self):return True
   def account(self,**kwargs):return dict(allyCode=CODE)
  with patch.object(multi.session_store,'load',return_value={'fixture':True}),patch.object(multi,'Session',Session),patch.object(multi,'_run_activity',return_value=(self.p,result)):
   batch=multi.run('/api/action/coliseum.resume-daily',{},[dict(allyCode=CODE,name='Fixture alt')],lambda *_:None)
  row=batch['accounts'][0]
  self.assertIsNone(batch['error']);self.assertEqual(batch['failedAccounts'],[]);self.assertFalse(batch['completedWithErrors'])
  self.assertEqual(batch['waitingForFreeAttemptsAccounts'],['Fixture alt']);self.assertFalse(row['completedWithErrors'])
  self.assertTrue(row['waitingForDailyResume']);self.assertTrue(row['current'].startswith('Waiting for free Coliseum attempts'))
 def native_queue(self):
  unit=field(1,'fixture-moroff')+field(2,'MOROFF:THREE_STAR')+field(8,3)+field(9,20)+field(19,1)
  initial={84:[field(1,'ERA11_ROGUEONE')+field(3,field(1,'MOROFF')+field(2,3))+field(5,30)],5:[field(1,unit)]}
  state=q.coliseum_roster.status(initial,NATIVE_NOW)
  mission=q.coliseum_roster.MISSIONS[f"ERA:COLISEUM:{state['boss']}:4:DIFF01"]
  reset=NATIVE_NOW+60
  initial[33]=[field(1,mission['cap'])+field(2,state['maxAttempts'])+field(3,0)+field(4,reset)+field(5,1)]
  self.p=dict(profile(NATIVE_NOW),dailyResetAt=NATIVE_NOW+600)
  item=q.candidate(initial,self.p);self.assertIsNotNone(item)
  self.s._initial=initial;self.p['serverTime']=reset
  q.save({CODE:dict(item,status='dispatching')})
  return item,mission
 def test_explicit_expired_native_cap_allows_reset_without_an_active_zero_counter(self):
  item,_=self.native_queue();state=q.coliseum_roster.status(self.s._initial,self.p['serverTime'])
  self.assertFalse(state['counterKnown']);self.assertEqual(state['remaining'],15)
  self.assertEqual(item['nativeResetContext']['freeMax'],15)
  self.assertEqual(item['nativeResetProof']['purchaseCount'],0)
  after=copy.deepcopy(self.p);after['dailies'][0].update(current=1,claimed=True)
  with patch('smart.run',return_value=(after,dict(finalDailyProof=dict(verified=True,complete=True)))) as run:
   _,result=q.run(self.s,{},lambda _:None)
  self.assertEqual(run.call_count,1);self.assertEqual(run.call_args.args[1]['crystalLimit'],0)
  self.assertFalse(run.call_args.args[1]['autoEnergyRefills']);self.assertEqual(result['automaticDailyContinuationStatus'],'complete')
 def test_reset_never_infers_free_attempts_from_absent_paid_ambiguous_or_wrong_expiry_caps(self):
  for change in ('absent','paid','wrong-expiry','wrong-used','duplicate-field','duplicate-cap','cooldown','changed-tier','changed-proof','invalid-clock'):
   with self.subTest(change=change):
    item,mission=self.native_queue();raw=self.s._initial[33][0]
    if change=='absent':self.s._initial.pop(33)
    elif change=='paid':self.s._initial[33]=[field(1,mission['cap'])+field(2,15)+field(3,1)+field(4,item['nextRunAt'])+field(5,1)]
    elif change=='wrong-expiry':self.s._initial[33]=[field(1,mission['cap'])+field(2,15)+field(3,0)+field(4,item['nextRunAt']-1)+field(5,1)]
    elif change=='wrong-used':self.s._initial[33]=[field(1,mission['cap'])+field(2,14)+field(3,0)+field(4,item['nextRunAt'])+field(5,1)]
    elif change=='duplicate-field':self.s._initial[33]=[raw+field(2,15)]
    elif change=='duplicate-cap':self.s._initial[33]=[raw,raw]
    elif change=='cooldown':self.s._initial[31]=[field(1,mission['cap'])+field(2,item['nextRunAt']+10)]
    elif change=='changed-tier':self.s._initial[84]=[field(1,'ERA11_ROGUEONE')+field(2,field(1,field(1,item['nativeResetContext']['bossStatusId'])+field(2,1)+field(6,100)))+field(5,30)]
    elif change=='changed-proof':
     item['nativeResetProof']['freeMax']=5;q.save({CODE:dict(item,status='dispatching')})
    elif change=='invalid-clock':
     item['scheduledAt']=True;item.pop('nativeResetProof');q.save({CODE:dict(item,status='dispatching')})
    with patch('smart.run') as run:
     _,result=q.run(self.s,{},lambda _:None);run.assert_not_called()
    self.assertEqual(result['automaticDailyContinuationStatus'],'paused');self.assertIsNotNone(result['error'])
 def test_new_native_exhaustion_deadline_is_waiting_and_preserves_native_binding(self):
  item,mission=self.native_queue();deadline=item['nextRunAt']+120
  self.s._initial[33]=[field(1,mission['cap'])+field(2,15)+field(3,0)+field(4,deadline)+field(5,1)]
  with patch('smart.run') as run:
   _,result=q.run(self.s,{},lambda _:None);run.assert_not_called()
  self.assertIsNone(result['error']);self.assertEqual(result['automaticDailyContinuationStatus'],'queued')
  self.assertEqual(result['coliseumDeferred']['nextRunAt'],deadline)
  self.assertEqual(q.load()[CODE]['nativeResetProof']['resetAt'],deadline)
  self.assertEqual(q.load()[CODE]['nativeResetContext'],item['nativeResetContext'])
 def test_expected_native_boss_rotation_uses_the_old_expired_cap_and_current_new_squad(self):
  for legacy in (False,True):
   with self.subTest(legacy=legacy):
    self.native_queue();scheduled=1798738012;reset=1798743600
    self.p=dict(profile(scheduled),dailyResetAt=1798761600)
    old_state=q.coliseum_roster.status(self.s._initial,scheduled)
    self.assertEqual(old_state['boss'],'DRYAX')
    mission=q.coliseum_roster.MISSIONS['ERA:COLISEUM:DRYAX:4:DIFF01']
    self.s._initial[33]=[field(1,mission['cap'])+field(2,15)+field(3,0)+field(4,reset)+field(5,1)]
    item=q.candidate(self.s._initial,self.p);self.assertIsNotNone(item)
    self.assertEqual(item['nativeResetContext']['bossStatusId'],'ERA:COLISEUM:NORMAL_DIFF:DRYAX')
    if legacy:item.pop('nativeResetContext');item.pop('nativeResetProof')
    q.save({CODE:dict(item,status='dispatching')});self.p['serverTime']=reset+60
    current=q.coliseum_roster.status(self.s._initial,self.p['serverTime'])
    self.assertEqual((current['boss'],current['dayIndex']),('TERENTATEK',44))
    self.assertFalse(current['counterKnown']);self.assertEqual(q.coliseum_roster.plan(self.s._initial,self.p['serverTime'])['roster'][0]['base'],'SAWGERRERA')
    after=copy.deepcopy(self.p);after['dailies'][0].update(current=1,claimed=True)
    with patch('smart.run',return_value=(after,dict(finalDailyProof=dict(verified=True,complete=True)))) as run:
     _,result=q.run(self.s,{},lambda _:None)
    self.assertEqual(run.call_count,1);self.assertEqual(result['automaticDailyContinuationStatus'],'complete')
 def test_rotation_rejects_wrong_boundary_unknown_old_tier_and_missing_old_cap(self):
  for change in ('wrong-boundary','unknown-old-tier','absent-old-cap','changed-context','malformed-context'):
   with self.subTest(change=change):
    self.native_queue();scheduled=1798738012;reset=1798743600
    self.p=dict(profile(scheduled),dailyResetAt=1798761600)
    mission=q.coliseum_roster.MISSIONS['ERA:COLISEUM:DRYAX:4:DIFF01']
    self.s._initial[33]=[field(1,mission['cap'])+field(2,15)+field(3,0)+field(4,reset)+field(5,1)]
    item=q.candidate(self.s._initial,self.p);self.p['serverTime']=reset+60
    if change=='wrong-boundary':
     item['nextRunAt']=reset-1;item['nativeResetProof']['resetAt']=reset-1
     self.s._initial[33]=[field(1,mission['cap'])+field(2,15)+field(3,0)+field(4,reset-1)+field(5,1)]
    elif change=='unknown-old-tier':
     item.pop('nativeResetContext');item.pop('nativeResetProof')
     mission=q.coliseum_roster.MISSIONS['ERA:COLISEUM:DRYAX:4:DIFF03']
     self.s._initial[33]=[field(1,mission['cap'])+field(2,5)+field(3,0)+field(4,reset)+field(5,1)]
    elif change=='absent-old-cap':self.s._initial.pop(33)
    elif change=='changed-context':item['nativeResetContext']['eraId']='FOREIGN_ERA'
    elif change=='malformed-context':item['nativeResetContext']['missionId']=[]
    q.save({CODE:dict(item,status='dispatching')})
    with patch('smart.run') as run:
     _,result=q.run(self.s,{},lambda _:None);run.assert_not_called()
    self.assertEqual(result['automaticDailyContinuationStatus'],'paused');self.assertIsNotNone(result['error'])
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
 def test_legacy_exact_preflight_pause_gets_only_one_durable_read_recheck(self):
  for reason in (q._RESET_PREFLIGHT_REASON,'Continuation was interrupted; no automatic replay','Daily completion is unconfirmed or blocked; inspect saved results before any retry'):
   with self.subTest(reason=reason):
    row=self.store('paused');row.update(scheduledAt=100,reason=reason);q.save({CODE:row});calls=[]
    value,_=self.tick(callback=lambda *args:calls.append(args))
    self.assertEqual(value,reason==q._RESET_PREFLIGHT_REASON);self.assertEqual(len(calls),int(reason==q._RESET_PREFLIGHT_REASON))
    if reason==q._RESET_PREFLIGHT_REASON:
     row=q.load()[CODE];self.assertTrue(row['legacyResetPreflightChecked'])
     row.update(status='paused',reason=q._RESET_PREFLIGHT_REASON);q.save({CODE:row})
     self.assertFalse(self.tick()[0]);self.assertEqual(q.load()[CODE]['status'],'paused')
  row=self.store('paused');row.update(scheduledAt=100,reason=q._RESET_PREFLIGHT_REASON,nativeResetContext={});q.save({CODE:row})
  self.assertFalse(self.tick()[0])
 def test_legacy_preflight_recheck_requires_explicit_expired_reset_proof_before_smart(self):
  for retained in (True,False):
   with self.subTest(retained=retained):
    item,_=self.native_queue();item.pop('nativeResetProof');item.pop('nativeResetContext')
    item.update(status='paused',reason=q._RESET_PREFLIGHT_REASON);q.save({CODE:item})
    if not retained:self.s._initial.pop(33)
    after=copy.deepcopy(self.p);after['dailies'][0].update(current=1,claimed=True)
    def worker(*args):q.run(self.s,{},lambda _:None)
    with patch('smart.run',return_value=(after,dict(finalDailyProof=dict(verified=True,complete=True)))) as run:
     self.assertTrue(self.tick(now=item['nextRunAt'],callback=worker)[0])
    self.assertEqual(run.call_count,int(retained));self.assertEqual(q.load()[CODE]['status'],'complete' if retained else 'paused')
    self.assertTrue(q.load()[CODE]['legacyResetPreflightChecked']);self.assertFalse(self.tick(now=item['nextRunAt'])[0])
 def test_removed_accounts_and_expired_periods_do_not_dispatch(self):
  self.store();self.assertFalse(self.tick(accounts=[])[0]);self.assertEqual(q.load()[CODE]['status'],'removed')
  self.store();self.assertFalse(self.tick(now=1000)[0]);self.assertEqual(q.load()[CODE]['status'],'expired')
 def test_corrupt_history_is_preserved_and_warning_does_not_repeat(self):
  q._path.write_text('broken')
  with patch('operation_log.emit') as emit:
   self.assertFalse(self.tick()[0]);self.assertFalse(self.tick()[0]);self.assertEqual(emit.call_count,1)
  self.assertEqual(q._path.read_text(),'broken')
if __name__=='__main__':unittest.main()
