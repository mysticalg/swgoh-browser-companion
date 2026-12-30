"""Public names, timings and planned work only. Never inspects RPC payloads."""
import threading,time,sys,re,uuid,functools
from job_control import JobCancelled
from contextlib import contextmanager

_lock=threading.RLock();_local=globals().get('_local') or threading.local();_run=globals().get('_run')
_requests=globals().get('_requests',{});_previous=globals().get('_previous',{})
_CALLERS={'smart','questcomplete','questcombat','objectives','objective_resources','upgrades','scavenger','shop','farming','campaigns','activities','events','conquest','fleet','coliseum','era_arena','arena','guild','territory','free_rewards','inbox','traincraft','modquests','questmodlevels','modmanage','modfarm','datacrons','lightspeed','shipment_watcher','connection','server','grand_arena','grand_arena_quests','quest_battle_inputs'}
_RPC=re.compile(r'^([A-Za-z]+Rpc)\.([A-Za-z0-9]+): (requesting|response received|server code \d+|transport failed)$')

def _emit(message,level='info'):
 from operation_log import emit
 emit(message,level)

def _caller():
 frame=sys._getframe(1)
 for _ in range(18):
  if frame is None:break
  module=frame.f_globals.get('__name__','').split('.')[-1]
  transport_wrapper=module=='questcombat' and frame.f_code.co_qualname=='_install_battle_start_capture.<locals>.capture'
  if module in _CALLERS and not transport_wrapper:return module+'.'+frame.f_code.co_name
  frame=frame.f_back
 return None

def snapshot():
 with _lock:
  if _run is None:return None
  r=_run;elapsed=max(0,(r.get('endedMono') or time.monotonic())-r['startedMono']);fraction=r.get('fraction')
  eta=elapsed*(1-fraction)/fraction if r['running'] and fraction is not None and .02<=fraction<1 and elapsed>=5 else 0 if not r['running'] and not r.get('error') else None
  return dict(id=r['id'],title=r['title'],current=r.get('current'),path=list(r.get('path',[])),startedAt=r['startedAt'],sampledAt=time.time(),elapsedSeconds=elapsed,percent=round(fraction*100,1) if fraction is not None else None,etaSeconds=eta,etaBasis='Rough estimate from completed planned stages; server waits and newly discovered work can change it',running=r['running'],error=r.get('error'),requests=r.get('requests',0),lastRequest=r.get('lastRequest'),stage=r.get('stage'))

def _update():
 r=getattr(_local,'run',None)
 if r is None:return
 frames=getattr(_local,'frames',[]);fraction=0.0
 for f in reversed(frames):fraction=(f['done']+fraction)/f['total']
 with _lock:
  if frames:r['fraction']=max(r.get('fraction') or 0,min(.999,fraction));r['stage']=dict(completed=frames[0]['done'],total=frames[0]['total'])
  r['path']=[f['label'] for f in frames]+getattr(_local,'scopes',[])

@contextmanager
def stage(label,done,total):
 """A planned run stage, not the fraction of account quests completed."""
 if type(done)!=int or type(total)!=int or not 0<=done<total:raise ValueError('Invalid planned stage')
 if getattr(_local,'run',None) is None:yield;return
 frames=_local.frames;frame=dict(label=label,done=done,total=total);frames.append(frame)
 _local.run['current']=label;_update();_emit('Starting: '+label);started=time.monotonic()
 try:yield
 except Exception:
  _emit(f'Failed: {label} ({time.monotonic()-started:.1f}s)','warning');raise
 else:
  frame['done']+=1;_update()
  failed=frame.get('failed',False)
  _emit(f"{'Failed' if failed else 'Finished'}: {label} ({time.monotonic()-started:.1f}s)",'warning' if failed else 'success')
 finally:frames.pop();_update()

def mark_stage_failed():
 """A task caught its failure to let independent work continue."""
 frames=getattr(_local,'frames',None)
 if frames:frames[-1]['failed']=True

@contextmanager
def scope(label):
 scopes=getattr(_local,'scopes',None)
 if scopes is None:_local.scopes=[];scopes=_local.scopes
 scopes.append(label);_update()
 try:yield
 finally:scopes.pop();_update()

