"""Persisted, idle-only free-resource continuation for an exact Conquest Blind feat."""
import json,math,sys,threading,time
from datetime import datetime,timezone
import runtime_config,job_control,credit_policy,conquest,conquest_blind as blind,conquest_combat as combat,conquest_credits
from protocol import account_snapshot,native_session

_path=runtime_config.data_directory()/'conquest-feat-resume-v1.json'
_lock=globals().get('_lock') or threading.RLock()
STATES={'queued','dispatching','paused','complete','expired','removed'}

def load():
 if not _path.exists():return {}
 data=json.loads(_path.read_text(encoding='utf8'))
 if not isinstance(data,dict) or set(data)!={'schema','accounts'} or data['schema']!=1 or not isinstance(data['accounts'],dict):raise ValueError('Invalid Conquest continuation queue')
 for code,row in data['accounts'].items():
  if not isinstance(code,str) or len(code)!=9 or not code.isdigit() or not isinstance(row,dict) or row.get('status') not in STATES:raise ValueError('Invalid Conquest continuation account')
  for key in ('nextRunAt','expiresAt'):
   if type(row.get(key)) not in (int,float) or not math.isfinite(row[key]) or not 0<row[key]<10**11:raise ValueError('Invalid Conquest continuation deadline')
  if not isinstance(row.get('event'),str) or not isinstance(row.get('featId'),str) or row.get('difficulty') not in (8,9,10) or row.get('phase') not in ('credits','energy'):raise ValueError('Invalid Conquest continuation target')
  credit_policy.validate(row.get('creditLimit'),1)
  if type(row.get('autoPrepare')) is not bool or type(row.get('passes')) is not int or not 0<=row['passes']<=32:raise ValueError('Invalid Conquest continuation limits')
 return data['accounts']

def save(rows):
 _path.parent.mkdir(exist_ok=True,parents=True);temp=_path.with_suffix('.tmp');temp.write_text(json.dumps(dict(schema=1,accounts=rows),indent=2),encoding='utf8');temp.replace(_path)

def public(row):
 when=datetime.fromtimestamp(row['nextRunAt'],timezone.utc).strftime('%d %b %H:%M UTC')
 return {k:v for k,v in dict(row,reason=('Waiting for free credit-farming energy' if row['phase']=='credits' else 'Waiting for Conquest energy')+' · automatic retry '+when,requiresCompanionRunning=True,crystalsSpent=0).items() if k!='wakeAt'}

def candidate(session,profile,settings,*,feat_id=None):
 q=conquest.overview(session._initial);window=getattr(session,'_conquest_window',{})
 now=profile['serverTime'];end=window.get('endsAt')
 if not q['joined'] or (window.get('event'),window.get('difficulty'))!=(q['event'],q['difficulty']) or type(end) not in (int,float) or not math.isfinite(end) or not now<end:return None
 for feat in q.get('feats',[]):
  if feat_id is not None and feat['id']!=feat_id:continue
  strategy=conquest.conquest_feats.condition(feat)
  if feat['claimed'] or feat['ready'] or not blind.applies(strategy) or conquest.conquest_feats.paused(session,q,feat,now):continue
  focused=dict(q,feats=[feat]);plans=conquest.feat_plan(session,profile,focused);plan=plans[0] if plans else None
  phase=None;delay=None
  if plan and plan['available']:
   node=plan['node'];victims=blind.preview(session,node)
   counts=[]
   for p in combat.providers(session._initial,strategy):
    count=max((len([v for v in victims or [] if combat.target_matches(t,v,p['owner'])]) if t.get('unitSelect')==1 else min(1,len([v for v in victims or [] if combat.target_matches(t,v,p['owner'])])) for g in p['effects'] for t in g['targets']),default=0)
    if count:counts.append(count)
   if not counts:continue
   energy=next((e for e in profile.get('energy',[]) if e['type']==7),{})
   rate=energy.get('regenSeconds');current=energy.get('current');maximum=energy.get('maximum')
   if type(current) is not int or type(maximum) is not int or type(rate) not in (int,float) or not math.isfinite(rate) or rate<=0:continue
   needed=min(maximum,node['energy']*math.ceil((feat['target']-feat['current'])/max(counts)))
   if current>=needed:continue
   phase='energy';delay=(needed-current)*rate
  elif settings['autoPrepare']:
   required=blind.preparation_quote(session,profile,focused,feat,10**12,requirements_only=True)
   if not required or required['missingMaterials'] or not required['creditsShortfall'] or settings['creditLimit']!=credit_policy.FULL and required['credits']>settings['creditLimit']:continue
   delay=conquest_credits.credit_wait(session._initial,profile,required['creditsShortfall']);phase='credits'
  if phase is None or delay is None:continue
  when=now+max(60,math.ceil(delay))
  if when+60>=end:continue
  return dict(status='queued',event=q['event'],difficulty=q['difficulty'],featId=feat['id'],current=feat['current'],target=feat['target'],
   phase=phase,nextRunAt=when,expiresAt=end,scheduledAt=now,autoPrepare=settings['autoPrepare'],creditLimit=settings['creditLimit'],passes=0)

