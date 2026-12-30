"""Native onboarding skip and FTUE dismissal with saved-account verification.

0.41.1 Protos.SkipTutorialRequest/Response have no payload fields.
IPlayerRpc owns SkipTutorial and DismissContextualMessage; the latter's
request contains Id. ContextualMessageGroup.IsFtue is tag 8, distinct from
ordinary offers, announcements and reward messages.
"""
import hashlib,json,os,re,tempfile,threading,time
from pathlib import Path
from protocol import decode,first,text,field,account_snapshot,finish_snapshot,ALLOWED_METHODS,RpcError
from runtime_config import data_directory
from free_rewards import active
from operation_log import emit

ALLOWED_METHODS.update({('PlayerRpc','SkipTutorial'),('PlayerRpc','DismissContextualMessage')})
STATE_PATH=data_directory()/'tutorial-auto-complete-v1.json'
_LOCK=globals().get('_LOCK') or threading.RLock()


def _read():
 if not STATE_PATH.exists():return dict(schema=1,accounts={},newAccountsAutomatic=False)
 if STATE_PATH.stat().st_size>131072:raise ValueError('Tutorial preferences are too large; existing data preserved')
 data=json.loads(STATE_PATH.read_text(encoding='utf8'))
 if (not isinstance(data,dict) or type(data.get('schema')) is not int or data.get('schema')!=1 or not isinstance(data.get('accounts'),dict)
     or type(data.get('newAccountsAutomatic',False)) is not bool
     or len(data['accounts'])>100 or any(not re.fullmatch(r'\d{9}',key) or not isinstance(row,dict)
     or type(row.get('autoComplete',False)) is not bool for key,row in data['accounts'].items())):
  raise ValueError('Tutorial preferences are invalid; existing data preserved')
 for row in data['accounts'].values():
  pending=row.get('pending')
  if (set(row)-{'autoComplete','pending','paused','pauseReason'}
      or pending is not None and (not isinstance(pending,str) or len(pending)>308 or not (pending=='skip' or pending.startswith('dismiss:') and len(pending)>8))
      or 'paused' in row and (not isinstance(row['paused'],str) or not re.fullmatch('[a-f0-9]{64}',row['paused']))
      or 'pauseReason' in row and (not isinstance(row['pauseReason'],str) or len(row['pauseReason'])>400)):
   raise ValueError('Tutorial preferences are invalid; existing data preserved')
 return data


def _write(data):
 STATE_PATH.parent.mkdir(parents=True,exist_ok=True)
 handle,name=tempfile.mkstemp(prefix='tutorials-',suffix='.tmp',dir=STATE_PATH.parent)
 try:
  with os.fdopen(handle,'w',encoding='utf8') as target:json.dump(data,target,separators=(',',':'))
  os.replace(name,STATE_PATH)
 finally:Path(name).unlink(missing_ok=True)


def _record(code,**changes):
 with _LOCK:
  data=_read();row=data['accounts'].setdefault(code,{});row.update(changes)
  for key in [k for k,v in row.items() if v is None]:del row[key]
  _write(data);return dict(row)


def _stored(code):
 with _LOCK:return dict(_read()['accounts'].get(code,{}))


def enabled(code):
 try:return _stored(str(code)).get('autoComplete',False)
 except (OSError,ValueError,TypeError):return False


def new_accounts_enabled():
 try:
  with _LOCK:return _read().get('newAccountsAutomatic',False)
 except (OSError,ValueError,TypeError):return False


def set_new_account_default(value):
 if type(value) is not bool:raise ValueError('Choose a valid new-account tutorial default')
 with _LOCK:
  data=_read();data['newAccountsAutomatic']=value;_write(data)
 return value


def overview(initial,profile):
 player=decode(first(initial,2,b''));code=str(first(player,19,''));flag=first(player,1,0)
 if (not re.fullmatch(r'\d{9}',code) or code!=str(profile.get('allyCode','')).replace('-','')
     or type(flag) is not int or flag not in (0,1)):
  raise ValueError('Tutorial account identity or onboarding flag is unavailable')
 groups=[]
 for raw in initial.get(17,[]):
  group=decode(raw);identity=text(group,1)
  if (not identity or len(identity)>300 or first(group,8,0)!=1
      or not active(first(group,6),first(group,7),profile['serverTime'])):continue
  groups.append(dict(id=identity,canDismissWhileHidden=bool(first(group,5))))
 return dict(allyCode=code,automatic=enabled(code),newAccountsAutomatic=new_accounts_enabled(),characterOnboardingComplete=bool(flag),
             starterRosterPresent=bool(profile.get('roster')),level=profile.get('level'),
             messages=groups,remainingMessages=len(groups))


