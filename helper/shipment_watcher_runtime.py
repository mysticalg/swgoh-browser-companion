"""Daily non-crystal bargain checks, serialized with companion operations."""
import threading,time,json,os,hashlib,math
from pathlib import Path
import shop,relic_deals,objective_resources
from protocol import account_snapshot,finish_snapshot,decode,first
from operation_log import emit
INTERVAL=24*60*60
_path=__import__('runtime_config').data_directory()/'shipment-watcher.json'

def load():
 try:value=json.loads(_path.read_text(encoding='utf8'))
 except (OSError,ValueError):return {}
 return value if isinstance(value,dict) else {}

def timestamps(values):
 return {k:v for k,v in values.items() if isinstance(k,str) and type(v) in (int,float) and math.isfinite(v) and v>0} if isinstance(values,dict) else {}

_saved=load();enabled=_saved.get('enabled',True) is not False
seen={tuple(v) for v in _saved.get('seen',[]) if isinstance(v,list) and len(v)==3 and isinstance(v[0],str) and isinstance(v[1],str) and type(v[2]) in (int,float)}
attempts=timestamps(_saved.get('attempts'));checks=timestamps(_saved.get('checks'));errors={}
_state=None;_thread=None;_stop=threading.Event()

def key(profile):
 value=str((profile or {}).get('allyCode') or '')
 return hashlib.sha256(value.encode()).hexdigest() if value and value!='0' else None

def session_key(session):
 player=decode(first(getattr(session,'_initial',{}),2,b''));value=first(player,19)
 return key(dict(allyCode=value)) if value else None

def save():
 _path.parent.mkdir(parents=True,exist_ok=True)
 temporary=_path.with_suffix('.tmp');temporary.write_text(json.dumps(dict(enabled=enabled,seen=list(seen)[-2000:],attempts=attempts,checks=checks)),encoding='utf8');temporary.replace(_path)

def public():
 account=key((_state or {}).get('profile'));last=attempts.get(account,0)
 return dict(enabled=enabled,lastCheck=checks.get(account,0),lastAttempt=last,nextCheck=last+INTERVAL if enabled and last else None,intervalSeconds=INTERVAL,error=errors.get(account),crystalsEnabled=False)

def configure(session,payload,progress):
 global enabled
 if set(payload)!={'enabled'} or type(payload['enabled'])!=bool:raise ValueError('Choose whether to watch shipments')
 enabled=payload['enabled'];save()
 return session.account(),dict(results=[dict(activity='Daily non-crystal shipment watcher',status='enabled' if enabled else 'disabled')],running=False)

def check(session,progress,*,account=None,now=None):
 now=time.time() if now is None else now;account=account or session_key(session)
 try:
  # Persist the attempt before the RPC: failed sessions and restarts must not
  # turn a daily watcher into a minute-by-minute retry loop.
  if account:attempts[account]=now;save()
  emit('Shipment watcher: daily check of current offers')
  profile=account_snapshot(session);actual=key(profile)
  if not actual or account and actual!=account:raise RuntimeError('Account identity changed during the shipment check')
  account=actual;attempts[account]=now;errors.pop(account,None)
  quotes=relic_deals.deals(session._initial,profile)
  fresh=[r for r in quotes if r['currency']!=2 and (account,r['key'],r.get('endTime',0)) not in seen]
  if fresh:
   emit('Shipment watcher: verified non-crystal relic bargains found')
   limits=objective_resources.limits(profile,0)
   profile,result=shop.buy(session,dict(limits=limits,offerKeys=[r['key'] for r in fresh]),progress,price_ceilings={r['key']:r['price'] for r in fresh},initial_profile=profile)
   attempted={r.get('offerKey') for r in result.get('results',[]) if r.get('status') in ('purchased','unverified')}
   for r in fresh:
    if r['key'] in attempted:seen.add((account,r['key'],r.get('endTime',0)))
  else:
   profile=finish_snapshot(session,profile)
   result=dict(results=[dict(activity='Daily shipment check',status='checked',reason='No new economically admitted non-crystal offers')],running=False,error=None)
  checks[account]=now;errors[account]=result.get('error');save()
  emit('Shipment watcher: check finished; next automatic check in 24 hours')
  return profile,dict(result,crystalsSpent=0,nextCheck=now+INTERVAL)
 except Exception:
  if account:errors[account]='Shipment check could not be confirmed. Next automatic check is in 24 hours; Check now can retry sooner.'
  raise RuntimeError('Shipment check could not be confirmed. Use Check now to retry; automatic checks remain daily.') from None

def check_now(session,payload,progress):
 if payload:raise ValueError('Shipment check takes no spending options')
 return check(session,progress)

def tick(state,lock,now=None):
 if __import__('bonus_energy_watcher').tick(state,lock,now):return True
 if __import__('coliseum_free_resume').tick(state,lock,now):return True
 if __import__('conquest_resume').tick(state,lock,now):return True
 # A next-idle migration handoff must also stop background work from racing
 # the HTTP maintenance gate after the foreground run finishes.
 if __import__('maintenance_gate').public().get('requested'):return False
 now=time.time() if now is None else now
 with lock:
  # Serialize the final handoff check with the busy transition. A maintenance
  # request can arrive after the cheap outer check while this tick waits.
  if __import__('maintenance_gate').public().get('requested'):return False
  account=key(state.get('profile'));last=attempts.get(account,0)
  if not enabled or state['busy'] or not state['connected'] or not account or last and now<last+INTERVAL:return False
  session=state['session'];state['busy']=True
 import job_control
 with job_control.scope(job_control.begin()):
  try:
   profile,result=check(session,lambda _:None,account=account,now=now)
   with lock:state.update(profile=profile);state['actionResults']['shipments.watch']=result
  except job_control.JobCancelled as failure:
   with lock:
    state['actionResults']['shipments.watch']=dict(running=False,cancelled=True,error=str(failure))
    state['error']=str(failure)
   emit(str(failure),'warning')
  except Exception:emit(errors.get(account) or 'Shipment watcher check failed; automatic checks remain daily','warning')
  finally:
   with lock:state['busy']=False
 return True

def start(state,lock):
 global _state,_thread,_stop
 _state=state
 if _thread is not None and _thread.is_alive():return
 _stop=threading.Event();event=_stop
 def loop():
  # This is a local wake-up only. No log, account refresh or game RPC occurs
  # until tick's persisted per-account daily deadline is due.
  while not event.wait(60):tick(state,lock)
 _thread=threading.Thread(target=loop,daemon=True);_thread.start()

def stop():
 _stop.set()
 if _thread is not None:_thread.join(timeout=2)
 return _thread is None or not _thread.is_alive()
