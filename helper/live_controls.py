"""Explicit manual commands, consumed by the owning worker at planning boundaries.

Never inject between BattleStart/Finish or between a purchase and verification.
The HTTP thread only appends commands; it never touches an active Session.
"""
import copy,json,secrets,sys,threading,time,uuid
from web_origin import trusted

_lock=threading.RLock()
_rows=[]
_processing=set()

def public():
 with _lock:return dict(supported=True,commands=copy.deepcopy(_rows[-50:]))

def pending(code):
 with _lock:return any(row['allyCode']==str(code) and row['status']=='queued' for row in _rows)

def enqueue(code,kind,payload=None,request_id=None):
 if kind not in ('refresh','energy.refill'):raise ValueError('Choose refresh or an energy refill')
 payload=payload or {}
 if kind=='refresh' and payload:raise ValueError('Refresh takes no purchase options')
 if kind=='energy.refill':
  if set(payload)!={'energyType','expectedPrice'} or type(payload.get('energyType')) is not int or payload['energyType'] not in (1,3,5,6,7) or type(payload.get('expectedPrice')) is not int or payload['expectedPrice']<=0:raise ValueError('Choose an energy type and confirmed refill price')
 with _lock:
  for row in _rows:
   if request_id and row.get('requestId')==request_id and row['allyCode']==code:return copy.deepcopy(row)
   if row['status'] in ('queued','running') and row['allyCode']==code and row['kind']==kind and row['payload'].get('energyType')==payload.get('energyType'):return copy.deepcopy(row)
  if sum(row['status'] in ('queued','running') for row in _rows)>=64:raise ValueError('The live command queue is full')
  row=dict(id=uuid.uuid4().hex,requestId=request_id,allyCode=code,kind=kind,payload=dict(payload),status='queued',queuedAt=time.time())
  _rows.append(row)
  if len(_rows)>100:_rows[:]=[r for r in _rows if r['status'] in ('queued','running')]+[r for r in _rows if r['status'] not in ('queued','running')][-50:]
  return copy.deepcopy(row)

def boundary(session,profile):
 """Caller has finished reconciling its batch and will replan with the return."""
 code=str(profile.get('allyCode') or '').replace('-','')
 if not pending(code):return profile
 import job_control,operation_log,operation_progress
 job_control.checkpoint()
 with _lock:
  if code in _processing:return profile
  _processing.add(code)
 try:
  # Reconcile resource receipt projections before a manual change can affect
  # their expected costs. The outer batch keeps this refreshed baseline.
  batch=getattr(session,'_resource_receipt_batch',None)
  if batch and batch.pending:
   profile=batch.finish()
   if batch.error:raise RuntimeError(batch.error)
  with _lock:commands=[row for row in _rows if row['allyCode']==code and row['status']=='queued']
  with operation_progress.account(profile.get('name') or code):
   for command in commands:
    job_control.checkpoint()
    with _lock:command.update(status='running',startedAt=time.time())
    operation_log.emit('Queued live command · '+command['kind'])
    try:
     session._account_read_cache=None;session._account_enriched_cache=None
     if command['kind']=='refresh':
      profile=session.account(compact=True);result=dict(refreshed=True)
     else:
      from energy_refills import manual_refill
      profile,result=manual_refill(session,command['payload'],lambda value:None)
      spent=result.get('crystalsSpent')
      if type(spent) is int:session._manual_crystals_spent=getattr(session,'_manual_crystals_spent',0)+spent
      if result.get('costUnconfirmed'):raise RuntimeError(result['error'])
     with _lock:command.update(status='failed' if result.get('error') else 'finished',result=result,finishedAt=time.time())
     operation_log.emit('Live command '+command['status']+' · '+command['kind'],'warning' if result.get('error') else 'success')
    except job_control.JobCancelled:
     with _lock:command.update(status='cancelled',finishedAt=time.time())
     raise
    except Exception:
     with _lock:command.update(status='failed',error='Live command could not be confirmed; not retried',finishedAt=time.time())
     operation_log.emit('Live command could not be confirmed; stopped without retrying','warning')
     raise RuntimeError('Live command could not be confirmed; refresh before continuing') from None
  if batch:batch.take(profile,0,{},0)
  return profile
 finally:
  with _lock:_processing.discard(code)

def finish_pending():
 """After the owning run exits, handle queued accounts absent from that run."""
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
  try:
   session,profile=connect_account(saved_only=True,account_id=code)
   boundary(session,profile)
  except job_control.JobCancelled:raise
  except Exception:
   with _lock:
    for row in _rows:
     if row['allyCode']==code and row['status']=='queued':row.update(status='failed',error='Account unavailable; link the running game and retry',finishedAt=time.time())

def install():
 server=sys.modules.get('__main__')
 if getattr(server,'PORT',None)!=__import__('runtime_config').port() or not hasattr(server,'Handler'):return
 handler=server.Handler
 if handler.__dict__.get('_live_controls_installed'):return
 original_get,original_post=handler.do_GET,handler.do_POST
 def do_GET(self):
  if self.path!='/api/status':return original_get(self)
  reply=self.reply
  def enriched(data,code=200):
   if code==200 and isinstance(data,dict):data=dict(data,liveControls=public())
   return reply(data,code)
  self.reply=enriched
  try:return original_get(self)
  finally:self.reply=reply
 def do_POST(self):
  if self.path!='/api/live-controls':return original_post(self)
  if not __import__('runtime_config').automation_allowed():return self.reply({'error':'Private service is read-only until the account handoff is complete.'},423)
  if not self.allowed() or not trusted(self.headers.get('Origin')) or not secrets.compare_digest(self.headers.get('X-Companion-Nonce',''),server.NONCE):return self.reply({'error':'Trusted origin and local nonce required'},403)
  try:
   size=int(self.headers.get('Content-Length','0'))
   if not 0<size<=4096:raise ValueError('Invalid command size')
   body=json.loads(self.rfile.read(size))
   if not isinstance(body,dict) or set(body)-{'allyCodes','kind','payload','requestId'}:raise ValueError('Invalid live command')
   codes=body.get('allyCodes');known={row['allyCode'] for row in server.saved_accounts()}
   if not isinstance(codes,list) or not codes or len(codes)>64 or any(not isinstance(code,str) or code not in known for code in codes):raise ValueError('Choose saved accounts for this command')
   if body.get('kind')=='energy.refill' and len(codes)!=1:raise ValueError('Confirm an energy refill for one account at a time')
   if not isinstance(body.get('payload',{}),dict) or not isinstance(body.get('requestId',''),str):raise ValueError('Invalid command options')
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
 handler.do_GET,handler.do_POST=do_GET,do_POST;handler._live_controls_installed=True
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
