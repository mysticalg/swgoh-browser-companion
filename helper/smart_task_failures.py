"""Run-local failure evidence; observes existing calls without sending or retrying any.

Only an observed GetInitialData failure before ANY write in that task may be
skipped. Endpoint names or callback/error strings alone cannot grant that policy.
The observer is per Session, shared by nested Smart/quest passes, and removed on
exit. It neither changes the Session class nor captures request/response bodies.
"""
from contextlib import contextmanager
import functools
import re
import copy
import hashlib
import sys
from rpc_diagnostics import failure_context
import protocol

# Exact read identities already used by account_updates' cache invalidation
# policy. An unknown callback/method (including an arbitrary "Get...") is not
# assumed read-only. Recovery below is deliberately narrower: GetInitialData.
_READS={('PlayerRpc','GetInitialData'),('AuthRpc','IsSessionActive'),
        ('BattleRpc','GetEvents'),('PlayerRpc','GetPlayerArenaProfile'),
        ('LeaderboardRpc','GetLeaderboard'),('MatchMakingRpc','FindPlayer'),
        ('TerritoryRpc','GetTerritoryMapStatuses'),('ContentRpc','GetMetadata'),
        ('GameRpc','GetGameData'),('PlayerRpc','GetPlayerProfile')}
_MISSING=object()
_READS.add(('GuildRpc','GetGuildRaidStatuses'))
_SUMMARY=('crystalsSpent','creditsSpent','shipCreditsSpent','shipMaterialsSpent',
          'spent','rewards','conversions','rewardReceipts','unparsedRewardFields')


def amount(value):return max(0,value) if type(value) is int else 0


def local_snapshot_failure(session):
 """Describe the held adapter failure, never a later blocked RPC or raw error.

 Only source-owned diagnostic shapes are public. Unknown native identifiers,
 exception text and response bodies are not copied into the task report.
 """
 local=getattr(session,'_smart_snapshot',None)
 owner=getattr(sys.modules.get('smart_snapshot'),'LocalSnapshot',None)
 if owner is None or not isinstance(local,owner) or local.valid or not isinstance(local.stop_reason,str):return {}
 reason=local.stop_reason;request=None;detail=reason
 match=re.fullmatch(r'([A-Za-z][A-Za-z0-9_]{0,95}\.[A-Za-z][A-Za-z0-9_]{0,95}): (.{1,400})',reason)
 if match:request,detail=match.groups()
 rejection=re.fullmatch(r'server response code (0|[1-9][0-9]{0,9})',detail)
 if request and rejection and int(rejection[1])<=2147483647:
  code=int(rejection[1]);meaning=' (RECORDNOTFOUND)' if code==32 else ''
  return dict(reason=request+': server response code '+str(code)+meaning,
              request=request,responseCode=code,requestPhase='mutation-submission')
 # Field numbers are sufficient to identify an unsupported native schema,
 # including a newly introduced inventory segment, without logging its data.
 fields=re.fullmatch(r'(Unsupported [A-Za-z][A-Za-z -]{0,95} fields) (\[(?:\d{1,9}(?:, \d{1,9})*)?\])',detail)
 constants={'Missing action receipt','Unknown inventory delta','Account identity changed','Player level changed',
            'Account identity or level changed','Guild membership changed','Intermediate account downloads are disabled',
            'The server daily reset was reached','This activity requires a full snapshot confirmation',
            'Rejected training target must not be retried in this Smart run',
            'Level-up energy receipt is ambiguous','Level-up energy receipt does not match returned player energy',
            'Level-up mission energy debit is unavailable','Level-up battle energy debit is unavailable'}
 safe=detail if fields or detail in constants else 'Local account update could not be applied'
 return dict(reason=(request+': ' if request else '')+safe,requestPhase='reply-processing',
             **({'request':request} if request else {}))


