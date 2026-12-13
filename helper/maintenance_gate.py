"""Next-idle handoff guard. Existing workers finish; new HTTP jobs stay stopped."""
import json,secrets,sys,threading
from runtime_config import data_directory,port
from web_origin import trusted

def public():
 try:
  value=json.loads((data_directory()/'maintenance.json').read_text(encoding='utf-8'))
  return dict(requested=value.get('requested') is True,reason='Private service handoff',requestedAt=value.get('requestedAt'))
 except (OSError,ValueError,TypeError):return dict(requested=False)

def install(server=None):
 server=server or sys.modules.get('__main__')
 if getattr(server,'PORT',None)!=port() or not hasattr(server,'Handler'):return
 handler=server.Handler
 if handler.__dict__.get('_maintenance_gate_version')==2:return
 original_get,original_post=handler.do_GET,handler.do_POST
 def do_GET(self):
  if self.path!='/api/status':return original_get(self)
  reply=self.reply
  def enriched(value,code=200):
   if code==200 and isinstance(value,dict):value=dict(value,maintenance=public())
   return reply(value,code)
  self.reply=enriched
  try:return original_get(self)
  finally:self.reply=reply
 def do_POST(self):
  if self.path=='/api/helper/handoff-stop' and public()['requested']:
   if __import__('runtime_config').server_mode():return self.reply({'error':'This handoff endpoint is local only'},403)
   if not self.allowed() or not trusted(self.headers.get('Origin')) or not secrets.compare_digest(self.headers.get('X-Companion-Nonce',''),server.NONCE):return self.reply({'error':'Trusted origin and companion nonce required'},403)
   with server.lock:
    if server.state.get('busy') or (server.state.get('multiRun') or {}).get('running') or (server.state.get('operationProgress') or {}).get('running'):
     return self.reply({'error':'Wait for every account job to finish'},409)
    import live_controls
    if any(row.get('status') in ('queued','running') for row in live_controls.public()['commands']):return self.reply({'error':'Live commands are still pending'},409)
    server.state['_handoffStopping']=True
   result=self.reply({'stopping':True,'accountJobsInterrupted':False},202)
   threading.Thread(target=server.server.shutdown,daemon=True,name='private-handoff-stop').start()
   return result
  if public()['requested'] and self.path not in ('/api/cancel','/api/helper/reload'):
   if not self.allowed() or not trusted(self.headers.get('Origin')) or not secrets.compare_digest(self.headers.get('X-Companion-Nonce',''),server.NONCE):return self.reply({'error':'Trusted origin and companion nonce required'},403)
   return self.reply({'error':'The current run is finishing for a private-service handoff. New account actions are paused.'},423)
  return original_post(self)
 handler.do_GET,handler.do_POST=do_GET,do_POST;handler._maintenance_gate_installed=True;handler._maintenance_gate_version=2
