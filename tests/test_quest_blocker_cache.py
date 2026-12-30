"""Offline eligibility/logging and unchanged-route quarantine regressions."""
import copy,sys,unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questcombat as qc,quest_blocker_cache as cache,grand_arena_quests as gac
import objectives,job_control,operation_progress
from protocol import field,RpcError

MOROFF=(
 ('questline_character_moroff_1792521348535_1792521349806_challenge','BAZEMALBUS',100),
 ('questline_character_moroff_1792521352727_1792521353711_challenge','CHIRRUTIMWE',160),
 ('questline_character_moroff_1792521356032_1792521356941_challenge','SAWGERRERA',210),
)
HERA='questline_intro_01_1754931962453_1754931965793_challenge'


def quest(id,description,shards=()):
 return dict(id=id,description=description,current=0,target=5,claimed=False,ready=False,shardRequirements=list(shards))


class Session:
 def __init__(self):
  self._initial={};self.calls=[];self.counter=0;self.advance=False;self.failure=None;self.missing_data=False
  self.profile=dict(allyCode='111222333',serverTime=1,level=85,roster=[],energy=[],currencies=[])

 def account(self):return copy.deepcopy(self.profile)

 def rpc(self,service,method,payload):
  self.calls.append((service,method,payload))
  if self.failure and self.failure[0]==method:raise self.failure[1]
  if method=='BattleStart':return {} if self.missing_data else {1:[b'native-input']}
  if method=='BattleFinish':
   if self.advance:self.counter+=1
   self._initial[21]=[field(1,HERA)+field(2,self.counter)+field(3,5)]
   return {}
  raise AssertionError('Unexpected offline RPC '+method)