def _signature(state):
 return hashlib.sha256(json.dumps([state['allyCode'],state['characterOnboardingComplete'],state['starterRosterPresent'],
    state['level'],sorted(row['id'] for row in state['messages'])],separators=(',',':')).encode()).hexdigest()


def _fresh(session):
 session._account_read_cache=None;session._account_enriched_cache=None
 return account_snapshot(session)


def scan(session,payload,progress):
 if payload:raise ValueError('Tutorial inspection has no options')
 profile=account_snapshot(session)
 return profile,dict(tutorials=overview(session._initial,profile),results=[],readOnly=True,running=False,error=None)


def configure(session,payload,progress):
 if set(payload)!={'enabled'} or type(payload['enabled']) is not bool:raise ValueError('Choose a valid automatic tutorial setting')
 profile=account_snapshot(session);code=overview(session._initial,profile)['allyCode']
 _record(code,autoComplete=payload['enabled'])
 return profile,dict(tutorials=overview(session._initial,profile),results=[],running=False,error=None)


def configure_defaults(session,payload,progress):
 if set(payload)!={'newAccountsAutomatic'}:raise ValueError('Choose a new-account tutorial default')
 set_new_account_default(payload['newAccountsAutomatic'])
 profile=account_snapshot(session)
 return profile,dict(newAccountsAutomatic=new_accounts_enabled(),results=[],running=False,error=None)


def run(session,payload,progress):
 if set(payload)-{'autoComplete','maxMessages'}:raise ValueError('Unknown tutorial option')
 maximum=payload.get('maxMessages',30)
 if type(maximum) is not int or not 0<=maximum<=100:raise ValueError('Choose 0–100 tutorial messages')
 if 'autoComplete' in payload and type(payload['autoComplete']) is not bool:raise ValueError('Choose a valid automatic tutorial setting')
 if getattr(session,'_smart_snapshot',None) is not None:raise RuntimeError('Complete onboarding before starting the Smart snapshot scope')
 profile=account_snapshot(session);state=overview(session._initial,profile);code=state['allyCode']
 record=_record(code,autoComplete=payload['autoComplete']) if 'autoComplete' in payload else _stored(code)
 results=[];error=None;spent=0;requests=0;dismissed=0
 def summary():return dict(results=results,tutorials=state,error=error,crystalsSpent=spent,requests=requests,running=False)
 def operation_done(operation):
  return state['characterOnboardingComplete'] if operation=='skip' else operation[8:] not in {r['id'] for r in state['messages']}
 pending=record.get('pending')
 if pending:
  profile=_fresh(session);state=overview(session._initial,profile)
  if not operation_done(pending):
   return profile,dict(summary(),error='An earlier tutorial request is unconfirmed; no retry was sent')
  record=_record(code,pending=None,paused=None)
 if record.get('paused')==_signature(state):
  return profile,dict(summary(),results=[dict(activity='Tutorials',status='blocked',reason=record.get('pauseReason','Unchanged tutorial request is paused'))])
 for _ in range(maximum+1):
  import job_control
  job_control.checkpoint()
  if not state['characterOnboardingComplete']:
   operation,method,request='skip','SkipTutorial',b''
  elif not state['starterRosterPresent']:
   error='The onboarding flag is complete but the starter roster is still missing; no additional skip was sent';break
  elif dismissed>=maximum or not state['messages']:break
  else:
   operation='dismiss:'+state['messages'][0]['id'];method='DismissContextualMessage';request=field(1,state['messages'][0]['id'])
  before=state;before_crystals=next((c['quantity'] for c in profile.get('currencies',[]) if c.get('type')==2),0)
  _record(code,pending=operation)
  emit('Tutorials: '+('requesting the native onboarding skip' if operation=='skip' else 'dismissing a native tutorial message'))
  progress(dict(summary(),running=True,current='Completing native tutorials'))
  requests+=1
  if operation.startswith('dismiss:'):dismissed+=1
  try:
   session.rpc('PlayerRpc',method,request)
   profile=_fresh(session);state=overview(session._initial,profile)
   if state['allyCode']!=code:raise RuntimeError('Tutorial response belongs to another account')
   after_crystals=next((c['quantity'] for c in profile.get('currencies',[]) if c.get('type')==2),0)
   spent+=max(0,before_crystals-after_crystals)
   if spent:raise RuntimeError('Tutorial request unexpectedly reduced crystals; stopped')
   confirmed=operation_done(operation)
   if not confirmed:
    reason='The saved tutorial state did not advance; identical requests are paused'
    _record(code,pending=None,paused=_signature(state),pauseReason=reason)
    results.append(dict(activity='Tutorial skip' if operation=='skip' else 'Tutorial message',status='no progress',reason=reason))
    error=reason;break
   _record(code,pending=None,paused=None,pauseReason=None)
   results.append(dict(activity='Tutorial skip' if operation=='skip' else 'Tutorial message',status='verified',
                       confirmation='fresh saved account state',messageId=operation[8:] if operation.startswith('dismiss:') else None))
   emit('Tutorials: saved '+('onboarding completion verified' if operation=='skip' else 'message dismissal verified'),'success')
  except RpcError as failure:
   reason=f'The game declined {method} (code {failure.code}); unchanged requests are paused'
   _record(code,pending=None,paused=_signature(before),pauseReason=reason)
   results.append(dict(activity='Tutorials',status='server-declined',reason=reason));error=reason;break
  except Exception as failure:
   error=f'Tutorial request could not be confirmed ({type(failure).__name__}); no retry was sent'
   results.append(dict(activity='Tutorials',status='unverified',reason=error));break
 if state['characterOnboardingComplete'] and not state['starterRosterPresent']:
  error=error or 'The onboarding flag is complete but the starter roster is still missing; no additional skip was sent'
 state=dict(state,automatic=enabled(code))
 return finish_snapshot(session,profile),summary()


