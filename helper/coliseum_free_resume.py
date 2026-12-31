"""Resume the same native daily period after free Coliseum reset; never buy attempts."""
import json,threading,time,sys,math
from datetime import datetime,timezone
from pathlib import Path
import runtime_config
from protocol import account_snapshot,native_session
import coliseum_roster,job_control
_path=runtime_config.data_directory()/'coliseum-free-resume-v1.json'
_lock=globals().get('_lock') or threading.RLock()
_RESET_PREFLIGHT_REASON='No newly available native free attempts were confirmed'

def load():
 if not _path.exists():return {}
 data=json.loads(_path.read_text(encoding='utf8'))
 if not isinstance(data,dict) or data.get('schema')!=1 or not isinstance(data.get('accounts'),dict):raise ValueError('Invalid deferred Coliseum history; no retry sent')
 rows=data['accounts']
 for code,row in rows.items():
  if not isinstance(code,str) or not code.isdigit() or not isinstance(row,dict) or row.get('status') not in ('queued','dispatching','paused','complete','expired','removed'):raise ValueError('Invalid deferred Coliseum account')
  if any(type(row.get(k)) not in (int,float) or not 0<row[k]<10**11 for k in ('nextRunAt','expiresAt')):raise ValueError('Invalid deferred Coliseum deadline')
  if not isinstance(row.get('questId'),str) or not row['questId'].startswith('daily_coliseum_battle_'):raise ValueError('Invalid deferred Coliseum objective')
  if row.get('phase','coliseum') not in ('coliseum','energy') or type(row.get('energyPasses',0)) is not int or not 0<=row.get('energyPasses',0)<=3:raise ValueError('Invalid deferred daily continuation')
 return rows

def save(rows):
 _path.parent.mkdir(parents=True,exist_ok=True);temp=_path.with_suffix('.tmp')
 temp.write_text(json.dumps(dict(schema=1,accounts=rows),indent=2),encoding='utf8');temp.replace(_path)

def pending(profile):
 rows=[q for q in profile.get('dailies',[]) if q.get('id','').startswith('daily_coliseum_battle_')]
 if len(rows)!=1:return None
 q=rows[0]
 return q if not q.get('claimed') and type(q.get('current')) is int and type(q.get('target')) is int and q['current']<q['target']==1 else None

def finished(profile,quest_id):
 rows=[q for q in profile.get('dailies',[]) if q.get('id')==quest_id]
 return len(rows)==1 and type(rows[0].get('target')) is int and rows[0]['target']==1 and (rows[0].get('claimed') is True or type(rows[0].get('current')) is int and rows[0]['current']>=1)


def _cap_context(state):
 """Bind a reset to the current native free mission, not a missing counter."""
 tier=state.get('tier');maximum=state.get('maxAttempts')
 if (type(tier) is not int or tier<1 or type(maximum) is not int or maximum<1
     or type(state.get('dayIndex')) is not int
     or any(type(state.get(k)) is not str or not state[k] for k in ('eraId','boss','bossStatusId'))):return None
 key=f"ERA:COLISEUM:{state['boss']}:4:DIFF{tier:02d}"
 mission=coliseum_roster.MISSIONS.get(key)
 if (not mission or mission.get('cost') or mission.get('conditionalCost')
     or coliseum_roster.CAPS.get(mission.get('cap'),{}).get('maxActions')!=maximum):return None
 return dict(eraId=state['eraId'],bossStatusId=state['bossStatusId'],missionId=key,capId=mission['cap'],freeMax=maximum,dayIndex=state['dayIndex'])

def _window(era_id,now):
 if type(era_id) is not str or type(now) not in (int,float) or not math.isfinite(now):return None
 era=coliseum_roster.ERAS.get(era_id)
 if not era:return None
 try:
  matches=[(i,w) for i,w in enumerate(era['schedule']) if coliseum_roster._seconds(w['startTime'])<=now<coliseum_roster._seconds(w['reviewTime'])]
  if len(matches)!=1:return None
  index,window=matches[0];boss=era['bosses'][window['bossIndex']]['identifier']
  return dict(index=index,dayIndex=window['eraDayIndex'],bossStatusId=coliseum_roster._boss_status_id(boss),boss=boss['campaignNodeId'],start=coliseum_roster._seconds(window['startTime']),end=coliseum_roster._seconds(window['endTime']))
 except (KeyError,TypeError,ValueError,IndexError):return None

