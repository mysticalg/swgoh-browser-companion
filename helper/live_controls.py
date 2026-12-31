"""Explicit manual commands, consumed by the owning worker at planning boundaries.

Never inject between BattleStart/Finish or between a purchase and verification.
The HTTP thread only appends commands; it never touches an active Session.
"""
import copy,functools,json,secrets,sys,threading,time,uuid
import operation_progress
from web_origin import trusted
from quest_donation_diagnostics import failure_details, safe_command_result

_lock=globals().get('_lock') or threading.RLock()
_rows=globals().get('_rows',[])
_processing=globals().get('_processing',set())
# Preserve uncertainty across idle module reloads. A fresh explicit read clears it.
_reconciliation=globals().get('_reconciliation',{})
# Actual Session references stay private to this process, including idle reloads.
# Never put these in server.state, command results, diagnostics or persistence.
_session_pool=globals().get('_session_pool',{})
_queue_lock=globals().get('_queue_lock') or threading.RLock()
_SESSION_LIMIT=64

def _code(value):return str(value or '').replace('-','')

def _confirmed_cache(session,profile,code):
 """Inspect held native data only; never authenticate or refresh a Session."""
 from manual_energy_receipt import matches_initial
 from protocol import native_session
 if not native_session(session) or not isinstance(profile,dict) or _code(profile.get('allyCode'))!=code:return None
 cached=getattr(session,'_account_read_cache',None)
 if not isinstance(cached,(tuple,list)) or len(cached)!=3 or not cached[0]:return None
 stamp,current=cached[1:]
 if type(stamp) not in (int,float) or not 0<=time.monotonic()-stamp<=300:return None
 if not isinstance(current,dict) or _code(current.get('allyCode'))!=code:return None
 if any(not current.get(key) or current.get(key)!=profile.get(key) for key in ('snapshotRevision','balanceRevision')):return None
 if not matches_initial(session,profile) or not matches_initial(session,current):return None
 return current

def _invalidate_session(session):
 session._account_read_cache=None;session._account_enriched_cache=None
 with _lock:
  for code,(held,_) in list(_session_pool.items()):
   if held is session:_session_pool.pop(code,None)

def _guard_session(session):
 """Keep even failed read-only/auth RPCs from leaving a reusable old marker.

 Guard the class, not an instance-bound method, so idle feature reloads can
 still upgrade existing Sessions. Surrounding functools wrappers retain this
 marker and the guard beneath them.
 """
 cls=type(session);original=cls.rpc
 if getattr(original,'_live_controls_rpc_guard',False):return
 @functools.wraps(original)
 def rpc(self,*args,**kwargs):
  try:
   result=original(self,*args,**kwargs)
   if tuple(args[:2])==('AuthRpc','IsSessionActive'):
    from protocol import first
    if not first(result,1):_invalidate_session(self)
   return result
  except BaseException:
   _invalidate_session(self)
   raise
 rpc._live_controls_rpc_guard=True;cls.rpc=rpc

def remember_session(session,profile):
 """Owner/publish hook: retain a confirmed native Session without any IO.

 Optional account_updates.publish hook, after its cache/profile update:
     live_controls.remember_session(session, profile)
 Public balance/inspection records alone cannot reconstruct a Session.
 """
 code=_code(profile.get('allyCode')) if isinstance(profile,dict) else ''
 with _lock:
  current=_confirmed_cache(session,profile,code)
  if current is None:
   if _session_pool.get(code,(None,))[0] is session:_session_pool.pop(code,None)
   return False
  _guard_session(session)
  _session_pool.pop(code,None)
  _session_pool[code]=(session,copy.deepcopy(current))
  while len(_session_pool)>_SESSION_LIMIT:_session_pool.pop(next(iter(_session_pool)))
  return True

def _pooled_account(code):
 code=_code(code)
 with _lock:
  held=_session_pool.get(code)
  if held is None:return None
  session,profile=held;current=_confirmed_cache(session,profile,code)
  if current is None:
   _session_pool.pop(code,None)
   return None
  _session_pool.pop(code);_session_pool[code]=held
  return session,copy.deepcopy(current)