def report(session,local,profile,result,*,reconciled):
 settings=result.get('conquestAutomation') or {}
 if not settings.get('selected') or not settings.get('enabled') or not reconciled or not native_session(session) or not local.valid or local.dirty:return
 if any(result.get(k) for k in ('error','stageFailures','reconciliationNeeded','spendingUncertain','accountUnavailable','reconciliationIssues')):return
 detail=result.get('details',{}).get('Conquest',{})
 if any(r.get('status') in ('no feat progress','unverified') for r in detail.get('results',[])):return
 code=str(profile.get('allyCode') or '')
 if len(code)!=9 or not code.isdigit():return
 try:
  with _lock:
   rows=load();old=rows.get(code);q=conquest.overview(session._initial)
   if old:
    target=next((f for f in q.get('feats',[]) if f['id']==old['featId']),None)
    if q['event']==old['event'] and target and target['claimed']:
     rows[code]=dict(old,status='complete');save(rows);return
    if old['status'] in ('dispatching','paused'):return
   item=candidate(session,profile,settings,feat_id=settings.get('featId'))
   if not item:return
   rows[code]=item;save(rows)
  result['conquestDeferred']=public(item)
  result.setdefault('results',[]).append(dict(activity='Conquest feat continuation',status='waiting',reason=result['conquestDeferred']['reason']))
  __import__('operation_log').emit(result['conquestDeferred']['reason'])
 except (ValueError,OSError):result.setdefault('warnings',[]).append('Conquest continuation could not be saved; no automatic replay is scheduled')

def _update(code,**changes):
 with _lock:
  rows=load()
  if code in rows:rows[code]=dict(rows[code],**changes);save(rows)