def _context_source(context,now):
 if (not isinstance(context,dict) or set(context)!={'eraId','bossStatusId','missionId','capId','freeMax','dayIndex'}
     or any(type(context.get(k)) is not str for k in ('eraId','bossStatusId','missionId','capId'))
     or type(context.get('freeMax')) is not int or context['freeMax']<1 or type(context.get('dayIndex')) is not int):return None
 window=_window(context.get('eraId'),now);mission=coliseum_roster.MISSIONS.get(context.get('missionId'))
 if not window or not mission:return None
 expected=_cap_context(dict(eraId=context.get('eraId'),boss=window['boss'],bossStatusId=window['bossStatusId'],dayIndex=window['dayIndex'],tier=int(mission['mission'][4:]) if mission.get('mission','').startswith('DIFF') and mission['mission'][4:].isdigit() else None,maxAttempts=coliseum_roster.CAPS.get(mission.get('cap'),{}).get('maxActions')))
 return window if context==expected else None

def _context_transition(original,current,row,now):
 old_window=_context_source(original,row.get('scheduledAt'));new_window=_context_source(current,now)
 if not old_window or not new_window or original['eraId']!=current['eraId']:return False
 if old_window['index']==new_window['index']:return original==current
 # The expected native boss rotation is legitimate; unrelated/stale contexts
 # and skipped windows never authorize an old queued action.
 return (new_window['index']==old_window['index']+1 and old_window['end']==new_window['start']==row['nextRunAt'])

def _cap_reset_proof(initial,state,reset,now,*,expired):
 """Require an explicit, unpurchased native cap with the exact queued expiry."""
 from protocol import decode,first,text
 context=state if 'missionId' in state else _cap_context(state)
 if not context or type(reset) not in (int,float) or not math.isfinite(reset):return None
 mission=coliseum_roster.MISSIONS[context['missionId']]
 scope=f"PVE:ERA:COLISEUM:NORMAL_DIFF:{mission['node']}"
 aliases={context['capId'],scope,scope+':'+mission['mission']};matches=[]
 try:
  for raw in initial.get(33,[]):
   cap=decode(raw)
   if text(cap,1) not in aliases:continue
   if any(len(v)!=1 for v in cap.values()):return None
   used,purchases,expires,deadline=first(cap,2),first(cap,3),first(cap,5,1),first(cap,4)
   if (type(used) is not int or used!=context['freeMax'] or type(purchases) is not int or purchases!=0
       or type(expires) is not int or expires!=1 or type(deadline) is not int or deadline<=0):return None
   deadline=coliseum_roster._seconds(deadline)
   if deadline!=reset or (deadline<=now)!=expired:return None
   matches.append((text(cap,1),used,purchases,deadline))
 except (ValueError,TypeError,KeyError):return None
 if not matches or len({r[0] for r in matches})!=len(matches):return None
 return dict(context,used=context['freeMax'],purchaseCount=0,resetAt=reset)

def _reset_available(initial,state,profile,row):
 """An expired known cap can reset before its zero-use replacement exists."""
 now=profile.get('serverTime');scheduled=row.get('scheduledAt');reset=row.get('nextRunAt');end=row.get('expiresAt')
 if (any(type(v) not in (int,float) or not math.isfinite(v) for v in (now,scheduled,reset,end))
     or not 0<scheduled<reset<=now<end or state.get('counterKnown') is not False
     or state.get('used')!=0 or type(state.get('remaining')) is not int or state['remaining']<1
     or state.get('reason') is not None):return False
 current=_cap_context(state);original_context=row.get('nativeResetContext')
 if original_context is None:
  # Legacy queues did not retain a boss identity. Reconstruct only from an
  # explicit old cap still present in this fresh native account snapshot.
  old_state=coliseum_roster.status(initial,scheduled)
  if (old_state.get('counterKnown') is not True or old_state.get('remaining')!=0
      or old_state.get('used')!=old_state.get('maxAttempts') or old_state.get('resetAt')!=reset):return False
  original_context=_cap_context(old_state)
 if not current or not _context_transition(original_context,current,row,now):return False
 proof=_cap_reset_proof(initial,original_context,reset,now,expired=True)
 if not proof:return False
 original=row.get('nativeResetProof')
 if original is not None and (not isinstance(original,dict) or original!=dict(proof,observedAt=scheduled)):return False
 # Ordinary native admission still checks the current boss, free mission,
 # cooldown, owned/loaned roster and all current squad requirements.
 return coliseum_roster.plan(initial,now) is not None