def training_rejection(value):
 """Keep only the upgrade owner's public, bounded rejected-training facts."""
 if type(value) is not dict or value.get('kind')!='training':return {}
 from rewards import CATALOGUE
 base=value.get('base');code=value.get('serverCode');target=value.get('target');credits=value.get('expectedCredits')
 integer=lambda number,maximum=2**53-1:type(number) is int and 0<=number<=maximum
 if (not isinstance(base,str) or base not in CATALOGUE['units'] or not integer(code,2147483647)
     or not integer(target,85) or target<1 or not integer(credits,10**12)):return {}
 # Resolve the display name from shipped metadata, never exception/result text.
 result=dict(base=base,name=CATALOGUE['units'][base],kind='training',target=target,
             serverCode=code,expectedCredits=credits)
 material_ids=getattr(sys.modules.get('traincraft'),'DATA',{}).get('trainingMaterials',{})
 def material_counts(counts):
  return (type(counts) is dict and len(counts)<=100 and
          all(type(key) is str and key in material_ids and integer(amount) for key,amount in counts.items()))
 materials=value.get('materials')
 if material_counts(materials):
  result['materials']=dict(materials)
  before=value.get('beforeMaterials')
  if material_counts(before) and set(before)==set(materials):result['beforeMaterials']=dict(before)
 wallet=value.get('beforeCurrencies')
 if (type(wallet) is dict and len(wallet)<=100 and
     all(type(key) is str and re.fullmatch(r'[1-9][0-9]{0,9}',key) and int(key)<=2147483647 and integer(amount) for key,amount in wallet.items())):
  result['beforeCurrencies']=dict(wallet)
 unit=value.get('beforeUnit')
 if type(unit) is dict and set(unit)=={'level','xp'} and integer(unit['level'],85) and integer(unit['xp']):result['beforeUnit']=dict(unit)
 fingerprint=value.get('unitFingerprint')
 if type(fingerprint) is str and re.fullmatch(r'[0-9a-f]{64}',fingerprint):result['unitFingerprint']=fingerprint
 return result


def safe_cause(failure):
 context=failure_context(failure)
 if context:
  parts=[context.get('request','Game request')]
  if 'responseCode' in context:parts.append('server response code '+str(context['responseCode']))
  if 'httpStatus' in context:parts.append('HTTP '+str(context['httpStatus']))
  if 'transportKind' in context:parts.append(context['transportKind'])
  if 'transportPhase' in context:parts.append(context['transportPhase'])
  return ' · '.join(parts)
 # Preserve the existing local allow-list diagnostic, never arbitrary URLs,
 # server bodies, payloads, exception reasons or authentication text.
 message=str(failure)
 if isinstance(failure,NameError):
  name=getattr(failure,'name',None)
  if isinstance(name,str) and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,79}',name):return 'NameError: undefined '+name
 if re.fullmatch(r'Helper does not allow this method: [A-Za-z0-9_]+\.[A-Za-z0-9_]+',message):return message[:240]
 return type(failure).__name__