class Harness(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.emit=self.stack.enter_context(patch.object(qc,'emit'))
  self.stack.enter_context(patch.object(gac,'pending',return_value=False))
  self.stack.enter_context(patch('energy_refills.enabled',return_value=False))
  self.stack.enter_context(patch.object(qc,'win_payload',return_value=b'finish'))

 def run_quest(self,session,**options):
  return qc.run(session,dict(maxBattles=1,**options),lambda _:None,enrich_result=False)[1]


class BlockerCacheTests(Harness):
 def test_nine_unchanged_blockers_scanned_twice_emit_once_each_and_never_enter(self):
  rows=[quest('kx','Win 10 battles with any KX-series Droid in your squad'),
        quest('krennic','Win a battle with Director Krennic on your squad'),
        quest('mothma','Defeat 50 Imperial Troopers with Mon Mothma present'),
        *[quest(id,'Defeat 5 enemies with '+qc.DATA['units'][base]['name'],[dict(base='MOROFF',quantity=count)]) for id,base,count in MOROFF],
        quest('jedi','Defeat 25 Jedi'),quest('droids','Defeat 25 Droids'),
        quest('unknown','Win with Unknown Character')]
  session=Session()
  with patch.object(qc,'overview',return_value=rows),patch.object(qc,'battle_plan') as plan:
   first=self.run_quest(session);second=self.run_quest(session)
  self.assertEqual(len(first['results']),9);self.assertEqual(len(second['results']),9)
  self.assertEqual(self.emit.call_count,9);plan.assert_not_called();self.assertEqual(session.calls,[])
  self.assertTrue(all(r['reportChanged'] and not r['battleAttempted'] for r in first['results']))
  self.assertTrue(all(not r['reportChanged'] for r in second['results']))
  self.assertTrue(all('no battle attempted' in call.args[0] for call in self.emit.call_args_list))

 def test_changed_reason_is_reported_but_energy_wallet_and_time_ticks_are_not(self):
  session=Session();row=quest('missing','Win with Director Krennic')
  with patch.object(qc,'overview',return_value=[row]):
   self.run_quest(session)
   session.profile.update(serverTime=901,energy=[dict(type=1,current=150)],currencies=[dict(type=1,quantity=12345)])
   self.run_quest(session);self.assertEqual(self.emit.call_count,1)
   row['description']='Win with Mon Mothma'
   self.run_quest(session);self.assertEqual(self.emit.call_count,2)

 def test_relevant_roster_level_stars_and_shards_wake_reporting(self):
  session=Session();session.profile['roster']=[dict(definition='BAZEMALBUS',level=1,stars=1)]
  q=quest('baze','Defeat 5 enemies with Baze Malbus',[dict(base='MOROFF',quantity=100)])
  with patch.object(qc,'overview',return_value=[q]):
   self.run_quest(session)
   for key in ('level','stars'):
    session.profile['roster'][0][key]+=1;self.run_quest(session)
   session._initial[5]=[field(5,field(1,'unitshard_MOROFF')+field(2,10))]
   self.run_quest(session);self.run_quest(session)
  self.assertEqual(self.emit.call_count,4);self.assertEqual(session.calls,[])

 def test_missing_unit_becoming_owned_and_enemy_evidence_becoming_available_wake_planner(self):
  for q,owned,evidence in [
   (quest('kx','Win 10 battles with any KX-series Droid in your squad'),'K2SO',None),
   (quest('jedi','Defeat 25 Jedi'),'BAZEMALBUS',dict(node=dict(campaign='C01D',categories=['profession_jedi'],units=[])))]:
   session=Session()
   with self.subTest(q=q['id']),patch.object(qc,'overview',return_value=[q]),patch.object(qc,'battle_plan',return_value=None) as plan:
    self.run_quest(session);plan.assert_not_called()
    session.profile['roster']=[dict(definition=owned,level=10,stars=1)]
    if evidence:session._campaign_enemy_catalogue=evidence
    result=self.run_quest(session)
    self.assertTrue(result['conditions'][0]['available']);self.assertEqual(plan.call_count,1)
    self.assertEqual(session.calls,[])

 def test_relevant_native_enemy_evidence_changes_wake_even_if_claim_still_locks(self):
  session=Session();session.profile['roster']=[dict(definition='MONMOTHMA')]
  q=quest('mothma','Defeat 50 Imperial Troopers with Mon Mothma present',[dict(base='MOROFF',quantity=100)])
  with patch.object(qc,'overview',return_value=[q]):
   self.run_quest(session)
   session._campaign_enemy_catalogue={'node':dict(campaign='C01D',categories=['affiliation_imperialtrooper'],units=[])}
   self.run_quest(session)
   session._campaign_enemy_catalogue['node']['units']=[dict(base='STORMTROOPER')]
   self.run_quest(session);self.run_quest(session)
  self.assertEqual(self.emit.call_count,3);self.assertEqual(session.calls,[])

 def test_account_session_and_new_run_are_isolated(self):
  session=Session();q=quest('missing','Win with Director Krennic')
  with patch.object(qc,'overview',return_value=[q]):
   with job_control.attach(dict(id='run-a')):
    self.run_quest(session);self.run_quest(session)
    session.profile['allyCode']='444555666';self.run_quest(session)
    self.run_quest(Session())
   with job_control.attach(dict(id='run-b')):self.run_quest(session)
  self.assertEqual(self.emit.call_count,4)

 def test_attached_progress_run_changes_reset_reports_without_using_global_run(self):
  session=Session();q=quest('missing','Win with Director Krennic')
  with patch.object(qc,'overview',return_value=[q]):
   with operation_progress.attach(dict(id='progress-a')):
    self.run_quest(session);self.run_quest(session)
   with operation_progress.attach(dict(id='progress-b')):self.run_quest(session)
  self.assertEqual(self.emit.call_count,2)

 def test_disappearing_or_ready_rows_clear_report_baseline(self):
  session=Session();q=quest('missing','Win with Director Krennic');rows=[q]
  with patch.object(qc,'overview',side_effect=lambda *a:rows):
   self.run_quest(session);rows=[];self.run_quest(session);rows=[q];self.run_quest(session)
  self.assertEqual(self.emit.call_count,2)

 def test_report_cache_is_bounded_and_keeps_only_hashes(self):
  reports=cache.Reports(('account','run',None))
  for index in range(cache.MAX_REPORTS+50):reports.changed(str(index),'digest')
  self.assertEqual(len(reports.rows),cache.MAX_REPORTS)
  reports.retain({'550'});self.assertEqual(list(reports.rows),['550'])

 def test_real_moroff_metadata_and_combat_requirements_are_separate_and_locked(self):
  for id,base,threshold in MOROFF:
   meta=objectives.DATA[id];requirement=meta['claimRequirement']
   self.assertEqual(requirement['evalType'],1)
   self.assertEqual([(i['type'],i['id'],i['value'],i['negate']) for i in requirement['requirementItem']],[(115,'MOROFF',threshold,False)])
   initial={21:[field(1,id)+field(3,5)]}
   profile=dict(serverTime=1,roster=[])
   row=qc.conditions(initial,profile)[0]
   self.assertFalse(row['available']);self.assertIn('not unlocked',row['combatReason'])
   self.assertIn(f'Reward claim: Requires {threshold} Moroff shards',row['claimReason'])
   self.assertIn(row['combatReason'],row['reason']);self.assertIn(row['claimReason'],row['reason'])
   profile['roster']=[dict(definition=base)]
   row=qc.conditions(initial,profile)[0]
   self.assertIsNone(row['combatReason']);self.assertFalse(row['available'])
   initial[5]=[field(5,field(1,'unitshard_MOROFF')+field(2,threshold))]
   self.assertTrue(qc.conditions(initial,profile)[0]['available'])

 def test_other_unknown_claim_locks_remain_locked_alongside_squad_blockers(self):
  session=Session();q=quest('unknown','Win with Director Krennic');q['claimBlocked']='Additional game claim requirement is not verified'
  with patch.object(qc,'overview',return_value=[q]):row=qc.conditions({},session.account())[0]
  self.assertFalse(row['available']);self.assertIn('Krennic',row['combatReason']);self.assertIn('not verified',row['claimReason'])


class AttemptQuarantineTests(Harness):
 def ready(self,session):
  session.profile['roster']=[dict(definition='HERASYNDULLAS3',level=85,stars=7),dict(definition='CHOPPERS3',level=85,stars=7)]
  session._initial[21]=[field(1,HERA)+field(3,5)]
  return dict(id=HERA,parentId=HERA,description='Win 5 battles with Hera Syndulla and Chopper on your squad',kind='squad-win',base='HERASYNDULLAS3',requiredBases=['HERASYNDULLAS3','CHOPPERS3'],category='selftag_herasyndulla',current=0,target=5,remaining=5,available=True,reason=None)

 def plan(self,id='mission-a',squad='HERASYNDULLAS3'):
  return dict(id=id,identifier=field(1,id),squad=field(1,field(1,'unit-instance')+field(2,squad+':SEVEN_STAR')))

 def test_exact_hera_quest_is_native_and_ready_task_still_battles(self):
  session=Session();self.ready(session);session.advance=True
  rows=qc.conditions(session._initial,session.account())
  self.assertEqual(rows[0]['requiredBases'],['HERASYNDULLAS3','CHOPPERS3']);self.assertTrue(rows[0]['available'])
  with patch.object(qc,'battle_plan',return_value=self.plan()):result=self.run_quest(session)
  self.assertEqual([m for _,m,_ in session.calls],['BattleStart','BattleFinish'])
  self.assertEqual(result['results'][0]['status'],'progress verified')

 def test_unchanged_no_progress_cannot_replay_explicitly_or_after_15_minutes(self):
  session=Session();row=self.ready(session)
  with job_control.attach(dict(id='run')),patch.object(qc,'conditions',return_value=[row]),patch.object(qc,'battle_plan',return_value=self.plan()):
   first=self.run_quest(session)
   second=self.run_quest(session,questId=HERA)
   session.profile['serverTime']=1801
   third=self.run_quest(session)
  self.assertEqual([m for _,m,_ in session.calls],['BattleStart','BattleFinish'])
  self.assertTrue(any(r['status']=='no quest progress' and r['battleAttempted'] for r in first['results']))
  for result in (second,third):
   self.assertTrue(any(r['status']=='paused after no progress' and not r['battleAttempted'] for r in result['results']))
  self.assertEqual(sum('(no progress;' in call.args[0] for call in self.emit.call_args_list),1)

 def test_no_progress_quest_cannot_sneak_back_as_shared_companion(self):
  session=Session();row=self.ready(session)
  other=dict(row,id='other',base='BAZEMALBUS',requiredBases=['BAZEMALBUS'],description='Win with Baze Malbus')
  with job_control.attach(dict(id='run')),patch.object(qc,'conditions',return_value=[row]),patch.object(qc,'battle_plan',return_value=self.plan()) as plan:
   self.run_quest(session)
   with patch.object(qc,'conditions',return_value=[row,other]):self.run_quest(session)
  self.assertEqual(len(session.calls),4)
  self.assertEqual(plan.call_args.args[2]['id'],'other');self.assertEqual(plan.call_args.args[3],[])

 def test_changed_route_or_roster_allows_fresh_admission_but_new_energy_does_not(self):
  for change in ('mission','squad','roster'):
   with self.subTest(change=change):
    session=Session();row=self.ready(session);plan=self.plan()
    with job_control.attach(dict(id='run')),patch.object(qc,'conditions',return_value=[row]),patch.object(qc,'battle_plan',side_effect=lambda *a,**k:plan):
     self.run_quest(session,questId=HERA)
     session.profile['energy']=[dict(type=1,current=200)];session.profile['serverTime']=1801
     self.run_quest(session,questId=HERA);self.assertEqual(len(session.calls),2)
     if change=='mission':plan=self.plan('mission-b')
     elif change=='squad':plan=self.plan(squad='CHOPPERS3')
     else:session.profile['roster'][0]['level']=84
     self.run_quest(session,questId=HERA);self.assertEqual(len(session.calls),4)

 def test_new_run_or_account_does_not_inherit_known_no_progress_quarantine(self):
  session=Session();row=self.ready(session)
  with patch.object(qc,'conditions',return_value=[row]),patch.object(qc,'battle_plan',return_value=self.plan()):
   with job_control.attach(dict(id='run-a')):self.run_quest(session,questId=HERA)
   with job_control.attach(dict(id='run-b')):self.run_quest(session,questId=HERA)
   session.profile['allyCode']='444555666'
   with job_control.attach(dict(id='run-b')):self.run_quest(session,questId=HERA)
  self.assertEqual(len(session.calls),6)

 def test_failed_route_a_is_not_forgotten_after_failed_route_b(self):
  session=Session();row=self.ready(session);plan=self.plan()
  with job_control.attach(dict(id='run')),patch.object(qc,'conditions',return_value=[row]),patch.object(qc,'battle_plan',side_effect=lambda *a,**k:plan):
   self.run_quest(session,questId=HERA)
   plan=self.plan('mission-b');self.run_quest(session,questId=HERA)
   self.assertEqual(len(session.calls),4)
   plan=self.plan();self.run_quest(session,questId=HERA)
   self.assertEqual(len(session.calls),4)

 def test_unchanged_quarantine_never_funds_another_refill(self):
  session=Session();row=self.ready(session)
  with job_control.attach(dict(id='run')),patch.object(qc,'conditions',return_value=[row]):
   with patch.object(qc,'battle_plan',return_value=self.plan()):self.run_quest(session)
   with patch('energy_refills.enabled',return_value=True),patch('energy_refills.refill') as refill,patch.object(qc,'battle_plan',side_effect=lambda *a,**kw:self.plan() if kw.get('require_energy') is False else None):
    self.run_quest(session,questId=HERA,crystalLimit=100)
   refill.assert_not_called();self.assertEqual(len(session.calls),2)

 def test_changed_verified_enemy_evidence_allows_fresh_route_after_no_progress(self):
  session=Session();row=self.ready(session);row['enemyCategory']='profession_jedi'
  with job_control.attach(dict(id='run')),patch.object(qc,'conditions',return_value=[row]),patch.object(qc,'battle_plan',return_value=self.plan()),patch.object(qc.campaign_enemies,'capture',return_value=dict(units=[dict(categories=['profession_jedi'])])):
   self.run_quest(session,questId=HERA);self.run_quest(session,questId=HERA)
   self.assertEqual(len(session.calls),2)
   session._campaign_enemy_catalogue={'node':dict(campaign='C01D',categories=['profession_jedi'],units=[])}
   self.run_quest(session,questId=HERA);self.assertEqual(len(session.calls),4)

 def test_ambiguous_start_finish_missing_packet_and_reconciliation_read_never_replay(self):
  for failure in ('BattleStart','BattleFinish','missing-data','read'):
   with self.subTest(failure=failure):
    session=Session();row=self.ready(session)
    if failure=='missing-data':session.missing_data=True
    elif failure!='read':session.failure=(failure,TimeoutError())
    original=session.account
    def account():
     if failure=='read' and session.calls:raise TimeoutError()
     return original()
    with patch.object(session,'account',side_effect=account),patch.object(qc,'conditions',return_value=[row]),patch.object(qc,'battle_plan',return_value=self.plan()):
     with job_control.attach(dict(id='run-a')):first=self.run_quest(session)
    count=len(session.calls);session.failure=None;session.missing_data=False;session.profile['serverTime']=9999
    session.profile['roster'][0]['level']=84
    with patch.object(qc,'conditions',return_value=[row]),patch.object(qc,'battle_plan',return_value=self.plan('changed')):
     with job_control.attach(dict(id='run-b')):second=self.run_quest(session,questId=HERA)
    self.assertEqual(len(session.calls),count);self.assertIsNotNone(first['error'])
    self.assertTrue(any(r['status']=='battle reconciliation required' for r in second['results']))

 def test_native_rejection_cannot_be_replayed_in_same_run(self):
  session=Session();row=self.ready(session);session.failure=('BattleStart',RpcError(3))
  with job_control.attach(dict(id='run')),patch.object(qc,'conditions',return_value=[row]),patch.object(qc,'battle_plan',return_value=self.plan()):
   self.run_quest(session);self.run_quest(session,questId=HERA)
  self.assertEqual(len(session.calls),1)

 def test_cancellation_after_dispatch_propagates_and_cannot_replay_on_later_call(self):
  for method in ('BattleStart','BattleFinish'):
   session=Session();row=self.ready(session);session.failure=(method,job_control.JobCancelled())
   with self.subTest(method=method),patch.object(qc,'conditions',return_value=[row]),patch.object(qc,'battle_plan',return_value=self.plan()):
    with self.assertRaises(job_control.JobCancelled):self.run_quest(session)
    count=len(session.calls);session.failure=None
    with job_control.attach(dict(id='new-run')):self.run_quest(session,questId=HERA)
    self.assertEqual(len(session.calls),count)

 def test_missing_or_changed_saved_counter_is_uncertain_instead_of_zero_progress(self):
  for missing in (True,False):
   session=Session();row=self.ready(session);original=session.rpc
   def rpc(*args):
    response=original(*args)
    if args[1]=='BattleFinish':session._initial[21]=[] if missing else [field(1,HERA)+field(3,6)]
    return response
   with self.subTest(missing=missing),patch.object(session,'rpc',side_effect=rpc),patch.object(qc,'conditions',return_value=[row]),patch.object(qc,'battle_plan',return_value=self.plan()):
    first=self.run_quest(session);count=len(session.calls)
    with job_control.attach(dict(id='new-run')):self.run_quest(session,questId=HERA)
    self.assertEqual(len(session.calls),count);self.assertIsNotNone(first['error'])
    self.assertEqual(first['results'][0]['status'],'quest progress unconfirmed')

 def test_quarantine_capacity_fails_closed_instead_of_evicting_ambiguous_attempts(self):
  attempts=cache.Attempts();context=('account','run',None)
  for index in range(cache.MAX_REPORTS+1):attempts.remember(context,dict(id=str(index)),'dep','route','battle reconciliation required','unknown',True)
  self.assertEqual(len(attempts.rows),cache.MAX_REPORTS)
  self.assertTrue(attempts.held(context,dict(id='new'),'dep'))


if __name__=='__main__':unittest.main()
