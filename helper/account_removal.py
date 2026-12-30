"""Remove the explicitly selected saved slot, including an inactive legacy slot."""
import json
import secrets
import sys
from web_origin import trusted
import session_store

def handle(request,server):
 if not __import__('runtime_config').automation_allowed():return request.reply({'error':'The account handoff must finish first'},423)
 nonce=request.headers.get('X-Companion-Nonce','')
 if not request.allowed() or not trusted(request.headers.get('Origin')) or not nonce.isascii() or not secrets.compare_digest(nonce,server.NONCE):
  return request.reply({'error':'Trusted origin and local nonce required'},403)
 try:
  size=int(request.headers.get('Content-Length','0'))
  if not 0<=size<=1024:raise ValueError()
  payload=json.loads(request.rfile.read(size) or b'{}')
  if not isinstance(payload,dict) or set(payload) not in (set(),{'allyCode'}):raise ValueError()
  code=payload.get('allyCode')
  if code is not None and (not isinstance(code,str) or code!='legacy' and session_store.normalize_ally_code(code)!=code):raise ValueError()
 except (ValueError,TypeError,RecursionError):return request.reply({'error':'Choose one saved account to remove'},400)
 with server.lock:
  state=server.state
  if state.get('busy') or (state.get('linkStatus') or {}).get('running'):
   return request.reply({'error':'Wait for the current operation to finish'},409)
  current=str((state.get('profile') or {}).get('allyCode') or 'legacy')
  if current=='0':current='legacy'
  code=code or current
  if not any(row.get('allyCode')==code for row in server.saved_accounts()):
   return request.reply({'error':'That account is no longer saved'},404)
  try:session_store.forget(code)
  except session_store.StoreError:return request.reply({'error':'The selected saved session could not be removed'},500)
  if code==current:
   state.update(connected=False,profile=None,session=None,error=None,claimResult=None,freeResult=None,dailyResult=None,allyResult=None,unlockResult=None,eventPreview=None,eventResult=None,actionResults={})
  state.get('_accountInspection',{}).pop(code,None)
 return request.reply(dict(forgotten=True,allyCode=code))

def install(server=None):
 server=server or sys.modules.get('__main__')
 if not hasattr(server,'Handler') or not callable(getattr(server,'saved_accounts',None)):return
 handler=server.Handler
 if handler.__dict__.get('_selected_account_removal_installed'):return
 original=handler.do_POST
 def do_POST(self):
  if self.path=='/api/session/forget':return handle(self,server)
  return original(self)
 handler.do_POST=do_POST;handler._selected_account_removal_installed=True