def before_action(session):
 """Opted-in account only; run outside the action's Smart snapshot owner."""
 initial=getattr(session,'_initial',None)
 if not isinstance(initial,dict):return None
 code=str(first(decode(first(initial,2,b'')),19,''))
 if not enabled(code):
  if not new_accounts_enabled() or 'autoComplete' in _stored(code):return None
  player=decode(first(initial,2,b''))
  if not re.fullmatch(r'\d{9}',code) or first(player,1,0)!=0 or not 1<=first(player,3,0)<=5:return None
  _record(code,autoComplete=True)
 from protocol import profile_from_initial
 profile=profile_from_initial(session,initial);state=overview(initial,profile)
 if state['characterOnboardingComplete'] and not state['messages'] and state['starterRosterPresent']:return None
 profile,result=run(session,{},lambda _:None)
 if not result['tutorials']['characterOnboardingComplete'] or not result['tutorials']['starterRosterPresent']:
  result['error']=result.get('error') or 'Tutorial onboarding is still incomplete; account jobs are paused until it is resolved'
 seed=getattr(session,'_smart_start_snapshot',None)
 if seed is not None:
  import copy
  session._smart_start_snapshot=(profile,copy.deepcopy(session._initial),time.monotonic(),seed[3])
 return profile,result


def after_action(session,result):
 """Clear FTUE prompts unlocked during a successful job, outside Smart's owner."""
 if result.get('error') or result.get('completedWithErrors') or result.get('reconciliationNeeded'):return None
 initial=getattr(session,'_initial',None)
 if not isinstance(initial,dict) or getattr(session,'_smart_snapshot',None) is not None:return None
 code=str(first(decode(first(initial,2,b'')),19,''))
 if not enabled(code):return None
 from protocol import profile_from_initial
 state=overview(initial,profile_from_initial(session,initial))
 if not state['messages']:return None
 return before_action(session)


def on_connect(session,profile,*,newly_linked=False):
 """New native links bootstrap immediately; saved fresh accounts get a fallback."""
 if not isinstance(getattr(session,'_initial',None),dict):return profile
 try:state=overview(session._initial,profile)
 except ValueError:return profile
 code=state['allyCode'];record=_stored(code)
 fresh=not state['characterOnboardingComplete'] and 1<=state.get('level',0)<=5
 if new_accounts_enabled() and 'autoComplete' not in record and (newly_linked or fresh):
  record=_record(code,autoComplete=True)
 if not record.get('autoComplete') or not (newly_linked or fresh):return profile
 if state['characterOnboardingComplete'] and not state['messages'] and state['starterRosterPresent']:return profile
 profile,result=run(session,{},lambda _:None)
 profile['tutorialCompletion']=result;profile['tutorials']=result['tutorials']
 if result.get('error'):profile['sessionWarning']='Connected, but automatic tutorial completion needs attention: '+result['error']
 return profile
