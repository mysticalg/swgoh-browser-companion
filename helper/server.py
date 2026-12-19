"""Local companion: serves the browser game and read-only account connection.
Bind loopback only; require exact origin, host and an ephemeral CSRF nonce.
No tokens, profile data or RPC payloads are written to project files or console.
Game sessions may be saved in the current user's Windows Credential Manager vault.
"""
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
import json,threading,secrets,sys,webbrowser
import importlib
from session_reader import Reader
from protocol import Session,ALLOWED_HOSTS
from urllib.parse import urlparse
import session_store
import operation_log
from run_control import Control,Cancelled
from web_origin import trusted
ROOT=Path(__file__).resolve().parent.parent/'dist';PORT=5185;ORIGIN=f'http://127.0.0.1:{PORT}';NONCE=secrets.token_urlsafe(32)
state={'connected':False,'busy':False,'profile':None,'session':None,'error':None,'claimResult':None,'freeResult':None,'dailyResult':None,'allyResult':None,'unlockResult':None,'eventPreview':None,'eventResult':None,'actionResults':{},'runControl':None};lock=threading.Lock();ally_cancel=threading.Event()
def connect(force_native=False):
 try:
  from connection import connect_account
  session,profile=connect_account(force_native=force_native,saved_only='--saved-only' in sys.argv and not force_native)
  with lock:
   if state['profile'] and state['profile'].get('allyCode')!=profile.get('allyCode'):state.update(claimResult=None,freeResult=None,dailyResult=None,allyResult=None,unlockResult=None,eventPreview=None,eventResult=None,actionResults={})
   state.update(connected=True,busy=False,profile=profile,session=session,error=None)
 except Exception as e:
  # Only fixed local messages / numeric server error codes; never serialize exceptions containing requests.
  message=str(e) if isinstance(e,RuntimeError) else 'Account connection failed. Confirm the official game is signed in and retry.'
  with lock:state.update(connected=False,busy=False,profile=None,session=None,error=message)
def refresh():
 try:
  with lock:session=state['session']
  if not session:raise RuntimeError('Connect the account first.')
  profile=session.account()
  with lock:state.update(profile=profile,busy=False,error=None)
 except Exception:
  with lock:state.update(busy=False,error='Could not refresh account data. Reconnect if the game session has expired.')
class Handler(SimpleHTTPRequestHandler):
 native_combat_guard=True
 def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(ROOT),**kwargs)
 def guess_type(self,path):
  # Windows registry associations can incorrectly label JS as text/plain.
  fixed={'.js':'text/javascript','.mjs':'text/javascript','.css':'text/css','.json':'application/json','.wasm':'application/wasm'}
  return fixed.get(Path(path).suffix.lower()) or super().guess_type(path)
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
  if self.path=='/api/status':
   from native_combat import public as native_public
   with lock:self.reply(dict(connected=state['connected'],busy=state['busy'],error=state['error'],profile=state['profile'],nonce=NONCE,nativeCombat=native_public(state['session']) if state['session'] else None,nativeDriverConnected=bool(state['session'] and __import__('time').time()-getattr(state['session'],'_native_driver_seen',0)<30),operationLog=operation_log.snapshot(),claimResult=state['claimResult'],freeResult=state['freeResult'],dailyResult=state['dailyResult'],allyResult=state['allyResult'],unlockResult=state['unlockResult'],eventPreview=state['eventPreview'],eventResult=state['eventResult'],actionResults=state['actionResults'],operation=state['runControl'].public() if state['runControl'] else None))
  elif self.path=='/api/actions':
   from actions import descriptors
   self.reply({'actions':descriptors()})
  elif self.path.startswith('/api/'):self.reply({'error':'Unknown endpoint'},404)
  else:super().do_GET()
 def do_POST(self):
  if not self.allowed() or not trusted(self.headers.get('Origin')) or not secrets.compare_digest(self.headers.get('X-Companion-Nonce',''),NONCE):return self.reply({'error':'Trusted origin and local nonce required'},403)
  size=int(self.headers.get('Content-Length','0'))
  from native_combat import active as native_active
  if state['session'] and native_active(state['session']) and not self.path.startswith('/api/action/native.') and self.path!='/api/refresh':return self.reply({'error':'Official-client combat owns the account. Stop that run before another account operation.'},409)
  if size>(1048576 if self.path=='/api/results/restore' else 16384 if self.path=='/api/action/mods.sell' else 262144 if self.path=='/api/bronzium/resume' else 1024):return self.reply({'error':'Request too large'},413)
  if self.path=='/api/operation/cancel':
   try:payload=json.loads(self.rfile.read(size) or b'{}')
   except ValueError:return self.reply({'error':'Invalid cancellation request'},400)
   with lock:
    control=state['runControl']
    if not isinstance(payload,dict) or not control or payload.get('id')!=control.id or not state['busy'] or control.status not in ('running','cancelling'):return self.reply({'error':'That run is no longer active'},409)
    control.request_cancel()
   operation_log.emit('Cancellation requested; waiting for the current request to settle.','warning')
   return self.reply({'cancelling':True},202)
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
    state.update(busy=True,error=None);state['actionResults'][id]={'running':True,'results':[]}
    state['runControl']=Control(id) if id in ('smart.run','quests.complete') else None
    threading.Thread(target=action_worker,args=(id,payload),daemon=True).start()
   self.reply({'running':True},202)
  elif self.path in ('/api/connect','/api/session/link'):
   with lock:
    if not state['busy']:state.update(busy=True,error=None);threading.Thread(target=connect,args=(self.path=='/api/session/link',),daemon=True).start()
   self.reply({'connecting':True},202)
  elif self.path=='/api/session/forget':
   with lock:
    if state['busy']:return self.reply({'error':'Wait for the current operation to finish'},409)
    try:session_store.forget()
    except session_store.StoreError:return self.reply({'error':'Windows could not remove the saved session'},500)
    state.update(connected=False,profile=None,session=None,error=None,claimResult=None,freeResult=None,dailyResult=None,allyResult=None,unlockResult=None,eventPreview=None,eventResult=None,actionResults={})
   self.reply({'forgotten':True})
  elif self.path=='/api/refresh':
   with lock:
    if not state['connected']:return self.reply({'error':'Connect first'},409)
    if not state['busy']:state.update(busy=True,error=None);threading.Thread(target=refresh,daemon=True).start()
   self.reply({'refreshing':True},202)
  elif self.path=='/api/inbox/claim-all':
   with lock:
    if not state['connected']:return self.reply({'error':'Connect first'},409)
    if state['busy']:return self.reply({'error':'Another operation is running'},409)
    state.update(busy=True,error=None,claimResult=None);threading.Thread(target=claim_inbox,daemon=True).start()
   self.reply({'claiming':True},202)
  elif self.path in ('/api/free/claim-all','/api/free/retry-declined'):
   with lock:
    if not state['connected']:return self.reply({'error':'Connect first'},409)
    if state['busy']:return self.reply({'error':'Another operation is running'},409)
    if self.path=='/api/free/retry-declined':state['session']._free_declined={}
    state.update(busy=True,error=None,freeResult=None);threading.Thread(target=claim_free,daemon=True).start()
   self.reply({'claiming':True},202)
  elif self.path=='/api/bronzium/stop':
   ally_cancel.set();self.reply({'stopping':True})
  elif self.path=='/api/helper/reload':
   with lock:
    if state['busy']:return self.reply({'error':'Wait for the current operation to finish'},409)
    state.update(busy=True,error=None);threading.Thread(target=reload_features,daemon=True).start()
   self.reply({'reloading':True},202)
  elif self.path in ('/api/events/scan','/api/events/run'):
   with lock:
    if not state['connected']:return self.reply({'error':'Connect first'},409)
    if state['busy']:return self.reply({'error':'Another operation is running'},409)
    state.update(busy=True,error=None);threading.Thread(target=event_worker,args=(self.path,),daemon=True).start()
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
    threading.Thread(target=run_activities,args=(self.path,previous),daemon=True).start()
   self.reply({'running':True},202)
  elif self.path=='/api/disconnect':
   with lock:
    if state['busy']:return self.reply({'error':'Another operation is running'},409)
    state.update(connected=False,profile=None,session=None,error=None)
   self.reply({'connected':False})
  else:self.reply({'error':'Unknown endpoint'},404)
