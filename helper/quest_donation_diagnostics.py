"""Redacted failure facts for queued controls and surplus-gear quest boundaries.

Never copies exception text, URLs, payloads, auth envelopes or arbitrary attrs.
"""
import re,time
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
 keys=('energyType','refillCost','crystalsSpent','costUnconfirmed','energyBefore','energyAfter','energyGained','purchases','refreshed')
 return {key:result[key] for key in keys if key in result and (result[key] is None or type(result[key]) in (int,bool))}
