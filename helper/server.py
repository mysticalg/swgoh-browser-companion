"""Local companion: serves the browser game and read-only account connection.
Bind loopback only; require exact origin, host and an ephemeral CSRF nonce.
No tokens, profile data or RPC payloads are written to project files or console.
Game sessions may be saved in the current user's Windows Credential Manager vault.
"""
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
import json,threading,secrets,sys,webbrowser,os
from runtime_config import validate as validate_runtime,server_mode
import importlib
from platform_reader import Reader
from protocol import Session,ALLOWED_HOSTS
from urllib.parse import urlparse,parse_qs
import session_store
import operation_log
import operation_progress as op
import shipment_watcher
import job_control
from web_origin import trusted
CONFIG=validate_runtime()
ROOT=Path(__file__).resolve().parent.parent/'dist';PORT=CONFIG['port'];ORIGIN=f'http://127.0.0.1:{PORT}';NONCE=secrets.token_urlsafe(32)
state={'connected':False,'busy':False,'profile':None,'session':None,'error':None,'claimResult':None,'freeResult':None,'dailyResult':None,'allyResult':None,'unlockResult':None,'eventPreview':None,'eventResult':None,'actionResults':{},'multiRun':None,'linkStatus':None,'guildSettings':None,'accountBalances':{'running':False,'accounts':[]}};lock=threading.Lock();ally_cancel=threading.Event()
import account_updates
account_updates.install();account_updates.bind(state,lock)
job_control.install()

def launch_worker(target,args=()):
 token=job_control.begin()
 def work():
  with job_control.scope(token):
   try:
    job_control.checkpoint()
    target(*args)
   except job_control.JobCancelled as failure:
    message=str(failure)
    with lock:
     for result in [*state['actionResults'].values(),*(state.get(k) for k in ('claimResult','freeResult','dailyResult','allyResult','unlockResult','eventResult'))]:
      if isinstance(result,dict) and result.get('running'):result.update(running=False,cancelled=True,error=message)
     balances=state.get('accountBalances')
     if isinstance(balances,dict) and balances.get('running'):
      balances.update(running=False,cancelled=True,error=message,current='Stopped')
     if isinstance(state.get('multiRun'),dict) and state['multiRun'].get('running'):
      state['multiRun'].update(running=False,cancelled=True,error=message)
     state.update(busy=False,error=message)
    operation_log.emit(message,'warning')
 threading.Thread(target=work,daemon=True).start()

@op.tracked('Connect account',error=lambda:state['error'])
def connect(force_native=False,ally_code=None):
 try:
  from connection import connect_account
  if ally_code is None and not force_native:
   with lock:
    if state['profile']:ally_code=state['profile'].get('allyCode') or None
  session,profile=connect_account(force_native=force_native,saved_only=('--saved-only' in sys.argv and not force_native) or ally_code is not None,account_id=ally_code)
  with lock:
   if state['profile'] and state['profile'].get('allyCode')!=profile.get('allyCode'):state.update(claimResult=None,freeResult=None,dailyResult=None,allyResult=None,unlockResult=None,eventPreview=None,eventResult=None,actionResults={})
   state.update(connected=True,busy=False,profile=profile,session=session,error=None,multiRun=None,guildSettings=None)
 except Exception as e:
  # Only fixed local messages / numeric server error codes; never serialize exceptions containing requests.
  message=str(e) if isinstance(e,RuntimeError) else 'Account connection failed. Confirm the official game is signed in and retry.'
  with lock:
   same_target=ally_code is None or not state['profile'] or str(state['profile'].get('allyCode'))==str(ally_code)
   if state['connected'] and (force_native or same_target):state.update(busy=False,error=message)
   else:state.update(connected=False,busy=False,profile=None,session=None,error=message)

def link_running_game():
 """Save a newly linked native session without replacing an active run's session."""
 try:
  from connection import connect_account
  session,profile=connect_account(force_native=True)
  name=profile.get('name') or 'SWGoH account';ally_code=str(profile.get('allyCode') or '')
  with lock:
   state['linkStatus']=dict(running=False,ok=True,queued=True,name=name,allyCode=ally_code,message=f'Linked {name}; the current run keeps its fixed queue. This account will join the next run.')
  operation_log.emit(f'Linked running game: {name} · queued for the next run','success')
 except job_control.JobCancelled as failure:
  message=str(failure)
  with lock:state['linkStatus']=dict(running=False,ok=False,queued=False,error=message)
  operation_log.emit('Running-game link cancelled','warning')
 except Exception as failure:
  message=str(failure) if isinstance(failure,(RuntimeError,ValueError)) else 'Could not link the running game. Confirm the official game is signed in and retry.'
  with lock:state['linkStatus']=dict(running=False,ok=False,queued=False,error=message)
  operation_log.emit(message,'warning')