def _reusable_account(code):
 pooled=_pooled_account(code);foreground=_foreground_account(code)
 if pooled and foreground:
  return foreground if foreground[0]._account_read_cache[1]>pooled[0]._account_read_cache[1] else pooled
 return pooled or foreground

class LiveCommandError(RuntimeError):
 def __init__(self,diagnostic):
  self.diagnostic=diagnostic
  super().__init__('Live command '+diagnostic['commandKind']+' could not be confirmed during '+diagnostic['requestPhase']+'; refresh before continuing')

def public():
 with _lock:
  terminal=[row['id'] for row in _rows if row['status'] not in ('queued','running')][-50:]
  recent=set(terminal)
  visible=[row for row in _rows if row['status'] in ('queued','running') or row['id'] in recent]
  return dict(supported=True,guildCommands=True,commands=copy.deepcopy(visible))

def pending(code):
 with _lock:return any(row['allyCode']==str(code) and row['status']=='queued' for row in _rows)

def enqueue(code,kind,payload=None,request_id=None):
 if kind not in ('refresh','energy.refill','guild.view','guild.manage'):raise ValueError('Choose a supported manual account command')
 payload=payload or {}
 if not isinstance(payload,dict):raise ValueError('Choose valid command options')
 if kind.startswith('guild.'):
  import guild_live_commands
  guild_live_commands.validate(code,kind,payload)
 if kind=='refresh' and payload:raise ValueError('Refresh takes no purchase options')
 if kind=='energy.refill':
  if set(payload)!={'energyType','expectedPrice'} or type(payload.get('energyType')) is not int or payload['energyType'] not in (1,3,5,6,7) or type(payload.get('expectedPrice')) is not int or payload['expectedPrice']<=0:raise ValueError('Choose an energy type and confirmed refill price')
 with _lock:
  for row in _rows:
   if request_id and row.get('requestId')==request_id and row['allyCode']==code:
    if row['kind']!=kind or row['payload']!=payload:raise ValueError('This request identity already belongs to a different command')
    return copy.deepcopy(row)
   if row['status'] in ('queued','running') and row['allyCode']==code and row['kind']==kind and (row['payload']==payload if kind.startswith('guild.') else row['payload'].get('energyType')==payload.get('energyType')):return copy.deepcopy(row)
  if kind=='energy.refill' and str(code) in _reconciliation:raise ValueError('Refresh this account before another refill; the previous live command is unconfirmed')
  if kind in ('energy.refill','guild.manage'):
   import guild_live_commands
   if guild_live_commands.uncertain(code):raise ValueError('An earlier guild change is unconfirmed. Refresh guild management before another change or refill.')
  if sum(row['status'] in ('queued','running') for row in _rows)>=64:raise ValueError('The live command queue is full')
  row=dict(id=uuid.uuid4().hex,requestId=request_id,allyCode=code,kind=kind,payload=copy.deepcopy(payload),status='queued',queuedAt=time.time())
  _rows.append(row)
  if len(_rows)>100:_rows[:]=[r for r in _rows if r['status'] in ('queued','running')]+[r for r in _rows if r['status'] not in ('queued','running')][-50:]
  return copy.deepcopy(row)

def cancel(code,command_id):
 with _lock:
  row=next((r for r in _rows if r['allyCode']==code and r['id']==command_id),None)
  if row is None:raise ValueError('This command was not found for the selected account')
  if row['status']=='running':raise ValueError('This command is already running; wait for its confirmed result')
  if row['status']=='queued':row.update(status='cancelled',finishedAt=time.time())
  return copy.deepcopy(row)

def planning_boundary(session,profile):
 """Read only at a completed Smart stage; never insert purchases/admin writes."""
 tracker=getattr(session,'_smart_snapshot',None);failure=getattr(session,'_smart_task_failure_run',None)
 with _lock:
  if not any(row['allyCode']==str(profile.get('allyCode')) and row['kind']=='guild.view' and row['status']=='queued' for row in _rows):return profile
 batch=getattr(session,'_resource_receipt_batch',None)
 if failure is not None and failure.quarantined or tracker is not None and not tracker.valid or batch and batch.pending:return profile
 return boundary(session,profile,kinds={'guild.view'},isolate_read_failure=True)