def _reset_context_matches(state,row,now):
 context=_cap_context(state);original=row.get('nativeResetContext');proof=row.get('nativeResetProof')
 if original is not None and not _context_transition(original,context,row,now):return False
 if proof is not None:
  if not original or proof!=dict(original,used=original['freeMax'],purchaseCount=0,resetAt=row['nextRunAt'],observedAt=row.get('scheduledAt')):return False
 return True

def candidate(initial,profile):
 q=pending(profile);now=profile.get('serverTime',0);end=profile.get('dailyResetAt',0)
 if (not q or profile.get('dailyResetVerified') is not True
     or any(type(v) not in (int,float) or not math.isfinite(v) for v in (now,end)) or not 0<now<end):return None
 state=coliseum_roster.status(initial,now);reset=state.get('resetAt')
 if state.get('counterKnown') is not True or state.get('remaining')!=0 or state.get('used')!=state.get('maxAttempts') or state.get('maxAttempts',0)<=0:return None
 if type(reset) not in (int,float) or not math.isfinite(reset) or not now<reset<end:return None
 item=dict(questId=q['id'],nextRunAt=reset,expiresAt=end,status='queued',scheduledAt=now,phase='coliseum',finishRemainingDailies=True)
 context=_cap_context(state)
 if context:item['nativeResetContext']=context
 proof=_cap_reset_proof(initial,state,reset,now,expired=False)
 if proof:item['nativeResetProof']=dict(proof,observedAt=now)
 return item

def label(row):return ('Waiting for daily energy' if row.get('phase')=='energy' else 'Waiting for free Coliseum attempts')+' · automatic retry '+datetime.fromtimestamp(row['nextRunAt'],timezone.utc).strftime('%d %b %H:%M UTC')

def daily_claims_complete(profile):
 rows=profile.get('dailies',[]);ids=[row.get('id') for row in rows]
 return bool(rows) and len(set(ids))==len(rows) and all(isinstance(row.get('id'),str) and row['id'] and type(row.get('target')) is int and row['target']>0 and row.get('claimed') is True for row in rows)

def energy_retry_at(initial,profile,expires):
 """One bounded new-work wake time from native regen and usable cleared nodes.

 Only the energy daily plus its aggregate reward may remain. No estimates
 authorize a game action: the next dispatch rereads native state and Smart
 still checks actual energy, costs, counters and reward receipts.
 """
 import activities,farming
 rows=[r for r in profile.get('dailies',[]) if not r.get('claimed')]
 targets=activities.daily_energy_targets(profile)
 if not targets or any(r['id'] not in activities.DAILY_ENERGY_TYPES and 'complete_all_dailies' not in r['id'] for r in rows):return None
 if farming.balance(profile,15)<=0:return None
 now=profile['serverTime'];window=int(expires-now)-60
 if window<60:return None
 costs={}
 for node in farming.nodes(initial,profile):
  if not node.get('blocked') and type(node.get('cost')) is int and node['cost']>0:
   kind=node['energyType'];costs[kind]=min(costs.get(kind,node['cost']),node['cost'])
 energy={e['type']:e for e in profile.get('energy',[])}
 def enough(delay):
  for target in targets:
   usable=0
   for kind in target['types']&costs.keys():
    e=energy.get(kind,{})
    current=e.get('current');maximum=e.get('maximum');rate=e.get('regenSeconds')
    if type(current) is not int or current<0 or type(maximum) is not int or maximum<=0:continue
    restored=min(max(0,maximum-current),int(delay/rate)) if type(rate) in (int,float) and math.isfinite(rate) and rate>0 else 0
    usable+=(current+restored)//costs[kind]*costs[kind]
   if usable<target['remaining']:return False
  return True
 if not enough(window):return None
 low,high=60,window
 while low<high:
  middle=(low+high)//2
  if enough(middle):high=middle
  else:low=middle+1
 return now+low

def public_item(item):return dict(item,reason=label(item),freeOnly=True,requiresCompanionRunning=True,finishRemainingDailies=True)

