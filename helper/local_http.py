"""Bounded static-asset connection backlog and normal browser-disconnect handling."""
import shutil,sys

ASSET_BACKLOG=128


def copy_static(source,output):
 try:shutil.copyfileobj(source,output)
 except (ConnectionAbortedError,ConnectionResetError,BrokenPipeError):pass


def configure(server,handler):
 """No restart: existing accepted sockets/jobs remain untouched."""
 if getattr(server,'_asset_backlog',None)!=ASSET_BACKLOG:
  server.socket.listen(ASSET_BACKLOG);server._asset_backlog=ASSET_BACKLOG
 if getattr(handler,'_quiet_static_copy',False) is not True:
  handler.copyfile=lambda self,source,output:copy_static(source,output)
  handler._quiet_static_copy=True


def configure_running_companion():
 main=sys.modules.get('__main__')
 if not str(getattr(main,'__file__','')).replace('\\','/').endswith('/helper/server.py'):return
 server=getattr(main,'server',None);handler=getattr(main,'Handler',None)
 if server is not None and handler is not None and server.server_address==('127.0.0.1',__import__('runtime_config').port()):configure(server,handler)