def boundary(session,profile,*,fresh_connection=False,kinds=None,isolate_read_failure=False):
 """Caller has finished reconciling its batch and will replan with the return."""
 code=str(profile.get('allyCode') or '').replace('-','')
 if not pending(code):
  remember_session(session,profile)
  return profile
 import job_control,operation_log,operation_progress
 job_control.checkpoint()
 with _lock:
  if code in _processing:return profile
  _processing.add(code)
 cacheable=True
 try:
  # Reconcile resource receipt projections before a manual change can affect
  # their expected costs. The outer batch keeps this refreshed baseline.
  batch=getattr(session,'_resource_receipt_batch',None)
  if batch and batch.pending:
   profile=batch.finish()
   if batch.error:raise RuntimeError(batch.error)
  with _lock:commands=[row for row in _rows if row['allyCode']==code and row['status']=='queued' and (kinds is None or row['kind'] in kinds)]
  with operation_progress.account(profile.get('name') or code):
   for command in commands:
    job_control.checkpoint()
    # Admin RPCs have no Smart snapshot adapter. They stay queued until the
    # existing worker exits that scope and drains the run's manual queue.
    if command['kind']=='guild.manage' and getattr(session,'_smart_snapshot',None) is not None:continue
    with _lock:
     if command['status']!='queued':continue
     command.update(status='running',startedAt=time.time())
    operation_log.emit('Queued live command · '+command['kind'])
    phase='account-refresh' if command['kind']=='refresh' else 'guild-inspection' if command['kind']=='guild.view' else 'guild-change' if command['kind']=='guild.manage' else 'refill-import';result=None;mutation_possible=False
    try:
     if command['kind']=='refresh':
      # A cold connection just performed the exact requested full read.
      # Reuse that owner-confirmed snapshot instead of reading it twice.
      current=_confirmed_cache(session,profile,code) if fresh_connection else None
      if current is not None:profile=copy.deepcopy(current)
      else:
       session._account_read_cache=None;session._account_enriched_cache=None
       profile=session.account(compact=True)
      result=dict(refreshed=True)
      if str(profile.get('allyCode') or '').replace('-','')!=code:raise RuntimeError('Refresh returned a different account')
      with _lock:_reconciliation.pop(code,None)
     elif command['kind'].startswith('guild.'):
      import guild_live_commands
      if command['kind']=='guild.view':_,result=guild_live_commands.view(session,code)
      else:
       profile,result=guild_live_commands.change(session,code,command)
      result=guild_live_commands.public_result(result)
     else:
      from energy_refills import manual_refill
      phase='manual-refill';mutation_possible=True
      profile,result=manual_refill(session,command['payload'],lambda value:None,confirmed_profile=profile)
      spent=result.get('crystalsSpent')
      if type(spent) is int:session._manual_crystals_spent=getattr(session,'_manual_crystals_spent',0)+spent
      if result.get('costUnconfirmed') or result.get('status')=='needs attention':
       phase='refill-reconciliation';raise RuntimeError('Unconfirmed refill result')
     fresh_connection=False
     with _lock:command.update(status='failed' if result.get('error') else 'finished',result=result,finishedAt=time.time())
     operation_log.emit('Live command '+command['status']+' · '+command['kind'],'warning' if result.get('error') else 'success')
     if result.get('error'):
      cacheable=False;_invalidate_session(session)
    except job_control.JobCancelled:
     if command['kind']=='guild.manage':
      import guild_live_commands
      mutation_possible=guild_live_commands.uncertain(code)
     with _lock:
      command.update(status='cancelled',finishedAt=time.time(),reconciliationRequired=mutation_possible)
      if mutation_possible:_reconciliation[code]=dict(commandId=command['id'],requestPhase=phase,mutationMayHaveOccurred=True)
     raise
    except Exception as failure:
     if command['kind']=='guild.manage':
      import guild_live_commands
      mutation_possible=guild_live_commands.uncertain(code)
     diagnostic=failure_details(failure,phase,mutation_possible)
     token=job_control.current()
     diagnostic.update(commandId=command['id'],commandKind=command['kind'],allyCode=code,runId=token.get('id') if token else None)
     # Refill implementations may already return a bounded reconciliation result.
     # Keep its facts without publishing arbitrary error strings or request data.
     if result is not None:
      diagnostic['commandResult']=safe_command_result(result)
      inner=diagnostic['commandResult'].get('failureDiagnostic')
      if inner:
       diagnostic['commandPhase']=phase;diagnostic.update(inner)
       phase=diagnostic.get('requestPhase',phase)
     with _lock:
      command.update(status='failed',error='Live command could not be confirmed; not retried',diagnostic=diagnostic,finishedAt=time.time())
      if result is not None:command['result']=safe_command_result(result)
      if mutation_possible:_reconciliation[code]=diagnostic
      for queued in _rows:
       if mutation_possible and queued['allyCode']==code and queued['status']=='queued' and queued['kind'] in ('energy.refill','guild.manage'):queued.update(status='blocked',error='Earlier live command needs reconciliation; change not sent',finishedAt=time.time())
     operation_log.emit('Live command '+command['kind']+' | '+phase+' | '+diagnostic['exceptionType']+'; stopped without retrying','warning')
     if isolate_read_failure and command['kind']=='guild.view':
      cacheable=False
      # Auth failure already quarantines the owning Smart run in its existing
      # RPC guard; keep that guard intact. A failed manual read is not a new
      # failed Smart stage and must not overwrite its progress/current label.
      continue
     raise LiveCommandError(diagnostic) from None
  if batch:batch.take(profile,0,{},0)
  if cacheable:remember_session(session,profile)
  return profile
 except BaseException:
  _invalidate_session(session)
  raise
 finally:
  with _lock:_processing.discard(code)