def saved_accounts():
 try:return session_store.list_accounts()
 except session_store.StoreError:return []

@op.tracked('Refresh alt balances',error=lambda:state['error'])
def account_balances_worker(force=False):
 try:
  from account_balances import fetch
  with lock:
   accounts=saved_accounts();profile=state.get('profile');active_session=state.get('session');cached={row.get('allyCode'):row for row in (state.get('accountBalances') or {}).get('accounts',[]) if isinstance(row,dict)}
  def progress(done,total,name):
   operation_log.emit(f'Alt balances: refreshed {done}/{total} · {name}')
   with lock:state['accountBalances'].update(completed=done,total=total,current=name)
  result=fetch(accounts,profile,cached,progress=progress,active_session=active_session,force=force)
  with lock:
   state['accountBalances']=dict(result,running=False,completed=len(result.get('accounts',[])),total=len(accounts),current='Complete')
   state.update(busy=False,error=None)
  operation_log.emit('Saved alt balances updated','success')
 except Exception as failure:
  message=str(failure) if isinstance(failure,(RuntimeError,ValueError)) else 'Saved alt balances could not be refreshed.'
  with lock:state['accountBalances'].update(running=False,error=message);state.update(busy=False,error=message)
  operation_log.emit(message,'warning')
 except job_control.JobCancelled as failure:
  message=str(failure)
  with lock:
   state['accountBalances'].update(running=False,cancelled=True,error=message,current='Stopped')
   state.update(busy=False,error=message)
  operation_log.emit('Alt balance refresh cancelled after active requests finished','warning')

@op.tracked('Multi-account activity',error=lambda:state['error'])
def multi_action_worker(path,payload,accounts):
 operation_log.emit('Started across '+str(len(accounts))+' saved accounts')
 try:
  from multi_account import run
  def progress(ally_code,value):
   name=value.get('name') or ally_code;current=value.get('current')
   if current:operation_log.emit('['+name+'] '+str(current))
   with lock:
    batch=state.get('multiRun') or {};rows=batch.get('accounts',[])
    row=next((item for item in rows if item.get('allyCode')==ally_code),None)
    if row:row.update({k:v for k,v in value.items() if k!='name'})
    else:rows.append(dict(allyCode=ally_code,name=name,**{k:v for k,v in value.items() if k!='name'}))
    batch['accounts']=rows;state['multiRun']=batch
  result=run(path,payload,accounts,progress)
  with lock:
   selected=state.get('profile',{}).get('allyCode') if state.get('profile') else None
   match=next((entry for entry in result['accounts'] if str(entry['allyCode'])==str(selected)),None)
   active_session=state.get('session')
  if match and active_session:
   try:profile=active_session.account()
   except Exception:profile=None
   if profile:
    with lock:
     if state.get('profile',{}).get('allyCode')==selected:state['profile']=profile
  operation_log.emit('Finished across saved accounts'+(': '+result['error'] if result.get('error') else ''),'warning' if result.get('error') else 'success')
  with lock:state.update(multiRun=result,busy=False,error=result.get('error'))
 except job_control.JobCancelled as failure:
  message=str(failure)
  with lock:
   if state.get('multiRun'):state['multiRun'].update(running=False,cancelled=True,error=message)
   state.update(busy=False,error=message)
  operation_log.emit('Multi-account run cancelled','warning')
 except Exception as failure:
  message=str(failure) if isinstance(failure,(RuntimeError,ValueError)) else 'The multi-account activity could not be confirmed.'
  with lock:
   if state.get('multiRun'):state['multiRun'].update(running=False,error=message)
   state.update(busy=False,error=message)
  operation_log.emit(message,'warning')
@op.tracked('Refresh account',error=lambda:state['error'])
def refresh():
 try:
  with lock:session=state['session']
  if not session:raise RuntimeError('Connect the account first.')
  profile=session.account()
  with lock:state.update(profile=profile,busy=False,error=None)
 except Exception as failure:
  from connection import auth_recovery_message
  message=auth_recovery_message(failure) or 'Could not refresh account data. Reconnect if the game session has expired.'
  with lock:state.update(busy=False,error=message)
