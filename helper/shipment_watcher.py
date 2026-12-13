"""Stable watcher facade, including a quiet upgrade of the legacy minute loop."""
import importlib,sys
import shipment_watcher_runtime as runtime
INTERVAL=runtime.INTERVAL
# An older running loop resolves this exact module global. Keep it disabled
# while new functions delegate to the independently configured daily runtime.
enabled=False

def public():return runtime.public()
def configure(session,payload,progress):return runtime.configure(session,payload,progress)
def check_now(session,payload,progress):return runtime.check_now(session,payload,progress)
def start(state,lock):return runtime.start(state,lock)
def stop():return runtime.stop()

def refresh():
 if not runtime.stop():raise RuntimeError('Shipment watcher is still finishing')
 importlib.reload(runtime)
 server=sys.modules.get('__main__')
 if getattr(server,'PORT',None)==__import__('runtime_config').port() and hasattr(server,'state') and hasattr(server,'lock') and __import__('runtime_config').automation_allowed():runtime.start(server.state,server.lock)
