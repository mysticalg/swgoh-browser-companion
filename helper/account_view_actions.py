"""Bind individual-window jobs to a saved account without switching other views."""
import copy,json,secrets,sys,time
import operation_progress as op
from web_origin import trusted

def install(handler_class=None,state=None,lock=None,saved_accounts=None,launch_worker=None,nonce=None):
 if handler_class is None:
  server=sys.modules.get('__main__')
  if getattr(server,'PORT',None)!=__import__('runtime_config').port() or not hasattr(server,'Handler'):return
  handler_class,state,lock=server.Handler,server.state,server.lock
  saved_accounts,launch_worker,nonce=server.saved_accounts,server.launch_worker,server.NONCE
 if handler_class.__dict__.get('_account_view_actions_installed'):return
 original_get,original_post=handler_class.do_GET,handler_class.do_POST

 @op.tracked('Selected account activity',error=lambda:state.get('error'))
 def worker(code,path,payload,account):
  import multi_account,job_control,operation_log
  def progress(ally_code,value):
   with lock:
    run=state['accountRuns'][code];run['accounts'][0].update(value)
   if value.get('current'):
    with op.account(value.get('name') or account.get('name') or code):operation_log.emit(str(value['current']))
  try:
   result=multi_account.run(path,payload,[account],progress)
   with lock:
    state['accountRuns'][code]=dict(result,updatedAt=time.time_ns())
    state.update(busy=False,error=result.get('error'))
  except BaseException as failure:
   if not isinstance(failure,(Exception,job_control.JobCancelled)):raise
   cancelled=isinstance(failure,job_control.JobCancelled)
   message='Selected account job cancelled' if cancelled else str(failure) if isinstance(failure,(RuntimeError,ValueError)) else 'Selected account activity could not be confirmed.'
   with lock:
    state['accountRuns'][code].update(running=False,cancelled=cancelled,error=message,updatedAt=time.time_ns())
    state.update(busy=False,error=message)
   operation_log.emit(message,'warning')

 def do_GET(self):
  if self.path!='/api/status':return original_get(self)
  reply=self.reply
  def enriched_reply(data,code=200):
   if code==200 and isinstance(data,dict) and 'savedAccounts' in data:
    # The original status handler holds the state lock while calling reply.
    runs=copy.deepcopy(state.get('accountRuns',{}))
    if not data.get('busy'):
     for run in runs.values():
      if run.get('running'):run.update(running=False,error=data.get('error'),cancelled=bool(data.get('jobControl',{}).get('cancelRequested')))
    data=dict(data,accountScopedActions=True,accountRuns=runs)
   return reply(data,code)
  self.reply=enriched_reply
  try:return original_get(self)
  finally:self.reply=reply

 def do_POST(self):
  if self.path!='/api/accounts/action':return original_post(self)
  if not __import__('runtime_config').automation_allowed():return self.reply({'error':'Private service is read-only until the account handoff is complete.'},423)
  if not self.allowed() or not trusted(self.headers.get('Origin')) or not secrets.compare_digest(self.headers.get('X-Companion-Nonce',''),nonce):return self.reply({'error':'Trusted origin and local nonce required'},403)
  try:
   size=int(self.headers.get('Content-Length','0'))
   if not 0<=size<=65536:return self.reply({'error':'Request too large'},413)
   body=json.loads(self.rfile.read(size) or b'{}')
   if not isinstance(body,dict) or set(body)!={'allyCode','path','payload'} or not isinstance(body['allyCode'],str) or not isinstance(body['path'],str) or not isinstance(body['payload'],dict):raise ValueError()
  except (ValueError,TypeError):return self.reply({'error':'Choose a saved account, activity and options'},400)
  from multi_account import SUPPORTED_PATHS
  code,path,payload=body['allyCode'],body['path'],body['payload']
  account=next((row for row in saved_accounts() if row.get('allyCode')==code),None)
  if not account:return self.reply({'error':'This account is not saved. Link the running game to add it.'},404)
  if path.startswith('/api/action/'):
   from actions import ACTIONS
   action=ACTIONS.get(path.removeprefix('/api/action/'))
   if action is None or action.get('internal'):return self.reply({'error':'Choose a supported account activity'},400)
  elif path not in SUPPORTED_PATHS:return self.reply({'error':'Choose a supported account activity'},400)
  with lock:
   if state.get('busy'):return self.reply({'error':'Another account activity is running'},409)
   state.setdefault('accountRuns',{})[code]=dict(running=True,path=path,updatedAt=time.time_ns(),crystalLimit=payload.get('crystalLimit',0),accounts=[dict(allyCode=code,name=account.get('name'),current='Starting')])
   state.update(busy=True,error=None)
   launch_worker(worker,(code,path,payload,copy.deepcopy(account)))
  return self.reply({'running':True,'allyCode':code},202)
 handler_class.do_GET,handler_class.do_POST=do_GET,do_POST
 handler_class._account_view_actions_installed=True
