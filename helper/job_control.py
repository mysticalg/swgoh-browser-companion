"""Cooperative cancellation at game-request boundaries, scoped to one job."""
import functools,threading,uuid
from contextlib import contextmanager

class JobCancelled(BaseException):
 pass

_lock=threading.RLock()
_local=threading.local()
_active=None

def begin():
 global _active
 token=dict(id=uuid.uuid4().hex,event=threading.Event())
 with _lock:_active=token
 return token

def public():
 with _lock:
  return dict(supported=True,id=_active['id'] if _active else None,cancelRequested=bool(_active and _active['event'].is_set()))

def cancel(identifier):
 with _lock:
  if not _active or identifier!=_active['id']:return False
  _active['event'].set()
  return True

def checkpoint():
 # Most workers carry the token explicitly, but a few library-created child
 # threads may not inherit thread-local state. Cancellation is for the one
 # active companion job, so consult the active token as a broadcast fallback
 # as well. This prevents a detached child from continuing to issue RPCs after
 # the user has stopped the parent job.
 token=getattr(_local,'token',None)
 with _lock:active=_active
 if any(candidate and candidate['event'].is_set() for candidate in (token,active)):
  raise JobCancelled('Cancelled by user. Refresh account before resuming.')

def current():return getattr(_local,'token',None)

@contextmanager
def attach(token):
 previous=getattr(_local,'token',None);_local.token=token
 try:yield
 finally:_local.token=previous

@contextmanager
def scope(token):
 global _active
 previous=getattr(_local,'token',None);_local.token=token
 try:yield
 finally:
  _local.token=previous
  with _lock:
   if _active is token:_active=None

def install(session_class=None):
 if session_class is None:
  from protocol import Session
  session_class=Session
 if session_class.__dict__.get('_job_control_installed'):return
 original=session_class.rpc
 @functools.wraps(original)
 def rpc(self,*args,**kwargs):
  checkpoint()
  result=original(self,*args,**kwargs)
  # A cancel can arrive while urllib is waiting on the game server. Discard
  # that reply before the caller can treat the action as complete or enqueue
  # its next step. The server may already have applied the request, so callers
  # must refresh before retrying after cancellation.
  checkpoint()
  return result
 session_class.rpc=rpc
 session_class._job_control_installed=True