def _foreground_account(code):
 """Called only by the existing queue owner, never by an HTTP request."""
 server=sys.modules.get('__main__')
 if not hasattr(server,'state') or not hasattr(server,'lock'):return None
 with server.lock:
  session=server.state.get('session');profile=server.state.get('profile')
  if session is None:return None
  # Writes (including ambiguous failures) invalidate this marker. Never use
  # a published stale profile merely because its Ally Code still matches.
  current=_confirmed_cache(session,profile,_code(code))
  if current is None:return None
  return session,copy.deepcopy(current)


def finish_pending():
 """After the owning run exits, handle queued accounts absent from that run."""
 # Only the existing worker calls this. Serialize drains; never parallelize a
 # Session or perform account IO from the HTTP enqueue handler.
 with _queue_lock:return _finish_pending()

@operation_progress.tracked('Manual account commands')
def _finish_pending():
 # An idle launch has job_control scope but no progress run. This decorator
 # supplies the real account_updates cache scope, reusing a parent if present.
 import job_control
 token=job_control.current()
 if token and token['event'].is_set():
  with _lock:
   for row in _rows:
    if row['status']=='queued':row.update(status='cancelled',finishedAt=time.time())
  return
 with _lock:codes=list(dict.fromkeys(row['allyCode'] for row in _rows if row['status']=='queued'))
 for code in codes:
  from connection import connect_account
  session=None
  try:
   reused=_reusable_account(code)
   session,profile=reused if reused else connect_account(saved_only=True,account_id=code,compact=True)
   if str(profile.get('allyCode') or '').replace('-','')!=str(code):raise RuntimeError('Saved session returned a different account; no command was sent')
   boundary(session,profile,fresh_connection=reused is None)
  except job_control.JobCancelled:
   if session is not None:_invalidate_session(session)
   raise
  except Exception:
   if session is not None:_invalidate_session(session)
   with _lock:held=_session_pool.pop(_code(code),None)
   if held:_invalidate_session(held[0])
   with _lock:
    for row in _rows:
     if row['allyCode']==code and row['status']=='queued':row.update(status='failed',error='Account unavailable; link the running game and retry',finishedAt=time.time())