class Run:
 def __init__(self,session):
  self.session=session;self.frames=[];self.failed={};self.writes=0
  self.continue_after_attention=False;self.quarantined=False;self.declined_requests={};self._account_lookup_retries=set()

 @contextmanager
 def task(self,key,owner=None):
  frame=dict(key=key,owner=owner,writes=self.writes,failure=None,failure_request=None,progress={},
   crystalDebitsBefore=getattr(getattr(self.session,'_smart_snapshot',None),'crystals_spent',0))
  self.frames.append(frame)
  try:yield frame
  finally:self.frames.pop()

 def observe(self,value,owner=None):
  frame=next((f for f in reversed(self.frames) if owner is None or f['owner'] is owner),None)
  if frame is not None and isinstance(value,dict):
   # These are cumulative CONFIRMED receipt totals from existing task progress,
   # not inferred rewards or an estimate of an unresolved purchase's cost.
   frame['progress'].update(copy.deepcopy({k:value[k] for k in _SUMMARY if k in value}))
   if value.get('properCombat') is True:
    # Retain the actual bounded Coliseum rows so its existing final snapshot
    # can update their receipt verification after a later stage rejection.
    frame['progress'].update({key:value[key] for key in ('battles','earnedScore','properCombat','verificationPending') if key in value})
    if isinstance(value.get('results'),list):frame['progress']['results']=list(value['results'])

 def rpc(self,original,service,method,*args,**kwargs):
  pair=(service,method);payload=args[0] if args else kwargs.get('payload',b'')
  import account_updates
  read=pair==('PlayerRpc','GetInitialData') or account_updates.read_only_rpc(pair,payload)
  local=getattr(self.session,'_smart_snapshot',None)
  before=(local.valid,local.serial,getattr(self.session,'_initial',None),local.stop_reason,local.profile) if local is not None else None
  key=(pair,hashlib.sha256(bytes(payload)).digest()) if isinstance(payload,(bytes,bytearray)) else None
  try:
   if self.continue_after_attention and key in self.declined_requests:
    failure=protocol.RpcError(self.declined_requests[key]);failure.rpc_service=service;failure.rpc_method=method
    failure._smart_declined=True;raise failure
   if self.continue_after_attention and self.quarantined and not read:
    failure=RuntimeError('Account values await the final update; task skipped')
    failure._smart_quarantined=True;raise failure
   if not read:self.writes+=1
   return original(service,method,*args,**kwargs)
  except Exception as failure:
   # A completed mutation can be followed by a transient GetInitialData
   # response-code 3.  The mutation is not repeated; retry only this read once
   # so the server can resync the held projection before we quarantine the
   # account.  This keeps the normal Smart Complete path at two successful
   # snapshots while recovering the intermittent post-mutation lookup failure.
   retry_key=(pair, hashlib.sha256(bytes(payload)).digest(), self.writes) if pair==('PlayerRpc','GetInitialData') and isinstance(payload,(bytes,bytearray)) else None
   if (retry_key is not None and retry_key not in self._account_lookup_retries
       and isinstance(failure,protocol.RpcError) and getattr(failure,'code',None)==3
       and local is not None and before[0]):
    self._account_lookup_retries.add(retry_key)
    try:
     return original(service,method,*args,**kwargs)
    except Exception as retry_failure:
     failure=retry_failure
   if self.continue_after_attention and (getattr(failure,'code',None) in (4,5) or getattr(failure,'code',None) in (401,403)):
    self.quarantined=True
   if self.continue_after_attention and not read:
    # A matching explicit rejection has no accepted response or applied
    # update. Keep the last provided state, report the failed task, and
    # prohibit replaying this exact request. Unknown replies stay quarantined.
    declined=(getattr(failure,'_smart_declined',False) or
     protocol.native_session(self.session) and isinstance(failure,protocol.RpcError)
     and getattr(failure,'code',None) in (9,32) and pair!=('BattleRpc','BattleFinish')
     and local is not None and before[0] and local.serial==before[1]
     and getattr(self.session,'_initial',None) is before[2]
     and not getattr(self.session,'_last_rpc_updates',[])
     and getattr(failure,'rpc_service',None)==service and getattr(failure,'rpc_method',None)==method)
    if declined:
     if local is not None and before is not None:
      local.valid=before[0];local.stop_reason=before[3];local.profile=before[4]
     failure._smart_declined=True
     if key is not None:self.declined_requests[key]=failure.code
     from operation_log import emit
     emit(service+'.'+method+': declined request skipped; continuing the scan','warning')
    else:self.quarantined=True
   for frame in self.frames:frame.update(failure=failure,failure_request=(service,method))
   raise

 def describe(self,label,failure,frame):
  context=failure_context(failure)
  local_error=getattr(sys.modules.get('smart_snapshot'),'LocalStateUnavailable',None)
  local=local_snapshot_failure(self.session) if not context or local_error is not None and isinstance(failure,local_error) else {}
  if local:context={key:local[key] for key in ('request','responseCode') if key in local}
  rejected=training_rejection(getattr(failure,'_training_rejection',None))
  if context.get('request')!='UnitRpc.TrainUnit' or rejected.get('serverCode')!=context.get('responseCode'):rejected={}
  reason=local.get('reason') or safe_cause(failure)
  if context.get('responseCode')==32 and 'RECORDNOTFOUND' not in reason:reason+=' (RECORDNOTFOUND)'
  if rejected:reason+=' · '+rejected['name']+' training to level '+str(rejected['target'])
  unavailable=context.get('responseCode') in (4,5) or context.get('httpStatus') in (401,403)
  observed=frame['failure'] is failure
  writes=self.writes!=frame['writes']
  pending=bool(getattr(self.session,'_resource_receipt_batch',None) or getattr(getattr(self.session,'_smart_sim_burst_state',None),'needs_reconciliation',False))
  read=observed and frame.get('failure_request')==('PlayerRpc','GetInitialData') and context.get('request')=='PlayerRpc.GetInitialData'
  known_read=observed and frame.get('failure_request') in _READS and context.get('request')=='.'.join(frame['failure_request'])
  transient=isinstance(failure,protocol.RpcError) and context.get('responseCode')==3 or context.get('httpStatus') in (500,502,503,504) or ('transportKind' in context and 'httpStatus' not in context)
  recoverable=bool(read and transient and not unavailable and not writes and not pending)
  reconciliation=bool(writes or pending or not read and not unavailable)
  policy='account-unavailable' if unavailable else 'continue-independent' if recoverable else 'reconciliation-required' if reconciliation else 'stop'
  if self.continue_after_attention:
   declined=bool(getattr(failure,'_smart_declined',False))
   held=getattr(self.session,'_smart_snapshot',None)
   known=not self.quarantined and (declined or held is None and not writes and not pending or held is not None and getattr(held,'valid',False))
   if getattr(failure,'_smart_quarantined',False):reason='Account values await the final update; task skipped'
   if known and held is not None:
    recoverable=True;policy='skip-task';reconciliation=bool(pending)
   uncertain=bool(not known and (writes or pending or not observed and not unavailable))
  else:uncertain=bool(writes or pending or not observed and not unavailable)
  return dict(activity=label,status='failed',reason=reason,errorType=type(failure).__name__,
              requestPhase=local.get('requestPhase') or ('post-mutation-read' if known_read and (writes or pending) else 'read-only' if known_read else 'mutation-submission' if observed else 'unclassified'),
              recoverable=recoverable,failurePolicy=policy,accountUnavailable=unavailable,
              reconciliationNeeded=reconciliation,spendingUncertain=uncertain,**context,
              **({'rejectedAction':rejected} if rejected else {}))


