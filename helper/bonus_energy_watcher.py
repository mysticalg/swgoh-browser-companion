"""Idle-only free bonus claims for every saved account, with a durable replay guard."""
import json,math,sys,threading,time
import bonus_energy,runtime_config,job_control
from protocol import native_session,account_snapshot,first

ACTION='/api/action/rewards.bonus-energy'
_path=runtime_config.data_directory()/'bonus-energy-v1.json'
_lock=globals().get('_lock') or threading.RLock()
STATES={'scheduled','dispatching','paused'}


def load():
 if not _path.exists():return {}
 value=json.loads(_path.read_text(encoding='utf8'))
 if not isinstance(value,dict) or value.get('schema')!=1 or not isinstance(value.get('accounts'),dict):raise ValueError('Invalid bonus energy schedule')
 rows=value['accounts']
 for code,row in rows.items():
  if not isinstance(code,str) or len(code)!=9 or not code.isdigit() or not isinstance(row,dict) or row.get('status') not in STATES or not isinstance(row.get('claims'),dict):raise ValueError('Invalid bonus energy account')
  for name in ('nextRunAt','wakeAt'):
   v=row.get(name)
   if type(v) not in (int,float) or not math.isfinite(v) or not 0<v<10**11:raise ValueError('Invalid bonus energy deadline')
  for key,claim in row['claims'].items():
   if not isinstance(key,str) or not isinstance(claim,dict) or claim.get('status') not in ('submitting','accepted','uncertain','rejected','verified'):raise ValueError('Invalid bonus energy claim')
   parts=key.split(':')
   if len(parts)!=3 or parts[0]!='energy' or parts[1] not in ('1','3','5','6') or not parts[2].isdigit():raise ValueError('Invalid bonus energy claim key')
 return rows


def save(rows):
 _path.parent.mkdir(parents=True,exist_ok=True);temporary=_path.with_suffix('.tmp')
 temporary.write_text(json.dumps(dict(schema=1,accounts=rows),indent=2),encoding='utf8');temporary.replace(_path)


def code_for(session):
 code=str(first(bonus_energy.player(getattr(session,'_initial',{})),19,''))
 return code if len(code)==9 and code.isdigit() else None


def persisted(session):
 return native_session(session) and bool(getattr(session,'endpoint',None))


def record_snapshot(session,profile,now=None):
 """Called only after a full native read, never after a projected reward reply."""
 if not persisted(session):return
 code=code_for(session)
 if code!=str(profile.get('allyCode') or ''):raise ValueError('Bonus energy account identity changed')
 server_now=profile.get('serverTime');now=time.time() if now is None else now
 if type(server_now) not in (int,float) or not math.isfinite(server_now) or server_now<=0:raise ValueError('Bonus energy requires native server time')
 import free_rewards
 with _lock:
  rows=load();old=rows.get(code,{});ledger=old.get('claims',{})
  for key,claim in list(ledger.items()):
   if bonus_energy.confirmed(session._initial,key):ledger[key]=dict(claim,status='verified')
   elif claim['status']=='rejected' and old.get('status')=='paused':ledger.pop(key)
  # Bound old confirmed receipts. Uncertain submissions are never discarded.
  ledger={k:v for k,v in ledger.items() if v['status'] not in ('verified','rejected') or int(k.rsplit(':',1)[1])>=server_now-3*86400}
  available=[w for w in bonus_energy.windows(session._initial,free_rewards.CATALOGUE['energy'],server_now) if w['key'] not in ledger]
  target=available[0] if available else None
  next_at=max(server_now,target['start']) if target else server_now+86400
  rows[code]=dict(status='dispatching' if old.get('status')=='dispatching' else 'scheduled',claims=ledger,
   nextRunAt=next_at,wakeAt=now+max(0,next_at-server_now),checkedAt=now,serverTime=server_now,
   windowEndsAt=target['end'] if target else None,nextEnergyTypes=sorted({w['type'] for w in available if max(server_now,w['start'])==next_at}))
  save(rows)


def note_snapshot(session,profile):
 try:
  record_snapshot(session,profile);session._bonus_energy_schedule_error=False
 except (ValueError,OSError):
  # An unavailable ledger must never authorize a claim. Keep unrelated account
  # refreshes usable; begin_claim will fail closed before any energy mutation.
  if not getattr(session,'_bonus_energy_schedule_error',False):__import__('operation_log').emit('Free bonus energy scheduling needs inspection; no automatic claim was authorized','warning')
  session._bonus_energy_schedule_error=True


