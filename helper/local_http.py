"""Bounded HTTP output and normal browser-disconnect handling."""
import json,shutil,sys

ASSET_BACKLOG=128
PEER_DISCONNECTS=(ConnectionAbortedError,ConnectionResetError,BrokenPipeError)
OUTPUT_VERSION=1


def disconnected(handler):
 """Abandon only this closed browser connection, never its account activity."""
 handler.close_connection=True
 handler._peer_disconnected=True


def send_json(handler,data,code=200):
 # Keep serialization errors visible. Only the outbound HTTP transport below
 # is allowed to treat a peer disconnect as an ordinary completed request.
 raw=json.dumps(data).encode()
 if getattr(handler,'_peer_disconnected',False):return
 try:
  handler.send_response(code)
  handler.send_header('Content-Type','application/json')
  handler.send_header('Cache-Control','no-store')
  handler.send_header('Content-Length',str(len(raw)))
  handler.end_headers()
  if not getattr(handler,'_peer_disconnected',False):handler.wfile.write(raw)
 except PEER_DISCONNECTS:disconnected(handler)


def copy_static(source,output):
 try:shutil.copyfileobj(source,output)
 except PEER_DISCONNECTS:pass


def configure(server,handler):
 """No restart: existing accepted sockets/jobs remain untouched."""
 if getattr(server,'_asset_backlog',None)!=ASSET_BACKLOG:
  server.socket.listen(ASSET_BACKLOG);server._asset_backlog=ASSET_BACKLOG
 if getattr(handler,'_quiet_static_copy',False) is not True:
  def copyfile(self,source,output):
   if not getattr(self,'_peer_disconnected',False):copy_static(source,output)
  handler.copyfile=copyfile
  handler._quiet_static_copy=True
 if handler.__dict__.get('_quiet_http_output_version')!=OUTPUT_VERSION:
  original=getattr(handler,'end_headers',None)
  if callable(original):
   def end_headers(self):
    if getattr(self,'_peer_disconnected',False):return
    try:return original(self)
    except PEER_DISCONNECTS:disconnected(self)
   end_headers.__wrapped__=original
   handler.end_headers=end_headers
  handler.reply=send_json
  handler._quiet_http_output_version=OUTPUT_VERSION


def configure_running_companion():
 main=sys.modules.get('__main__')
 if not str(getattr(main,'__file__','')).replace('\\','/').endswith('/helper/server.py'):return
 server=getattr(main,'server',None);handler=getattr(main,'Handler',None)
 if server is not None and handler is not None and server.server_address==('127.0.0.1',__import__('runtime_config').port()):configure(server,handler)