@contextmanager
def attach(run):
 """Propagate one parent run identity into an isolated worker thread."""
 previous=getattr(_local,'run',None);old_frames=getattr(_local,'frames',None);old_scopes=getattr(_local,'scopes',None)
 _local.run=run;_local.frames=[];_local.scopes=[]
 try:yield
 finally:_local.run=previous;_local.frames=old_frames or [];_local.scopes=old_scopes or []

@contextmanager
def account(name):
 """Label log events emitted by one account worker in a multi-account run."""
 previous=getattr(_local,'account_name',None);_local.account_name=str(name)[:80] if name else None
 try:yield
 finally:_local.account_name=previous

def tracked(label,result_error=None,error=None):
 def decorate(fn):
  @functools.wraps(fn)
  def wrapped(*args,**kwargs):
   global _run
   title=label(*args,**kwargs) if callable(label) else label
   if getattr(_local,'run',None) is not None:
    with scope(title):return fn(*args,**kwargs)
   r=dict(id=uuid.uuid4().hex,title=title,startedAt=time.time(),startedMono=time.monotonic(),running=True,fraction=None,requests=0,path=[])
   with _lock:_run=r
   _local.run=r;_local.frames=[];_local.scopes=[]
   problem=None;_emit('Run started: '+title)
   try:
    result=fn(*args,**kwargs);problem=result_error(result) if result_error else error() if error else None;return result
   except JobCancelled as failure:
    problem=str(failure);raise
   except Exception:
    problem='Operation failed; see the action error';raise
   finally:
    with _lock:
     r.update(running=False,endedMono=time.monotonic(),error=problem)
     if not problem:r['fraction']=1.0
     if r.get('lastRequest'):r['lastRequest']=dict(r['lastRequest'],inFlight=False)
    _emit(('Run stopped: ' if problem else 'Run finished: ')+title,'warning' if problem else 'success');_local.run=None;_local.frames=[];_local.scopes=[]
  return wrapped
 return decorate

def observe(value):
 r=getattr(_local,'run',None)
 if r is None or not isinstance(value,dict):return
 current=value.get('current')
 if current and current!=r.get('current'):
  with _lock:r['current']=str(current)[:500]
  _emit('Working: '+str(current))
  _local.reported_current=(r['id'],getattr(_local,'account_name',None),str(current))

def redundant_progress_echo(message):
 """Only suppress redundant informational labels, scoped to this worker/account."""
 r=getattr(_local,'run',None)
 if r is None:return False
 account=getattr(_local,'account_name',None);value=str(message)
 if account and value.startswith('['+account+'] '):value=value[len(account)+3:]
 working=value.startswith('Working: ')
 if working:value=value[len('Working: '):]
 if any(value==f['label'] for f in getattr(_local,'frames',[])):return True
 return not working and getattr(_local,'reported_current',None)==(r['id'],account,value)


def describe(message):
 """Enrich existing transport log calls; accepts method names, never bodies."""
 match=_RPC.match(message);r=getattr(_local,'run',None);now=time.monotonic()
 if match:
  service,method,event=match.groups();key=(threading.get_ident(),service,method);name=service+'.'+method
  if event=='requesting':
   purpose='Refreshing the complete account snapshot: quest/reward state, roster, inventory, currencies, energy and inbox' if method=='GetInitialData' else 'Sending '+name
   caller=_caller();previous=_previous.get(threading.get_ident())
   if caller:purpose+=' · for '+caller
   if method=='GetInitialData' and previous and previous!='PlayerRpc.GetInitialData':purpose+=' · checking state after '+previous
   _requests[key]=now;message=name+': requesting — '+purpose
   if r:
    with _lock:r['requests']+=1;r['lastRequest']=dict(method=name,purpose=purpose,startedAt=time.time(),inFlight=True)
  else:
   started=_requests.pop(key,None);duration=now-started if started is not None else None
   if duration is not None:message+=f' ({duration:.2f}s)'
   _previous[threading.get_ident()]=name
   if r:
    with _lock:r['lastRequest']=dict(r.get('lastRequest') or {},inFlight=False,durationSeconds=duration)
 _update()
 return message,snapshot() if r else None