def claim_inbox():
 try:
  from inbox import claim_all
  with lock:session=state['session']
  profile,result=claim_all(session)
  with lock:state.update(profile=profile,claimResult=result,busy=False,error=result['error'])
 except Exception:
  with lock:state.update(busy=False,error='Could not load the inbox. Refresh or reconnect before claiming.')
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
  # Fixed project modules only. No browser-supplied paths or code are accepted.
  for name in ('rewards','unlocks','free_rewards','activities','battles','events','war','actions','connection'):
   if name in sys.modules:importlib.reload(sys.modules[name])
   else:importlib.import_module(name)
  with lock:connected=state['connected']
  if connected:refresh()
  else:
   with lock:state.update(busy=False,error=None)
 except Exception:
  with lock:state.update(busy=False,error='Feature update failed. Restart the companion before continuing.')

def action_worker(id,payload):
 operation_log.emit('Started: '+id)
 with lock:session=state['session'];control=state['runControl']
 if control:session._run_control=control
 try:
  from actions import execute
  def progress(value):
   if control:control.checkpoint()
   current=value.get('current')
   if current:operation_log.emit(current)
   with lock:state['actionResults'][id]=value
  profile,result=execute(id,session,payload,progress)
  if control:control.checkpoint();control.status='failed' if result.get('error') else 'finished'
  operation_log.emit(id+(': '+result['error'] if result.get('error') else ': finished'),'warning' if result.get('error') else 'success')
  with lock:state['actionResults'][id]=result;state.update(profile=profile,busy=False,error=result.get('error'))
 except Cancelled:
  session._run_control=None
  try:profile=session.account()
  except Exception:profile=None
  if control:control.status='stopped'
  message='Stopped after the in-flight request settled. Completed actions were not undone.'
  if control and control.uncertain:message+=' An uncertain request requires manual review; automatic restart is blocked.'
  operation_log.emit(message,'warning')
  with lock:
   result=dict(state['actionResults'].get(id) or {});result.update(running=False,cancelled=True,reason=message)
   state['actionResults'][id]=result;state.update(busy=False,error=None)
   if profile:state['profile']=profile
 except Exception as failure:
  if control:control.status='failed'
  message=str(failure) if isinstance(failure,(ValueError,RuntimeError)) else 'Activity could not be confirmed. Refresh before retrying.'
  operation_log.emit(id+': '+message,'warning')
  with lock:state['actionResults'][id]={'running':False,'error':message};state.update(busy=False,error=message)
 finally:
  if control and getattr(session,'_run_control',None) is control:session._run_control=None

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
 print(f'SWGoH local companion: {ORIGIN}\nConnect using the saved Windows game session. The official game is only needed for first linking or an expired session.\nAccount and activity functions use client calls. Live battle rendering is not connected.\nPress Ctrl+C to stop.')
 server=ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
 if session_store.available() and '--no-auto-connect' not in sys.argv:
  state['busy']=True;threading.Thread(target=connect,daemon=True).start()
 if '--no-browser' not in sys.argv:webbrowser.open(ORIGIN)
 try:server.serve_forever()
 except KeyboardInterrupt:server.server_close()