class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(ROOT),**kwargs)
 def log_message(self,*args):pass
 def allowed(self):return self.headers.get('Host')==f'127.0.0.1:{PORT}'
 def end_headers(self):
  origin=self.headers.get('Origin')
  if trusted(origin):
   self.send_header('Access-Control-Allow-Origin',origin)
   self.send_header('Vary','Origin')
   self.send_header('Access-Control-Allow-Private-Network','true')
  super().end_headers()
 def do_OPTIONS(self):
  if not self.allowed() or not trusted(self.headers.get('Origin')):return self.reply({'error':'Untrusted origin'},403)
  self.send_response(204)
  self.send_header('Access-Control-Allow-Methods','GET, POST, OPTIONS')
  self.send_header('Access-Control-Allow-Headers','Content-Type, X-Companion-Nonce')
  self.send_header('Access-Control-Max-Age','600');self.end_headers()
 def reply(self,data,code=200):
  raw=json.dumps(data).encode();self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
 def do_GET(self):
  if not self.allowed():return self.reply({'error':'Invalid host'},403)
  if self.headers.get('Origin') and not trusted(self.headers.get('Origin')):return self.reply({'error':'Untrusted origin'},403)
  if urlparse(self.path).path=='/__companion_entry' and CONFIG['server']:
   self.send_response(308);self.send_header('Location','/starwars/');self.send_header('Content-Length','0');self.end_headers();return
  if self.path=='/api/status':
   with lock:self.reply(dict(connected=state['connected'],busy=state['busy'],error=state['error'],profile=state['profile'],savedAccounts=saved_accounts(),accountBalances=state['accountBalances'],linkStatus=state.get('linkStatus'),guildSettings=state.get('guildSettings'),nonce=NONCE,jobControl=job_control.public(),operationLog=operation_log.snapshot(),operationProgress=op.snapshot(),shipmentWatcher=shipment_watcher.public(),operationHistory=__import__('private_run_log').public(),claimResult=state['claimResult'],freeResult=state['freeResult'],dailyResult=state['dailyResult'],allyResult=state['allyResult'],unlockResult=state['unlockResult'],eventPreview=state['eventPreview'],eventResult=state['eventResult'],actionResults=state['actionResults'],multiRun=state['multiRun']))
  elif self.path=='/api/browser-settings' and CONFIG['server']:
   try:
    from runtime_config import data_directory
    preferences=json.loads((data_directory()/'browser-settings.json').read_text(encoding='utf-8'))
   except (OSError,ValueError):preferences=dict(schema=1,values={})
   if not isinstance(preferences,dict) or preferences.get('schema')!=1 or not isinstance(preferences.get('values'),dict):preferences=dict(schema=1,values={})
   try:
    from private_scene_preferences import PrivateScenePreferences
    preferences['values'].update(PrivateScenePreferences().read()['values'])
   except (OSError,ValueError):return self.reply({'error':'Private scene preferences could not be read securely'},503)
   self.reply(preferences)
  elif self.path=='/api/migration/public-key' and CONFIG['server']:
   from private_migration import public_key
   self.reply(public_key())
  elif self.path=='/api/actions':
   from actions import descriptors
   self.reply({'actions':descriptors()})
  elif self.path.startswith('/api/telemetry-history'):
   try:
    query=parse_qs(urlparse(self.path).query)
    import telemetry_history
    self.reply(telemetry_history.instance().history(int(query.get('after',['0'])[0]),int(query.get('limit',['1000'])[0]),query.get('account',[None])[0]))
   except (ValueError,TypeError):self.reply({'error':'Invalid telemetry history filter'},400)
  elif self.path.startswith('/api/quest-history'):
   try:
    query=parse_qs(urlparse(self.path).query);limit=int(query.get('limit',['200'])[0]);ally_code=query.get('account',[''])[0]
    if not 1<=limit<=1000 or ally_code and (not ally_code.isdigit() or not 3<=len(ally_code)<=12):raise ValueError()
   except (ValueError,TypeError):return self.reply({'error':'Invalid quest history filter'},400)
   import quest_history
   self.reply(quest_history.history(limit,ally_code or None))
  elif urlparse(self.path).path=='/api/guild/settings':
   with lock:
    session=state.get('session');connected=state.get('connected');busy=state.get('busy')
    if not connected or not session:return self.reply({'error':'Connect the guild leader account first'},409)
    if busy:return self.reply({'error':'Wait for the current account activity to finish'},409)
    state['busy']=True
   try:
    import guild
    value=guild.settings(session)
    with lock:
     state['guildSettings']=value
     if state.get('profile') is not None:state['profile']['guildSettings']=value
     state['busy']=False
    self.reply(value)
   except Exception as failure:
    with lock:state['busy']=False
    if getattr(failure,'code',None) is not None:return self.reply({'error':f'Guild settings read was rejected by the server (code {failure.code}).'},502)
    self.reply({'error':str(failure) if isinstance(failure,(RuntimeError,ValueError)) else 'Guild settings could not be loaded. Refresh the account and try again.'},502)
  elif self.path.startswith('/api/'):self.reply({'error':'Unknown endpoint'},404)
  else:super().do_GET()
 def do_POST(self):
  if not self.allowed() or not trusted(self.headers.get('Origin')) or not secrets.compare_digest(self.headers.get('X-Companion-Nonce',''),NONCE):return self.reply({'error':'Trusted origin and local nonce required'},403)
  if self.path=='/api/browser-settings' and CONFIG['server']:
   try:
    size=int(self.headers.get('Content-Length','0'))
    if not 0<size<=4096:raise ValueError()
    value=json.loads(self.rfile.read(size))
    if not isinstance(value,dict) or set(value)!={'schema','values'} or type(value['schema']) is not int or value['schema']!=1:raise ValueError()
    from private_scene_preferences import PrivateScenePreferences
    return self.reply(PrivateScenePreferences().update(value['values']))
   except (ValueError,TypeError,OSError):return self.reply({'error':'Choose a supported scene view or Cantina room'},400)
  if self.path=='/api/migration/import' and CONFIG['server']:
   from private_migration import import_envelope,MAX_ENVELOPE
   try:
    size=int(self.headers.get('Content-Length','0'))
    if not 0<size<=MAX_ENVELOPE:return self.reply({'error':'Encrypted import exceeds its size bound'},413)
    value=json.loads(self.rfile.read(size))
    with lock:result=import_envelope(value,busy=state['busy'])
    return self.reply(result)
   except Exception:return self.reply({'error':'Private migration was rejected. The service remains read-only; inspect the private migration validation.'},400)
  if not __import__('runtime_config').automation_allowed():return self.reply({'error':'Private service is read-only until the local account handoff is complete.'},423)
  size=int(self.headers.get('Content-Length','0'))
  if size>(1048576 if self.path=='/api/results/restore' else 262144 if self.path=='/api/bronzium/resume' else 65536 if self.path=='/api/accounts/run' else 1024):return self.reply({'error':'Request too large'},413)
  if self.path=='/api/accounts/balances':
   try:
    payload=json.loads(self.rfile.read(size) or b'{}')
    if not isinstance(payload,dict) or set(payload)-{'force'} or ('force' in payload and type(payload['force']) is not bool):raise ValueError()
   except (ValueError,TypeError):return self.reply({'error':'Invalid balance refresh options'},400)
   with lock:
    if state['busy']:return self.reply({'error':'Wait for the current account activity to finish'},409)
    accounts=saved_accounts()
    if len(accounts)<2:return self.reply({'error':'Save at least two accounts to view all alt balances'},409)
    state.update(busy=True,error=None)
    state['accountBalances'].update(running=True,error=None,completed=0,total=len(accounts),current='Starting')
    launch_worker(account_balances_worker,(payload.get('force',False),))
   self.reply({'running':True,'accounts':len(accounts)},202)
  elif self.path=='/api/guild/settings':
   try:
    payload=json.loads(self.rfile.read(size) or b'{}')
    if not isinstance(payload,dict):raise ValueError()
   except (ValueError,TypeError):return self.reply({'error':'Guild settings must be a JSON object'},400)
   with lock:
    session=state.get('session');connected=state.get('connected');busy=state.get('busy')
    if not connected or not session:return self.reply({'error':'Connect the guild leader account first'},409)
    if busy:return self.reply({'error':'Wait for the current account activity to finish'},409)
    state['busy']=True
   try:
    import guild
    value=guild.update_settings(session,payload)
    with lock:
     state['guildSettings']=value
     if state.get('profile') is not None:
      state['profile']['guild']=value.get('name','')
      state['profile']['guildSettings']=value
     state['busy']=False;state['error']=None
    operation_log.emit('Guild settings updated and confirmed','success');self.reply(value)
   except Exception as failure:
    with lock:state['busy']=False;state['error']=str(failure) if isinstance(failure,(RuntimeError,ValueError)) else 'Guild settings could not be confirmed.'
    if getattr(failure,'code',None) is not None:return self.reply({'error':f'Guild settings rejected by the server (code {failure.code}).'},502)
    if isinstance(failure,RuntimeError) and 'not the guild leader' in str(failure):return self.reply({'error':str(failure)},403)
    self.reply({'error':str(failure) if isinstance(failure,(RuntimeError,ValueError)) else 'Guild settings could not be confirmed.'},400)
  elif self.path=='/api/cancel':
   try:
    payload=json.loads(self.rfile.read(size) or b'{}')
    if not isinstance(payload,dict) or set(payload)!={'jobId'} or not isinstance(payload['jobId'],str):raise ValueError()
   except (ValueError,TypeError):return self.reply({'error':'Choose the running job'},400)
   if not job_control.cancel(payload['jobId']):return self.reply({'error':'That job has already finished. Refresh the status.'},409)
   operation_log.emit('Cancel requested; waiting for the current game request to finish','warning')
   self.reply({'cancelRequested':True},202)
  elif self.path=='/api/results/restore':
   try:
    saved=json.loads(self.rfile.read(size));results=saved['results'];allowed={'allyResult','eventResult','eventPreview','dailyResult','freeResult','claimResult','unlockResult','actionResults'}
    if not isinstance(results,dict) or any(k not in allowed or v is not None and not isinstance(v,dict) for k,v in results.items()):raise ValueError()
   except (ValueError,KeyError,TypeError):return self.reply({'error':'Invalid result summaries'},400)
   with lock:
    if not state['connected'] or state['busy']:return self.reply({'error':'An idle connected account is required'},409)
    if saved.get('allyCode')!=state['profile']['allyCode']:return self.reply({'error':'Summaries belong to a different account'},409)
    for key,value in results.items():
     if value is not None and 'running' in value:value=dict(value,running=False)
     state[key]=value
   self.reply({'restored':True})
  elif self.path.startswith('/api/action/'):
   from actions import ACTIONS
   id=self.path[len('/api/action/'):]
   if id not in ACTIONS:return self.reply({'error':'Unknown activity'},404)
   try:
    payload=json.loads(self.rfile.read(size) or b'{}')
    if not isinstance(payload,dict):raise ValueError()
   except (ValueError,TypeError):return self.reply({'error':'A JSON object is required'},400)
   with lock:
    if not state['connected']:return self.reply({'error':'Connect first'},409)
    if state['busy']:return self.reply({'error':'Another operation is running'},409)
    state.update(busy=True,error=None);state['actionResults'][id]={'running':True,'results':[]};launch_worker(action_worker,(id,payload))
   self.reply({'running':True},202)
  elif self.path=='/api/accounts/run':
   try:
    payload=json.loads(self.rfile.read(size) or b'{}')
    if not isinstance(payload,dict) or set(payload)!={'path','payload'} or not isinstance(payload['path'],str) or not isinstance(payload['payload'],dict):raise ValueError()
   except (ValueError,TypeError):return self.reply({'error':'Choose an activity and its options'},400)
   from multi_account import SUPPORTED_PATHS
   path=payload['path']
   if path not in SUPPORTED_PATHS and not path.startswith('/api/action/'):return self.reply({'error':'This function is not available in multi-account mode'},400)
   if path.startswith('/api/action/'):
    from actions import ACTIONS
    activity=path.removeprefix('/api/action/')
    if activity not in ACTIONS or ACTIONS[activity].get('internal'):return self.reply({'error':'This function is not available in multi-account mode'},400)
   accounts=saved_accounts()
   if not accounts:return self.reply({'error':'Link and save at least one account before running across alts'},409)
   with lock:
    if state['busy']:return self.reply({'error':'Another operation is running'},409)
    state.update(busy=True,error=None,multiRun=dict(running=True,path=path,parallelLimit=len(accounts),crystalLimit=payload['payload'].get('crystalLimit',0),accounts=[dict(allyCode=row['allyCode'],name=row['name'],current='Starting account') for row in accounts]))
    launch_worker(multi_action_worker,(path,payload['payload'],accounts))
   self.reply({'running':True,'accounts':len(accounts)},202)
  elif self.path in ('/api/connect','/api/session/link'):
   if self.path=='/api/session/link' and state['busy']:
    with lock:state['linkStatus']=dict(running=True,queued=True,message='Linking the running game; the current run keeps its fixed queue.')
    threading.Thread(target=link_running_game,daemon=True).start()
    self.reply({'connecting':True,'queued':True},202)
   else:
    with lock:
     if not state['busy']:state.update(busy=True,error=None);launch_worker(connect,(self.path=='/api/session/link',))
    self.reply({'connecting':True},202)
  elif self.path=='/api/accounts/switch':
   try:
    payload=json.loads(self.rfile.read(size) or b'{}');ally_code=payload.get('allyCode') if isinstance(payload,dict) else None
    if not isinstance(ally_code,str) or (ally_code!='legacy' and session_store.normalize_ally_code(ally_code) is None):raise ValueError()
   except (ValueError,TypeError):return self.reply({'error':'Choose one of the saved accounts'},400)
   if not any(row['allyCode']==ally_code for row in saved_accounts()):return self.reply({'error':'That account is not saved in Windows Credential Manager'},404)
   with lock:
    if state['busy']:return self.reply({'error':'Wait for the current account activity to finish'},409)
    state.update(busy=True,error=None);launch_worker(connect,(False,ally_code))
   self.reply({'connecting':True,'allyCode':ally_code},202)
  elif self.path=='/api/session/forget':
   with lock:
    if state['busy']:return self.reply({'error':'Wait for the current operation to finish'},409)
    current=state['profile'].get('allyCode') if state['profile'] else 'legacy'
    try:session_store.forget(str(current) if current and str(current)!='0' else 'legacy')
    except session_store.StoreError:return self.reply({'error':'Windows could not remove the saved session'},500)
    state.update(connected=False,profile=None,session=None,error=None,claimResult=None,freeResult=None,dailyResult=None,allyResult=None,unlockResult=None,eventPreview=None,eventResult=None,actionResults={})
   self.reply({'forgotten':True})
  elif self.path=='/api/refresh':
   with lock:
    if not state['connected']:return self.reply({'error':'Connect first'},409)
    if not state['busy']:state.update(busy=True,error=None);launch_worker(refresh)
   self.reply({'refreshing':True},202)
  elif self.path=='/api/inbox/claim-all':
   with lock:
    if not state['connected']:return self.reply({'error':'Connect first'},409)
    if state['busy']:return self.reply({'error':'Another operation is running'},409)
    state.update(busy=True,error=None,claimResult=None);launch_worker(claim_inbox)
   self.reply({'claiming':True},202)
  elif self.path in ('/api/free/claim-all','/api/free/retry-declined'):
   with lock:
    if not state['connected']:return self.reply({'error':'Connect first'},409)
    if state['busy']:return self.reply({'error':'Another operation is running'},409)
    if self.path=='/api/free/retry-declined':state['session']._free_declined={}
    state.update(busy=True,error=None,freeResult=None);launch_worker(claim_free)
   self.reply({'claiming':True},202)
  elif self.path=='/api/bronzium/stop':
   ally_cancel.set();self.reply({'stopping':True})
  elif self.path=='/api/helper/reload':
   with lock:
    if state['busy']:return self.reply({'error':'Wait for the current operation to finish'},409)
    state.update(busy=True,error=None);launch_worker(reload_features)
   self.reply({'reloading':True},202)
  elif self.path in ('/api/events/scan','/api/events/run'):
   with lock:
    if not state['connected']:return self.reply({'error':'Connect first'},409)
    if state['busy']:return self.reply({'error':'Another operation is running'},409)
    state.update(busy=True,error=None);launch_worker(event_worker,(self.path,))
   self.reply({'running':True},202)
  elif self.path in ('/api/dailies/run','/api/bronzium/spend-all','/api/bronzium/resume','/api/units/unlock-all'):
   previous=None
   if self.path=='/api/bronzium/resume':
    try:
     previous=json.loads(self.rfile.read(size));cards=previous['cards'];spent=previous['spent'];budget=previous['budget']
     if not all(isinstance(v,int) and v>=0 for v in (cards,spent,budget)) or spent!=cards*250 or spent>budget or previous.get('unverifiedCards',0) or not isinstance(previous.get('rewards',[]),list):raise ValueError()
    except (ValueError,KeyError,TypeError):return self.reply({'error':'Invalid or unverified continuation summary'},400)
   with lock:
    if not state['connected']:return self.reply({'error':'Connect first'},409)
    if state['busy']:return self.reply({'error':'Another operation is running'},409)
    state.update(busy=True,error=None)
    if self.path.startswith('/api/bronzium/'):
     if previous is None and (state['allyResult'] or {}).get('cancelled'):previous=state['allyResult']
     ally_cancel.clear();state['allyResult']=dict(previous or {'cards':0,'spent':0},running=True)
    elif self.path=='/api/units/unlock-all':state['unlockResult']={'results':[],'running':True}
    else:state['dailyResult']={'results':[],'running':True}
    launch_worker(run_activities,(self.path,previous))
   self.reply({'running':True},202)
  elif self.path=='/api/disconnect':
   with lock:
    if state['busy']:return self.reply({'error':'Another operation is running'},409)
    state.update(connected=False,profile=None,session=None,error=None)
   self.reply({'connected':False})
  else:self.reply({'error':'Unknown endpoint'},404)