def record(session,profile,result,*,confirmed):
 if not confirmed or not native_session(session) or result.get('reconciliationNeeded') or result.get('accountUnavailable') or result.get('spendingUncertain'):return None
 code=str(profile.get('allyCode') or '')
 if not code.isdigit():return None
 with _lock:
  rows=load();old=rows.get(code);q=pending(profile)
  if result.get('stageFailures') or result.get('error') or result.get('warnings'):return None
  if old and daily_claims_complete(profile):
   rows[code]=dict(old,status='complete');save(rows);return None
  if old and old.get('phase')=='energy' and old['expiresAt']==profile.get('dailyResetAt') and old['status']=='queued':return public_item(old)
  item=candidate(session._initial,profile)
  if not item:return None
  if old and old['questId']==item['questId'] and old['expiresAt']==item['expiresAt'] and old['status'] in ('dispatching','paused'):return None
  rows[code]=item;save(rows)
 return public_item(item)

def report(session,local,profile,result,*,reconciled):
 if not result.get('coliseumRoutine'):return
 try:
  item=record(session,profile,result,confirmed=bool(reconciled and local.valid and not local.dirty))
  if item:
   result['coliseumDeferred']=item
   result.setdefault('results',[]).append(dict(activity='Coliseum daily continuation',status='waiting',reason=item['reason']))
 except (ValueError,OSError):
  result.setdefault('warnings',[]).append('Coliseum continuation could not be saved; inspect the local queue before retrying')

def _update(code,status,reason=None):
 with _lock:
  rows=load()
  if code in rows:
   rows[code]=dict(rows[code],status=status,reason=reason);save(rows)

def run(session,payload,progress):
 if payload:raise ValueError('The free Coliseum continuation takes no spending options')
 profile=account_snapshot(session);code=str(profile.get('allyCode') or '')
 with _lock:row=load().get(code)
 def stop(status,reason):
  _update(code,status,reason)
  result=dict(results=[dict(activity='Free Coliseum continuation',status=status,reason=reason)],error=reason if status=='paused' else None,crystalsSpent=0,running=False,automaticDailyContinuationStatus=status)
  if status=='queued':
   with _lock:current=load().get(code)
   if current:result.update(coliseumDeferred=public_item(current),automaticFreeColiseumContinuation=True)
  return profile,result
 if not row or row['status']!='dispatching':return stop(row['status'] if row and row['status'] in ('complete','expired','removed') else 'paused','No dispatched free-reset continuation is active')
 now=profile['serverTime'];q=pending(profile)
 if now>=row['expiresAt']:return stop('expired','The original daily period has ended; no old action was sent')
 if profile.get('dailyResetVerified') is not True or profile.get('dailyResetAt')!=row['expiresAt']:return stop('paused','The native daily period changed; no action sent')
 coliseum_done=finished(profile,row['questId'])
 if coliseum_done and daily_claims_complete(profile):return stop('complete','All current daily rewards are already claimed')
 if not q and not coliseum_done:return stop('paused','No unique original daily counter is available; no action sent')
 if q and q['id']!=row['questId']:return stop('paused','The native daily objective changed; no action sent')
 if row.get('phase')=='energy' and not coliseum_done:return stop('paused','The confirmed Coliseum daily changed; no automatic replay')
 if now<row['nextRunAt']:
  with _lock:
   rows=load();rows[code]=dict(rows[code],wakeAt=time.time()+max(60,row['nextRunAt']-now));save(rows)
  return stop('queued','Waiting for the native free reset')
 if not coliseum_done:
  state=coliseum_roster.status(session._initial,now)
  if not _reset_context_matches(state,row,now):return stop('paused','The queued native Coliseum boss or free mission changed; no action sent')
  if state.get('counterKnown') is not True or state.get('remaining',0)<1:
   if not _reset_available(session._initial,state,profile,row):
    item=candidate(session._initial,profile)
    if item:
     # A changed native deadline with no available attempts is waiting;
     # rereading it does not authorize an attempt or a purchased reset.
     with _lock:
      rows=load();rows[code]=item;save(rows)
     return stop('queued','Waiting for the next confirmed native free reset')
    return stop('paused',_RESET_PREFLIGHT_REASON)
 # Persisted dispatch remains held through every game request. Failures never auto-replay.
 import smart
 try:
  profile,result=smart.run(session,dict(steps=['free','dailies','galacticWar'],crystalLimit=0,autoEnergyRefills=False,autoResources=False,autoFarming=False,
   autoUpgrades=True,upgradeCreditLimit='balance',dailyCreditLimit='balance',shipCreditLimit=0,shopLimits={'2':0},
   coliseumRoutine=not coliseum_done,galacticWarRoutine=True,merrickRoutine=False,eventsRoutine=False,shipmentRoutine=False),progress)
 except BaseException:
  _update(code,'paused','Continuation was interrupted; no automatic replay')
  raise
 proof=result.get('finalDailyProof') or {}
 safe=not any(result.get(k) for k in ('error','stageFailures','warnings','reconciliationNeeded','spendingUncertain','accountUnavailable','reconciliationIssues'))
 if profile.get('dailyResetAt')!=row['expiresAt'] or profile.get('serverTime',row['expiresAt'])>=row['expiresAt']:
  _update(code,'expired','The original daily period ended; no old action will be replayed')
 elif safe and proof.get('verified') and proof.get('complete') and daily_claims_complete(profile):
  _update(code,'complete','All remaining daily counters and claimed rewards confirmed')
 elif safe and proof.get('verified') and finished(profile,row['questId']) and row.get('energyPasses',0)<3:
  when=energy_retry_at(session._initial,profile,row['expiresAt'])
  if when is not None:
   item=dict(row,status='queued',phase='energy',nextRunAt=when,energyPasses=row.get('energyPasses',0)+1,finishRemainingDailies=True)
   item.pop('wakeAt',None)
   with _lock:
    rows=load();rows[code]=item;save(rows)
   result=dict(result,coliseumDeferred=public_item(item))
  else:_update(code,'paused','Remaining dailies need resources or eligibility beyond available free energy; no automatic replay')
 else:_update(code,'paused','Daily completion is unconfirmed or blocked; inspect saved results before any retry')
 with _lock:final=load().get(code,{})
 if final.get('status')=='paused' and not result.get('error'):
  result=dict(result,completedWithErrors=True,warnings=[*result.get('warnings',[]),final.get('reason','Automatic daily continuation is paused')])
 return profile,dict(result,automaticFreeColiseumContinuation=True,automaticDailyContinuationStatus=final.get('status'))

