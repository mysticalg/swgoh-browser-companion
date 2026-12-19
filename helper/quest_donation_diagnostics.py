"""Redacted failure facts for queued controls and surplus-gear quest boundaries.

Never copies exception text, URLs, payloads, auth envelopes or arbitrary attrs.
"""
import re,time,math
from rpc_diagnostics import failure_context


def failure_details(failure,phase,mutation_possible=False):
 result=failure_context(failure)
 name=type(failure).__name__
 result.update(observedAt=time.time(),exceptionType=name if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,95}',name) else 'Exception',requestPhase=phase,mutationMayHaveOccurred=bool(mutation_possible),reconciliationRequired=bool(mutation_possible))
 diagnostic=getattr(failure,'diagnostic',None)
 # Only our own bounded LiveCommandError carries nested command context.
 if type(failure).__module__=='live_controls' and type(failure).__name__=='LiveCommandError' and isinstance(diagnostic,dict):
  result['liveCommand']=dict(diagnostic)
  result['mutationMayHaveOccurred']|=bool(diagnostic.get('mutationMayHaveOccurred'))
  result['reconciliationRequired']|=bool(diagnostic.get('reconciliationRequired'))
 return result


def safe_command_result(result):
 keys=('energyType','refillCost','crystalsSpent','crystalsBefore','costUnconfirmed','energyBefore','energyAfter','energyGained','purchases','refreshed')
 safe={key:result[key] for key in keys if key in result and (result[key] is None or type(result[key]) in (int,bool))}
 inner=safe_refill_failure(result.get('diagnostic'))
 if inner:safe['failureDiagnostic']=inner
 return safe


def safe_refill_failure(value):
 if not isinstance(value,dict):return {}
 safe={}
 for key in ('request','exceptionType','requestPhase','transportPhase','transportKind'):
  v=value.get(key)
  valid=(isinstance(v,str) and (re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,95}\.[A-Za-z][A-Za-z0-9_]{0,95}',v) if key=='request' else re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,95}',v)))
  if valid:safe[key]=v
 for key in ('responseCode','httpStatus','errno','winerror'):
  v=value.get(key)
  if type(v) is int and abs(v)<=2147483647:safe[key]=v
 for key in ('mutationMayHaveOccurred','reconciliationRequired'):
  if type(value.get(key)) is bool:safe[key]=value[key]
 v=value.get('observedAt')
 if type(v) in (int,float) and math.isfinite(v) and v>0:safe['observedAt']=v
 return safe