def begin_claim(session,claim):
 if (claim['service'],claim['method'])!=('PlayerRpc','ClaimEnergyReward'):return None
 key=claim['key']
 if not persisted(session):
  ledger=getattr(session,'_bonus_energy_claims',{});session._bonus_energy_claims=ledger
  if key in ledger:return False
  ledger[key]={'status':'submitting'};return True
 code=code_for(session)
 with _lock:
  rows=load();row=rows.get(code)
  if row is None:raise ValueError('Refresh this account before claiming its bonus energy')
  if key in row['claims']:return False
  row['claims'][key]=dict(status='submitting',attemptedAt=time.time());save(rows)
 return True


def claim_result(session,claim,status,code=None):
 if (claim['service'],claim['method'])!=('PlayerRpc','ClaimEnergyReward'):return
 if not persisted(session):
  session._bonus_energy_claims[claim['key']].update(status=status);return
 with _lock:
  rows=load();row=rows[code_for(session)];entry=row['claims'][claim['key']]
  entry.update(status=status)
  if code is not None:entry['code']=code
  save(rows)


def pause(code,reason):
 with _lock:
  rows=load()
  if code in rows:rows[code].update(status='paused',reason=reason);save(rows)


def run(session,payload,progress):
 if payload:raise ValueError('Free bonus energy claims take no spending options')
 import free_rewards
 code=code_for(session)
 try:
  profile=account_snapshot(session);code=code_for(session)
  profile,result=free_rewards.claim_all_free(session,categories={'Bonus energy'},enrich_result=False)
  if result.get('error') or any(r['status']=='unverified' for r in result.get('results',[])):
   reason=result.get('error') or 'The game has not confirmed the bonus energy claim; automatic replay is paused'
   result=dict(result,error=reason);pause(code,reason)
  else:
   with _lock:
    rows=load()
    if code in rows:rows[code]['status']='scheduled';save(rows)
  with _lock:row=load().get(code,{})
  return profile,dict(result,crystalsSpent=0,running=False,automaticBonusEnergy=True,
   bonusEnergySchedule={k:row.get(k) for k in ('status','nextRunAt','windowEndsAt','nextEnergyTypes')},requiresCompanionRunning=True)
 except BaseException:
  if code:pause(code,'The energy check was interrupted; refresh or relink this account before another automatic check')
  raise


def _tick(state,lock,now=None):
 server=sys.modules.get('__main__');now=time.time() if now is None else now
 if getattr(server,'state',None) is not state or not callable(getattr(server,'multi_action_worker',None)):return False
 if not runtime_config.automation_allowed() or __import__('maintenance_gate').public().get('requested'):return False
 with lock:
  if state.get('busy') or (state.get('linkStatus') or {}).get('running') or __import__('maintenance_gate').public().get('requested'):return False
  import session_store
  accounts=session_store.list_accounts()
  with _lock:
   rows=load();due=[]
   for account in accounts:
    code=str(account.get('allyCode') or '')
    if len(code)!=9 or not code.isdigit():continue
    row=rows.get(code)
    # A new saved account gets one native schedule check, then only native
    # deadlines wake it. A crash in dispatch remains held until a fresh read.
    if row and (row['status']!='scheduled' or now<row['wakeAt']):continue
    due.append(account)
    rows[code]=dict(row or {},status='dispatching',claims=(row or {}).get('claims',{}),nextRunAt=(row or {}).get('nextRunAt',now),wakeAt=(row or {}).get('wakeAt',now),dispatchedAt=now)
   if not due:return False
   save(rows)
  state.update(busy=True,error=None,multiRun=dict(path=ACTION,accounts=[],running=True))
 try:
  with job_control.scope(job_control.begin()):server.multi_action_worker(ACTION,{},due)
 finally:
  try:
   with _lock:
    rows=load()
    for account in due:
     row=rows.get(str(account['allyCode']))
     if row and row['status']=='dispatching':row.update(status='paused',reason='Bonus energy dispatch did not finish; no automatic replay')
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
  if not _tick_error:__import__('operation_log').emit('Automatic free energy claims need inspection; no claim was replayed','warning')
  _tick_error=True;return False