@op.tracked('Claim inbox messages',error=lambda:state['error'])
def claim_inbox():
 try:
  from inbox import claim_all
  with lock:session=state['session']
  profile,result=claim_all(session)
  with lock:state.update(profile=profile,claimResult=result,busy=False,error=result['error'])
 except Exception:
  with lock:state.update(busy=False,error='Could not load the inbox. Refresh or reconnect before claiming.')
@op.tracked('Collect free rewards',error=lambda:state['error'])
def claim_free():
 try:
  from free_rewards import claim_all_free
  with lock:session=state['session']
  profile,result=claim_all_free(session)
  with lock:state.update(profile=profile,freeResult=result,busy=False,error=result['error'])
 except Exception:
  with lock:state.update(busy=False,error='Could not finish checking free rewards. Refresh or reconnect before trying again.')
def reload_features():
 try:
  protocol=sys.modules.get('protocol')
  if protocol and hasattr(protocol,'Session'):
   previous=protocol.Session;importlib.reload(protocol);latest=protocol.Session
   for method in ('rpc','active','account','enrich_profile'):setattr(previous,method,getattr(latest,method))
   protocol.Session=previous
  # Fixed project modules only. No browser-supplied paths or code are accepted.
  for name in ('account_planning','gac_quest_journal','gac_quest_reconcile','quest_donation_diagnostics','receipt_state','manual_energy_receipt','energy_refills','live_controls','rewards','unlocks','free_rewards','activities','battles','coliseum_roster','coliseum_upgrades','coliseum_journal','coliseum_scores','coliseum','era_arena','events','war','conquest','quest_requirements','journeys','objectives','traincraft','modquests','modfarm','modmanage','questmodlevels','upgrade_inventory','datacrons','lightspeed','galactic_power','fleet','objective_resources','scavenger','upgrades','journey_state','journey_ability_grants','journey_target_rules','journey_dispel','journey_npc_adapter','journey_runtime_state','journey_combat','journey_update_runtime','journey_battle_end_runtime','journey_record_translation','journey_finish_request','journey_player_policy','journey_combat_update','questcombat','grand_arena','gac_quest_requirements','grand_arena_quests','verified_quest_battles','questmissions','questlevels','questshipments','questcollection','questskills','questgear','questcomplete','smart_snapshot','smart','account_updates','multi_account','actions','connection'):
   if name in sys.modules:importlib.reload(sys.modules[name])
   else:importlib.import_module(name)
  with lock:session=state.get('session');profile=state.get('profile')
  if session and profile:
   # Rebuild derived UI data from the already-cached snapshot. Updating helper
   # code should not trigger another full GetInitialData request; the user can
   # refresh the account manually when they want a fresh server snapshot.
   from actions import enrich
   enrich(session._initial,profile)
  with lock:state.update(profile=profile,busy=False,error=None)
 except Exception:
  with lock:state.update(busy=False,error='Feature update failed. Restart the companion before continuing.')