def install():
 server=sys.modules.get('__main__')
 if getattr(server,'PORT',None)!=__import__('runtime_config').port() or not hasattr(server,'Handler'):return
 handler=server.Handler
 previous=handler.__dict__.get('_live_controls_installed')
 if previous==2:return
 original_get,original_post=handler.do_GET,handler.do_POST
 def do_GET(self):
  from urllib.parse import urlsplit,parse_qs
  parsed=urlsplit(self.path)
  if parsed.path=='/api/guild-management/cache':
   if not self.allowed() or self.headers.get('Origin') and not trusted(self.headers.get('Origin')):return self.reply({'error':'Trusted local origin required'},403)
   query=parse_qs(parsed.query);codes=query.get('allyCode',[])
   if set(query)!={'allyCode'} or len(codes)!=1 or codes[0] not in {str(r['allyCode']) for r in server.saved_accounts()}:return self.reply({'error':'Choose one saved account'},400)
   try:
    import guild_live_commands
    result=guild_live_commands.cached(server.state,server.lock,codes[0])
    if result is None:return self.reply({'error':'Guild details are not cached yet. A fresh read is queued.'},409)
    return self.reply(guild_live_commands.public_result(result))
   except (ValueError,TypeError,KeyError,OSError):return self.reply({'error':'Cached guild details are unavailable. A fresh read is queued.'},409)
  if self.path!='/api/status':return original_get(self)
  reply=self.reply
  def enriched(data,code=200):
   if code==200 and isinstance(data,dict):data=dict(data,liveControls=public())
   return reply(data,code)
  self.reply=enriched
  try:return original_get(self)
  finally:self.reply=reply
 def do_POST(self):
  if self.path not in ('/api/live-controls','/api/live-controls/cancel'):return original_post(self)
  if not __import__('runtime_config').automation_allowed():return self.reply({'error':'Private service is read-only until the account handoff is complete.'},423)
  if not self.allowed() or not trusted(self.headers.get('Origin')) or not secrets.compare_digest(self.headers.get('X-Companion-Nonce',''),server.NONCE):return self.reply({'error':'Trusted origin and local nonce required'},403)
  try:
   size=int(self.headers.get('Content-Length','0'))
   if not 0<size<=4096:raise ValueError('Invalid command size')
   body=json.loads(self.rfile.read(size))
   if self.path=='/api/live-controls/cancel':
    if not isinstance(body,dict) or set(body)!={'allyCode','commandId'} or not isinstance(body['commandId'],str) or body['allyCode'] not in {str(r['allyCode']) for r in server.saved_accounts()}:raise ValueError('Choose the queued command for one saved account')
    return self.reply({'command':cancel(body['allyCode'],body['commandId'])})
   if not isinstance(body,dict) or set(body)-{'allyCodes','kind','payload','requestId'}:raise ValueError('Invalid live command')
   codes=body.get('allyCodes');known={row['allyCode'] for row in server.saved_accounts()}
   if not isinstance(codes,list) or not codes or len(codes)>64 or any(not isinstance(code,str) or code not in known for code in codes):raise ValueError('Choose saved accounts for this command')
   if body.get('kind') in ('energy.refill','guild.view','guild.manage') and len(codes)!=1:raise ValueError('Confirm this command for one account at a time')
   if not isinstance(body.get('payload',{}),dict) or not isinstance(body.get('requestId',''),str) or len(body.get('requestId',''))>200:raise ValueError('Invalid command options')
   commands=[enqueue(code,body.get('kind'),body.get('payload',{}),body.get('requestId')) for code in dict.fromkeys(codes)]
  except (ValueError,TypeError) as failure:return self.reply({'error':str(failure) or 'Invalid live command'},400)
  with server.lock:
   if not server.state.get('busy'):
    server.state.update(busy=True)
    def worker():
     try:finish_pending()
     finally:
      with server.lock:server.state.update(busy=False)
    server.launch_worker(worker)
  return self.reply({'queued':True,'commands':commands},202)
 handler.do_GET,handler.do_POST=do_GET,do_POST;handler._live_controls_installed=2
 # Upgrade the handler closure at idle without wrapping the existing queue
 # owner's drain twice. Earlier builds already installed that worker wrapper.
 if previous:return
 launch=server.launch_worker
 def launch_with_queue(target,args=()):
  def work():
   try:target(*args)
   finally:
    with _lock:has_pending=any(row['status']=='queued' for row in _rows)
    if has_pending:
     with server.lock:server.state['busy']=True
     try:finish_pending()
     finally:
      with server.lock:server.state['busy']=False
  return launch(work)
 server.launch_worker=launch_with_queue