def _tick(state,lock,now=None):
 if not runtime_config.automation_allowed() or __import__('maintenance_gate').public().get('requested'):return False
 now=time.time() if now is None else now
 server=sys.modules.get('__main__')
 if getattr(server,'state',None) is not state or not callable(getattr(server,'multi_action_worker',None)):return False
 with lock:
  if state.get('busy') or (state.get('linkStatus') or {}).get('running') or __import__('maintenance_gate').public().get('requested'):return False
  with _lock:
   rows=load()
   legacy=[c for c,r in rows.items() if r['status']=='paused' and r.get('reason')==_RESET_PREFLIGHT_REASON
           and r.get('legacyResetPreflightChecked') is not True and 'nativeResetProof' not in r and 'nativeResetContext' not in r
           and type(r.get('scheduledAt')) in (int,float) and math.isfinite(r['scheduledAt'])
           and 0<r['scheduledAt']<r['nextRunAt']<=now<r['expiresAt']]
   due=[c for c,r in rows.items() if r['status']=='queued' and max(r['nextRunAt'],r.get('wakeAt',0))<=now<r['expiresAt']]+legacy
   expired=[c for c,r in rows.items() if r['status']=='queued' and now>=r['expiresAt']]
   for code in expired:rows[code]=dict(rows[code],status='expired')
   if expired:save(rows)
   if not due:return False
   import session_store
   accounts=[a for a in session_store.list_accounts() if str(a.get('allyCode')) in due]
   known={str(a['allyCode']) for a in accounts}
   for code in due:
    rows[code]=dict(rows[code],status='dispatching' if code in known else 'removed',dispatchedAt=now)
    if code in legacy:rows[code]['legacyResetPreflightChecked']=True
   save(rows)
  if not accounts:return False
  state.update(busy=True,error=None,multiRun=dict(path='/api/action/coliseum.resume-daily',accounts=[],running=True))
 try:
  with job_control.scope(job_control.begin()):server.multi_action_worker('/api/action/coliseum.resume-daily',{},accounts)
 finally:
  try:
   with _lock:
    rows=load()
    for code in known:
     if rows[code]['status']=='dispatching':rows[code]=dict(rows[code],status='paused',reason='Continuation did not confirm completion; no automatic replay')
    save(rows)
  finally:
   with lock:state['busy']=False
 return True

_tick_error=False
def tick(state,lock,now=None):
 global _tick_error
 try:
  value=_tick(state,lock,now);_tick_error=False;return value
 except Exception:
  if not _tick_error:
   __import__('operation_log').emit('Deferred Coliseum queue needs inspection; automatic replay is paused.','warning')
  _tick_error=True;return False