def action_worker(id,payload):
 operation_log.emit('Started: '+id)
 with lock:session=state['session']
 try:
  from actions import execute
  def progress(value):
   current=value.get('current')
   if current:operation_log.emit(current)
   with lock:state['actionResults'][id]=value
  profile,result=execute(id,session,payload,progress)
  operation_log.emit(id+(': '+result['error'] if result.get('error') else ': finished'),'warning' if result.get('error') else 'success')
  with lock:state['actionResults'][id]=result;state.update(profile=profile,busy=False,error=result.get('error'))
 except Exception as failure:
  message=str(failure) if isinstance(failure,(ValueError,RuntimeError)) else 'Activity could not be confirmed. Refresh before retrying.'
  operation_log.emit(id+': '+message,'warning')
  with lock:state['actionResults'][id]={'running':False,'error':message};state.update(busy=False,error=message)

@op.tracked('Events',error=lambda:state['error'])
def event_worker(path):
 with lock:session=state['session']
 try:
  from events import scan_events,run_events
  if path=='/api/events/scan':
   profile,preview=scan_events(session)
   with lock:state.update(profile=profile,eventPreview=preview,busy=False)
  else:
   def progress(value):
    with lock:state['eventResult']=value
   profile,result,claims=run_events(session,progress)
   with lock:state.update(profile=profile,eventResult=result,freeResult=claims,busy=False,error=claims.get('error'))
 except Exception:
  with lock:state.update(busy=False,error='An event request could not be confirmed. Refresh before retrying.')