def run(session,payload,progress):
 if payload:raise ValueError('The Conquest continuation accepts no spending options')
 profile=account_snapshot(session);code=str(profile.get('allyCode') or '')
 with _lock:row=load().get(code)
 def stop(status,reason):
  _update(code,status=status,reason=reason)
  return profile,dict(results=[dict(activity='Conquest feat continuation',status=status,reason=reason)],error=reason if status=='paused' else None,crystalsSpent=0,running=False,conquestContinuationStatus=status)
 if not row or row['status']!='dispatching':return stop('paused','No dispatched Conquest continuation is active')
 q=conquest.overview(session._initial);feat=next((f for f in q.get('feats',[]) if f['id']==row['featId']),None)
 if profile['serverTime']>=row['expiresAt'] or (q['event'],q['difficulty'])!=(row['event'],row['difficulty']):return stop('expired','The original Conquest instance has ended; no action sent')
 if not feat:return stop('paused','The original saved Conquest feat is unavailable')
 if feat['claimed']:return stop('complete','The native Conquest feat reward is already claimed')
 if profile['serverTime']<row['nextRunAt']:
  _update(code,status='queued',wakeAt=time.time()+row['nextRunAt']-profile['serverTime']);return profile,dict(results=[],error=None,crystalsSpent=0,running=False,conquestDeferred=public(row))
 import smart
 try:
  profile,result=smart.run(session,dict(steps=['free','conquest'],conquestFeatId=row['featId'],conquestResume=False,conquestMaxBattles=14,
   crystalLimit=0,autoEnergyRefills=False,autoUpgrades=row['autoPrepare'],upgradeCreditLimit=row['creditLimit'],shipCreditLimit=0,dailyCreditLimit=0,
   autoResources=False,autoFarming=False,shopLimits={'2':0},galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,eventsRoutine=False,shipmentRoutine=False),progress)
 except BaseException:
  _update(code,status='paused',reason='Conquest continuation was interrupted; no automatic replay');raise
 if any(result.get(k) for k in ('error','stageFailures','warnings','reconciliationNeeded','spendingUncertain','accountUnavailable','reconciliationIssues')):
  _update(code,status='paused',reason='Conquest result needs inspection; no automatic replay')
 else:
  fresh=conquest.overview(session._initial);saved=next((f for f in fresh.get('feats',[]) if f['id']==row['featId']),None)
  if fresh['event']!=row['event'] or profile['serverTime']>=row['expiresAt']:_update(code,status='expired',reason='The original Conquest instance ended')
  elif saved and saved['claimed']:_update(code,status='complete',reason='Saved feat completion and claimed reward confirmed')
  elif row['passes']>=32 or any(r.get('status')=='no feat progress' for r in result.get('details',{}).get('Conquest',{}).get('results',[])):_update(code,status='paused',reason='No verified route progress; automatic retries paused')
  else:
   remaining=result.get('conquestAutomation',{}).get('creditLimit',row['creditLimit'])
   item=candidate(session,profile,dict(autoPrepare=row['autoPrepare'],creditLimit=remaining),feat_id=row['featId'])
   if item:
    item.update(passes=row['passes']+1,expiresAt=row['expiresAt'])
    with _lock:
     rows=load();rows[code]=item;save(rows)
    result['conquestDeferred']=public(item)
   else:_update(code,status='paused',reason='Remaining feat needs unsupported resources or requirements; no automatic replay')
 with _lock:status=load().get(code,{}).get('status')
 return profile,dict(result,conquestContinuationStatus=status,automaticConquestContinuation=True)

def _tick(state,lock,now=None):
 server=sys.modules.get('__main__');now=time.time() if now is None else now
 if getattr(server,'state',None) is not state or not callable(getattr(server,'multi_action_worker',None)):return False
 if not runtime_config.automation_allowed() or __import__('maintenance_gate').public().get('requested'):return False
 with lock:
  if state.get('busy') or (state.get('linkStatus') or {}).get('running') or __import__('maintenance_gate').public().get('requested'):return False
  with _lock:
   try:rows=load()
   except (ValueError,OSError):return False
   changed=False
   for code,row in rows.items():
    if row['status']=='queued' and now>=row['expiresAt']:rows[code]=dict(row,status='expired');changed=True
   due=[code for code,row in rows.items() if row['status']=='queued' and max(row['nextRunAt'],row.get('wakeAt',0))<=now<row['expiresAt']]
   import session_store
   accounts=[a for a in session_store.list_accounts() if str(a.get('allyCode')) in due];known={str(a['allyCode']) for a in accounts}
   for code in due:rows[code]=dict(rows[code],status='dispatching' if code in known else 'removed',dispatchedAt=now);changed=True
   if changed:save(rows)
  if not accounts:return False
  state.update(busy=True,error=None,multiRun=dict(path='/api/action/conquest.resume-feat',accounts=[],running=True))
 try:
  with job_control.scope(job_control.begin()):server.multi_action_worker('/api/action/conquest.resume-feat',{},accounts)
 finally:
  try:
   with _lock:
    rows=load()
    for code in known:
     if rows[code]['status']=='dispatching':rows[code]=dict(rows[code],status='paused',reason='Conquest dispatch did not finish; no automatic replay')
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
  if not _tick_error:__import__('operation_log').emit('Conquest continuation needs inspection; automatic replay is paused','warning')
  _tick_error=True;return False