def scoped(function):
 @functools.wraps(function)
 def wrapped(session,*args,**kwargs):
  if session is None:return function(session,*args,**kwargs)
  if getattr(session,'_smart_task_failure_run',None) is not None:return function(session,*args,**kwargs)
  state=Run(session);session._smart_task_failure_run=state
  previous=vars(session).get('rpc',_MISSING);original=getattr(session,'rpc',None)
  if callable(original):
   def rpc(service,method,*a,**kw):return state.rpc(original,service,method,*a,**kw)
   session.rpc=rpc
  try:return function(session,*args,**kwargs)
  finally:
   if callable(original):
    if previous is _MISSING:del session.rpc
    else:session.rpc=previous
   del session._smart_task_failure_run
 return wrapped


def reporting(failures,error=None):
 unavailable=any(f.get('accountUnavailable') for f in failures)
 reconcile=any(f.get('reconciliationNeeded') for f in failures)
 uncertain=any(f.get('spendingUncertain') for f in failures)
 return dict(stageFailures=list(failures),warnings=[f['activity']+': '+f['reason'] for f in failures],
             completedWithErrors=bool(failures or error),accountUnavailable=unavailable,
             reconciliationNeeded=reconcile,spendingUncertain=uncertain,
             blockedTasks=([dict(activity='Remaining account mutations',status='blocked',reason=error)] if error else []))


def finalize(session,profile,result,callback):
 """Keep already-confirmed work even if the existing final read fails."""
 if result.get('error') or result.get('accountUnavailable') or result.get('reconciliationNeeded'):return profile,result
 state=session._smart_task_failure_run;label='Final account snapshot'
 with state.task('final-account-snapshot') as frame:
  # A finalizer may reconcile receipt-only state from ANY earlier task. A
  # failed read here must not discard their receipts or imply zero spending.
  frame['writes']=0
  try:return callback(),result
  except Exception as failure:
   diagnostic=state.describe(label,failure,frame)
   failures=[*result.get('stageFailures',[]),diagnostic]
   error=result.get('error') if diagnostic['recoverable'] else label+': '+diagnostic['reason']+'; stopped without retrying'
   result=dict(result,error=error,**reporting(failures,error))
   result['details']={**result.get('details',{}),label:dict(diagnostic)}
   result['results']=[*result.get('results',[]),dict(activity=label,status='failed',reason=diagnostic['reason'])]
   from operation_log import emit
   emit(label+': '+diagnostic['reason'],'warning')
   return profile,result


def planning(function):
 """Use normal planning, but never finalize an unavailable/unreconciled task
 with another game read. Return its last confirmed snapshot and diagnostics.
 """
 import account_planning as account_plan
 @functools.wraps(function)
 def wrapped(session,*args,**kwargs):
  if session is None:return function(session,*args,**kwargs)
  depth=getattr(session,'_account_planning_depth',0);before=account_plan.counts(session)
  session._account_planning_depth=depth+1
  try:value=function(session,*args,**kwargs)
  finally:session._account_planning_depth=depth
  if depth:return value
  profile,result=value[:2]
  profile,result=finalize(session,profile,result,lambda:account_plan.finish(session,profile))
  from protocol import native_session
  if native_session(session):result={**result,'accountCalls':account_plan.delta(before,account_plan.counts(session))}
  return (profile,result,*value[2:])
 return wrapped


def registry_planning(function):
 """Keep the failure observer alive through the API's OUTER display boundary.

 Smart's nested planner defers to this boundary. The ordinary registry planner
 would otherwise perform a fresh read after the inner failure guard returned.
 Other actions retain their existing planning behavior.
 """
 import account_planning as account_plan
 ordinary=account_plan.planning(function,session_arg=1)
 @functools.wraps(function)
 def wrapped(action_id,session,*args,**kwargs):
  if action_id not in ('smart.run','quests.complete'):
   return ordinary(action_id,session,*args,**kwargs)
  @scoped
  @planning
  def invoke(owned_session):return function(action_id,owned_session,*args,**kwargs)
  return invoke(session)
 return wrapped