@op.tracked('Account activities',error=lambda:state['error'])
def run_activities(path,previous=None):
 with lock:session=state['session']
 try:
  if path=='/api/units/unlock-all':
   from unlocks import unlock_available
   def progress(value):
    with lock:state['unlockResult']=value
   profile,result=unlock_available(session,progress)
   with lock:state.update(profile=profile,unlockResult=result,busy=False,error=result.get('error'))
  elif path.startswith('/api/bronzium/'):
   from activities import spend_ally_points
   def progress(value):
    value=dict(value);refreshed=value.pop('refreshedProfile',None)
    with lock:
     if refreshed:state['profile']=refreshed
     elif state['profile'] and 'balance' in value:
      for currency in state['profile']['currencies']:
       if currency['type']==4:currency['quantity']=value['balance']
     state['allyResult']=dict(value,running=True)
   profile,result=spend_ally_points(session,progress,ally_cancel.is_set,previous)
   with lock:state.update(profile=profile,allyResult=result,busy=False,error=result.get('error'))
  else:
   from activities import run_resource_dailies,run_challenge_dailies,run_arena_daily,run_coliseum_daily,run_galactic_war_daily
   from free_rewards import claim_all_free
   def progress(value):
    with lock:state['dailyResult']={'results':list(value),'running':True}
   profile,results=run_resource_dailies(session,progress)
   def challenge_progress(value):progress(results+value)
   profile,challenge_results=run_challenge_dailies(session,challenge_progress);results+=challenge_results
   profile,arena_results=run_arena_daily(session);results+=arena_results;progress(results)
   profile,coliseum_results=run_coliseum_daily(session);results+=coliseum_results;progress(results)
   profile,war_results=run_galactic_war_daily(session);results+=war_results;progress(results)
   profile,claims=claim_all_free(session)
   pending=[d['description']+(' (reward not claimed)' if d['current']>=d['target'] else '') for d in profile['dailies'] if not d['claimed']]
   if pending:results.append(dict(activity='Daily quests',status='incomplete',reason='Remaining: '+'; '.join(pending)))
   else:results.append(dict(activity='Daily quests',status='completed'))
   with lock:state.update(profile=profile,dailyResult={'results':results,'running':False},freeResult=claims,busy=False,error=claims.get('error'))
 except Exception as e:
  message=str(e) if isinstance(e,RuntimeError) else 'Activity could not be confirmed. Refresh the account before retrying.'
  try:profile=session.account()
  except Exception:profile=None
  with lock:
   state.update(busy=False,error=message)
   if path=='/api/dailies/run' and state['dailyResult']:state['dailyResult']['running']=False
   if path=='/api/units/unlock-all' and state['unlockResult']:state['unlockResult']['running']=False
   if profile:state['profile']=profile
if __name__=='__main__':
 if not ROOT.joinpath('index.html').exists():sys.exit('Build the browser game first with npm run build.')
 print(f'SWGoH companion: {ORIGIN}\nConnect using the saved Windows game session. The official game is only needed for first linking or an expired session.\nAccount and activity functions use client calls. Live battle rendering is not connected.\nPress Ctrl+C to stop.')
 server=ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
 from local_http import configure as configure_local_http
 configure_local_http(server,Handler)
 if CONFIG['server']:
  from private_migration import restore_cached_accounts
  restore_cached_accounts(state)
 import account_inspection,live_controls
 account_inspection.install();live_controls.install();__import__('maintenance_gate').install()
 __import__('operation_log_stream').install()
 __import__('status_transport').install()
 if __import__('runtime_config').automation_allowed():shipment_watcher.start(state,lock)
 if session_store.available() and '--no-auto-connect' not in sys.argv and not __import__('maintenance_gate').public()['requested']:
  state['busy']=True;launch_worker(connect)
 if '--no-browser' not in sys.argv:webbrowser.open(ORIGIN)
 try:server.serve_forever()
 except KeyboardInterrupt:server.server_close()
