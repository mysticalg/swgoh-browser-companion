"""Run one selected companion job against each separately saved account."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from snapshot_policy import expected_final_snapshots
import copy
import re
import traceback
import session_store
from protocol import Session
import job_control

SUPPORTED_PATHS={
 '/api/dailies/run','/api/events/scan','/api/events/run',
 '/api/free/claim-all','/api/free/retry-declined','/api/inbox/claim-all',
 '/api/units/unlock-all','/api/bronzium/spend-all','/api/refresh',
}
CRYSTAL_LIMIT_ACTIONS={'smart.run','quests.complete','conquest.run','farming.run','mods.farm','campaigns.run','resources.convert-one','resources.farm-available'}

def _crystal_spend(action,result):
 if not isinstance(result,dict):return 0
 value=result.get('crystalsSpent')
 if type(value) is int:return max(0,value)
 value=result.get('spent')
 if type(value) is int and action in CRYSTAL_LIMIT_ACTIONS:return max(0,value)
 if isinstance(value,dict):
  amount=value.get('2',value.get(2,0))
  if type(amount) is int:return max(0,amount)
 return 0

def _per_account_payload(path,payload,total,count,index):
 value=copy.deepcopy(payload);allowance=int(total or 0)
 action=path.removeprefix('/api/action/') if path.startswith('/api/action/') else ''
 if 'crystalLimit' in value or action in CRYSTAL_LIMIT_ACTIONS:value['crystalLimit']=allowance
 limits=value.get('limits')
 if action=='shop.buy' and isinstance(limits,dict):
  key=next((k for k in ('2',2) if k in limits),None)
  if key is not None:limits[key]=min(limits[key],allowance)
 shop_limits=value.get('shopLimits')
 if isinstance(shop_limits,dict):
  key=next((k for k in ('2',2) if k in shop_limits),None)
  if key is not None:shop_limits[key]=min(shop_limits[key],allowance)
 return value

def _run_activity(path,payload,session,progress):
 if path.startswith('/api/action/'):
  from actions import ACTIONS,execute
  action=path.removeprefix('/api/action/')
  if action not in ACTIONS or ACTIONS[action].get('internal'):raise ValueError('This activity cannot run across accounts')
  return execute(action,session,payload,progress)
 # Alt refresh displays resources and portraits; the selected account is fully
 # refreshed once by the parent worker. Reuse the just-loaded compact snapshot
 # instead of constructing five unused quest/upgrade/resource plans here.
 if path=='/api/refresh':return session.account(compact=True),dict(refreshed=True)
 if path=='/api/inbox/claim-all':
  from inbox import claim_all
  return claim_all(session)
 if path in ('/api/free/claim-all','/api/free/retry-declined'):
  if path.endswith('retry-declined'):session._free_declined={}
  from free_rewards import claim_all_free
  return claim_all_free(session)
 if path=='/api/events/scan':
  from events import scan_events
  return scan_events(session)
 if path=='/api/events/run':
  from events import run_events
  profile,result,claims=run_events(session,progress)
  return profile,dict(result=result,claims=claims)
 if path=='/api/units/unlock-all':
  from unlocks import unlock_available
  return unlock_available(session,progress)
 if path=='/api/bronzium/spend-all':
  from activities import spend_ally_points
  return spend_ally_points(session,progress,lambda:bool(job_control.current() and job_control.current()['event'].is_set()))
 if path=='/api/dailies/run':
  from activities import run_resource_dailies,run_challenge_dailies,run_arena_daily,run_coliseum_daily,run_galactic_war_daily
  from free_rewards import claim_all_free
  profile,results=run_resource_dailies(session,progress)
  profile,values=run_challenge_dailies(session,progress);results+=values
  profile,values=run_arena_daily(session);results+=values;progress({'results':results,'current':'Arena dailies'})
  profile,values=run_coliseum_daily(session);results+=values;progress({'results':results,'current':'Coliseum dailies'})
  profile,values=run_galactic_war_daily(session);results+=values;progress({'results':results,'current':'Galactic War dailies'})
  profile,claims=claim_all_free(session)
  return profile,dict(results=results,claims=claims)
 raise ValueError('This function is not available in multi-account mode')

def run(path,payload,accounts,progress):
 if path not in SUPPORTED_PATHS and not re.fullmatch(r'/api/action/[A-Za-z0-9_.-]+',path):
  raise ValueError('Choose a supported account activity to run across saved accounts')
 if not isinstance(payload,dict):raise ValueError('Activity options must be an object')
 if not accounts:raise ValueError('Link and save at least one account before running across alts')
 if 'selectedAllyCodes' in payload:
  selected=payload['selectedAllyCodes']
  known={row['allyCode'] for row in accounts}
  if (path!='/api/action/smart.run' or not isinstance(selected,list) or not selected
      or any(type(code) is not str or code not in known for code in selected)
      or len(set(selected))!=len(selected)):
   raise ValueError('Choose distinct saved accounts for Smart Complete')
  for row in accounts:
   if row['allyCode'] not in selected:
    progress(row['allyCode'],dict(name=row.get('name'),current='Not included in this run',ok=True,skipped=True))
  accounts=[row for row in accounts if row['allyCode'] in selected]
  payload={key:value for key,value in payload.items() if key!='selectedAllyCodes'}
 if len(accounts)>1 and path.startswith('/api/action/'):
  from actions import ACTIONS
  if ACTIONS.get(path.removeprefix('/api/action/'),{}).get('singleAccountOnly'):
   if path.startswith('/api/action/mods.'):raise ValueError('Select one account to review or sell mods manually.')
   raise ValueError('Select one account explicitly for guild or ally changes.')
 snapshot_owner={'/api/action/smart.run':'Smart Complete','/api/action/coliseum.run':'Coliseum'}.get(path)
 if snapshot_owner:
  import account_updates
  if any(cls.__module__=='protocol' and cls.__name__=='Session' for cls in Session.__mro__):account_updates.install(Session)
  account_updates.ensure_running_binding();account_updates.pin_smart_batch_display()
 total=0
 if path in ('/api/action/smart.run','/api/action/quests.complete'):
  # Match the single-account default. A shop sub-limit cannot authorize
  # crystals for a run whose overall limit was omitted or malformed.
  total=payload.get('crystalLimit',0)
  if type(total) is not int or not 0<=total<=100000:raise ValueError('Set a valid per-account crystal limit')
 elif type(payload.get('crystalLimit')) is int:total=max(0,payload['crystalLimit'])
 elif isinstance(payload.get('limits'),dict):
  value=payload['limits'].get('2',payload['limits'].get(2,0));total=value if type(value) is int else 0
 elif isinstance(payload.get('shopLimits'),dict):
  value=payload['shopLimits'].get('2',payload['shopLimits'].get(2,0));total=value if type(value) is int else 0
 import operation_progress
 results={};active=job_control.current();run_context=getattr(operation_progress._local,'run',None)
 def one(row,index):
  account_id=row['allyCode'];name=row.get('name') or 'SWGoH account'
  phase='loading saved session'
  with operation_progress.attach(run_context),operation_progress.account(name),job_control.attach(active):
   try:
    job_control.checkpoint();progress(account_id,dict(name=name,current='Loading saved session'))
    record=session_store.load(account_id)
    if not record:raise RuntimeError('No saved session for this account')
    session=Session(record);session.connection_source='saved-game-session';session.saved_session=True
    phase='checking saved session'
    if not session.active():raise RuntimeError('The saved game session is inactive; link the running game before continuing')
    phase='refreshing account snapshot'
    progress(account_id,dict(name=name,current='Loading account snapshot'))
    if snapshot_owner:
     import account_planning,operation_log,time
     initial_counts=account_planning.counts(session)
     operation_log.emit(f'{snapshot_owner} initial account snapshot (1/2)')
    profile=session.account(compact=True);actual=str(profile.get('allyCode') or '').replace('-','')
    phase='checking saved account identity'
    if account_id!='legacy' and actual!=str(account_id):raise RuntimeError('Saved session returned a different Ally Code; no action was sent')
    if snapshot_owner:
     # This exact Session has just loaded and identity-checked the account.
     # The tracked activity consumes this one-use seed as its starting snapshot.
     session._smart_start_snapshot=(copy.deepcopy(profile),copy.deepcopy(session._initial),time.monotonic(),initial_counts) if hasattr(session,'_initial') else None
    local_payload=_per_account_payload(path,payload,total,len(accounts),index)
    def report(value):
     current=value.get('current') if isinstance(value,dict) else None
     # Forward cumulative, receipt-derived totals so the browser can show newly
     # gained items while the current alt is still running.
     safe={k:value[k] for k in ('phase','completed','total','crystalsSpent','crystalLimit','spent','sims','battles','status','rewards','rewardReceipts','stageFailures','warnings','completedWithErrors','accountUnavailable','reconciliationNeeded','spendingUncertain','blockedTasks') if isinstance(value,dict) and k in value}
     local=getattr(session,'_smart_snapshot',None)
     displayed=local.profile if local is not None and local.profile is not None else profile
     progress(account_id,dict(name=name,portraitId=displayed.get('portraitId',''),roster=copy.deepcopy(displayed.get('roster',[])),current=current,progress=safe))
    phase='running selected activity'
    profile,result=_run_activity(path,local_payload,session,report)
    if snapshot_owner and isinstance(result,dict):
     result=dict(result,accountCalls=account_planning.delta(initial_counts,account_planning.counts(session)))
    phase='checking activity result and crystal use'
    spent=_crystal_spend(path.removeprefix('/api/action/') if path.startswith('/api/action/') else '',result)
    if isinstance(result,dict) and result.get('crystalsSpent') is not None:spent=max(0,result['crystalsSpent'])
    problem=result.get('error') if isinstance(result,dict) else None
    warnings=bool(isinstance(result,dict) and (result.get('completedWithErrors') or result.get('stageFailures') or result.get('warnings')))
    if isinstance(result,dict) and not problem:
     if result.get('reconciliationIssues'):problem='Final account verification found differences'
     elif result.get('accountUnavailable'):problem='Account session unavailable'
     elif result.get('spendingUncertain'):problem='Spending could not be confirmed'
     elif result.get('reconciliationNeeded'):problem='Account activity needs reconciliation'
    if spent>total:problem='This account exceeded its own crystal limit; stop and refresh before further actions'
    entry=dict(allyCode=account_id,name=name,portraitId=profile.get('portraitId',''),roster=profile.get('roster',[]),ok=not bool(problem or warnings),completedWithErrors=bool(problem or warnings),current=(f"Needs attention · {problem}" if problem else 'Completed with errors · see task warnings' if warnings else f"Finished · {spent} crystals used" if spent else 'Finished'),crystalsSpent=spent,crystalLimit=total,result=result)
    daily_proof=(result.get('finalDailyProof') or {}) if isinstance(result,dict) else {}
    if (isinstance(result,dict) and not problem and result.get('dailyIncomplete') and daily_proof.get('verified')
        and not result.get('stageFailures') and not result.get('warnings')):
     pending=[row['description'] for row in daily_proof.get('remaining',[]) if 'complete_all_dailies' not in row.get('id','')]
     entry['current']='Dailies remaining · '+('; '.join(pending) or 'Daily reward pickup')
    deferred=result.get('coliseumDeferred') if isinstance(result,dict) else None
    if deferred and not problem and not result.get('stageFailures') and not result.get('warnings'):
     other=[r for r in daily_proof.get('remaining',[]) if not r['id'].startswith('daily_coliseum_battle_') and 'complete_all_dailies' not in r['id']]
     # The durable continuation now owns the full daily pass. This is waiting,
     # not completion, even when other daily objectives also remain.
     resumes_dailies=bool(deferred.get('finishRemainingDailies'))
     waiting=not bool(other) or resumes_dailies
     entry.update(coliseumDeferred=deferred,waitingForFreeAttempts=waiting and deferred.get('phase','coliseum')=='coliseum',waitingForDailyResume=resumes_dailies)
     if waiting:entry.update(current=deferred['reason'],ok=False,completedWithErrors=False)
    if isinstance(result,dict):
     entry.update({k:result[k] for k in ('stageFailures','warnings','accountUnavailable','reconciliationNeeded','spendingUncertain','blockedTasks') if k in result})
     if not problem and not result.get('dailyIncomplete') and result.get('finishedScan') and result.get('skippedTasks') and (result.get('snapshotStats') or {}).get('remoteSnapshots')==expected_final_snapshots(result.get('snapshotStats') or {}) and spent<=total:
      count=len(result['skippedTasks'])
      entry.update(current=f"Finished with {count} skipped task"+('s' if count!=1 else ''),finishedWithSkippedTasks=True)
    if isinstance(result,dict) and not problem and not warnings:
     summary=result.get('questSummary') or {}
     if summary.get('verified') and summary.get('remaining'):
      entry['current']=f"Scan finished · {summary['remaining']} quests remaining"
     elif summary and not summary.get('verified'):
      entry.update(ok=False,completedWithErrors=True,current='Quest progress unverified')
     elif path=='/api/action/quests.complete' and not result.get('complete') and result.get('remaining'):
      entry['current']=f"Scan finished · {len(result['remaining'])} quests remaining"
    if entry.get('waitingForFreeAttempts') and not problem:entry['current']=deferred['reason']
    from smart_reset_periods import confirmed_reset_pause
    if (isinstance(result,dict) and result.get('pausedForDailyReset') and confirmed_reset_pause(result)
        and not problem and not warnings):
     entry.update(ok=False,completedWithErrors=False,pausedForDailyReset=True,current='Paused at daily reset · run Smart Complete for the new day')
    if problem:entry['error']=str(problem)[:240]
    return entry
   except job_control.JobCancelled:
    raise
   except Exception as failure:
    if isinstance(failure,(RuntimeError,ValueError)):
     detail=str(failure)[:200]
    elif isinstance(failure,TimeoutError):
     detail='Network request timed out'
    else:
     frames=traceback.extract_tb(failure.__traceback__)
     source=next((frame for frame in reversed(frames) if frame.name not in ('one','run')),None)
     source_file=source.filename.replace('\\','/').rsplit('/',1)[-1] if source else ''
     location=f' at {source_file}:{source.lineno} ({source.name})' if source else ''
     detail=f'{type(failure).__name__}{location}; details hidden'
    message=f'{phase}: {detail}'
    operation_log=__import__('operation_log').emit
    operation_log(f'{name}: {message}','warning')
    return dict(allyCode=account_id,name=name,ok=False,current='Failed · '+phase,error=message)
 # Each account has an independent authenticated Session and full own budget.
 # Start all saved accounts together; don't leave later alts behind a fixed cap.
 with ThreadPoolExecutor(max_workers=len(accounts),thread_name_prefix='swgoh-alt') as pool:
  futures={pool.submit(one,row,i):row for i,row in enumerate(accounts)}
  for future in as_completed(futures):
   # Cancellation is broadcast to every account before its next request.
   active=job_control.current()
   if active and active['event'].is_set():
    for pending in futures:pending.cancel()
    job_control.checkpoint()
   row=futures[future]
   try:entry=future.result()
   except job_control.JobCancelled:raise
   except Exception as failure:
    entry=dict(allyCode=row['allyCode'],name=row.get('name') or 'SWGoH account',ok=False,error=str(failure) if isinstance(failure,(RuntimeError,ValueError)) else 'The account activity could not be confirmed.')
   results[entry['allyCode']]=entry;progress(entry['allyCode'],entry)
 rows=[results[row['allyCode']] for row in accounts if row['allyCode'] in results]
 spent=sum(row.get('crystalsSpent',0) for row in rows)
 # Labels need not be unique. Classify each result before formatting names.
 failures=[row for row in rows if not row.get('ok')]
 waiting=[];deferred_waiting=[];skipped=[];actual_failures=[];reset_paused=[];energy_waiting=[]
 for row in failures:
  if row.get('pausedForDailyReset'):reset_paused.append(row['name'])
  elif row.get('waitingForFreeAttempts'):deferred_waiting.append(row['name'])
  elif row.get('waitingForDailyResume'):energy_waiting.append(row['name'])
  elif not row.get('error') and row.get('current','').startswith('Dailies remaining · '):waiting.append(row['name'])
  elif row.get('finishedWithSkippedTasks'):skipped.append(row['name'])
  else:actual_failures.append(row['name'])
 summary='Some accounts did not finish successfully: '+', '.join(actual_failures) if actual_failures else None
 if skipped:summary=(summary+'; completed with skipped tasks: ' if summary else 'Completed with skipped tasks: ')+', '.join(skipped)
 if waiting:summary=(summary+'; daily objectives remain: ' if summary else 'Daily objectives remain: ')+', '.join(waiting)
 queued_summary='Queued for the next free Coliseum reset: '+', '.join(deferred_waiting) if deferred_waiting else None
 if energy_waiting:queued_summary=(queued_summary+'; waiting for daily energy: ' if queued_summary else 'Queued for daily energy: ')+', '.join(energy_waiting)
 return dict(path=path,accounts=rows,crystalLimit=total,totalCrystalLimit=total*len(accounts),budgetMode='per-account',crystalsSpent=spent,parallelLimit=len(accounts),completedWithErrors=bool(waiting or skipped or actual_failures or spent>total*len(accounts)),waitingForFreeAttemptsAccounts=deferred_waiting,waitingForDailyEnergyAccounts=energy_waiting,waitingStatus=queued_summary,dailyResetAccounts=reset_paused,dailyIncompleteAccounts=waiting,finishedWithSkippedTasksAccounts=skipped,failedAccounts=actual_failures,error='Combined account crystal limits were exceeded; stop and refresh before any further actions.' if spent>total*len(accounts) else summary,running=False)
