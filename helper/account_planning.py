"""One full display build per task; confirmed reads remain mutation-aware."""
import functools

_COUNTERS=('fullAccountReads','accountCacheHits','previewBuilds','previewCacheHits','deferredPreviewBuilds','accountReadSeconds','previewBuildSeconds')

def record(session,name,amount=1):
 stats=getattr(session,'_account_call_stats',None)
 if stats is None:stats={};session._account_call_stats=stats
 stats[name]=stats.get(name,0)+amount

def counts(session):
 stats=getattr(session,'_account_call_stats',{})
 return {key:stats.get(key,0) for key in _COUNTERS}

def delta(before,after):
 return {key:round(after.get(key,0)-before.get(key,0),4) if key.endswith('Seconds') else after.get(key,0)-before.get(key,0) for key in _COUNTERS}

def deferred(session):return getattr(session,'_account_planning_depth',0)>0

def finish(session,profile):
 from protocol import native_session
 if not native_session(session):return profile
 if deferred(session):
  record(session,'deferredPreviewBuilds');return profile
 # Resource-only receipts do not prove saved quest/mission flags. Reconcile
 # them once when the task needs its complete final display, never per refill.
 if profile.get('snapshotRevision') and profile.get('balanceRevision')!=profile['snapshotRevision']:
  profile=session.account(compact=True)
 from account_updates import enriched_snapshot,operation_scope
 return enriched_snapshot(session,profile,operation_scope())

def planning(fn=None,*,session_arg=0):
 """Nested Smart constituents share compact, confirmed account state.

 The API task owns its operation scope and Session. Display finalizers defer
 to one outer finalizer; writes still invalidate the confirmed read cache.
 """
 if fn is None:return lambda function:planning(function,session_arg=session_arg)
 @functools.wraps(fn)
 def wrapped(*args,**kwargs):
  session=args[session_arg] if len(args)>session_arg else kwargs.get('session')
  if session is None:return fn(*args,**kwargs)
  depth=getattr(session,'_account_planning_depth',0);before=counts(session)
  session._account_planning_depth=depth+1
  try:value=fn(*args,**kwargs)
  finally:session._account_planning_depth=depth
  if depth or not isinstance(value,tuple) or len(value)<2 or not isinstance(value[0],dict):return value
  profile=finish(session,value[0])
  from protocol import native_session
  result=value[1]
  if native_session(session) and isinstance(result,dict):result={**result,'accountCalls':delta(before,counts(session))}
  return (profile,result,*value[2:])
 return wrapped
