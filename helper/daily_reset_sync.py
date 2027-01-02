"""Explicit UTC daily-reset alignment using native TimeZoneChange, once only.

Settings HTTP handlers never make game requests. Account actions use the normal
owner worker, verify native clocks/quotas, and retain uncertain writes on disk.
"""
import copy,json,math,os,re,secrets,sys,tempfile,threading,time
from datetime import datetime,timezone
from pathlib import Path
from protocol import decode,first,text,field,account_snapshot,ALLOWED_METHODS,RpcError
from runtime_config import data_directory

ALLOWED_METHODS.update({('ContentRpc','GetMetadata'),('GameRpc','GetGameData'),('PlayerRpc','TimeZoneChange')})
STATE_PATH=data_directory()/'daily-reset-sync-v1.json'
_lock=globals().get('_lock') or threading.RLock()
_account_locks=globals().get('_account_locks',{})
CATALOGUE=json.loads(Path(__file__).with_name('daily-reset-config.json').read_text(encoding='utf8'))
DEFAULTS=dict(enabled=False,targetTime=None,applyToNewAccounts=True)
PUBLIC_FIELDS=('currentTime','targetTime','status','changesRemaining','changesAllowed','cooldownUntil','quotaResetAt','quotaStatusPresent','quotaExpirationMs','quotaExpirationPresent','reason','currentOffsetMinutes','targetOffsetMinutes','nextResetAt','crystalsSpent','changed','reconciliationNeeded','responseCode','restartGameRequired','verifiedAfterRelink','timezone','sideEffects','error')

def target_minutes(value):
 if not isinstance(value,str) or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',value):raise ValueError('Choose a daily reset time in HH:MM UTC')
 hour,minute=map(int,value.split(':'));return hour*60+minute

def _code(value):
 value=str(value or '').replace('-','')
 if not re.fullmatch(r'\d{9}',value):raise ValueError('The native account identity is unavailable')
 return value

def _singular(row,tag,default=None):
 values=row.get(tag,[])
 if not isinstance(values,(list,tuple)) or len(values)>1:raise ValueError('A native reset field is duplicated')
 return values[0] if values else default

def _int(value,minimum,maximum,label):
 if type(value) is not int or not minimum<=value<=maximum:raise ValueError('Native '+label+' is unavailable')
 return value

def _seconds(value,label):
 if type(value) not in (int,float) or not math.isfinite(value) or not 0<value<2**53:raise ValueError('Native '+label+' is unavailable')
 return value/1000 if value>10**12 else value

def zigzag(value):return (value<<1) if value>=0 else -2*value-1
def unzigzag(value):return (value>>1)^-(value&1)

def _validate_settings(value):
 if not isinstance(value,dict) or set(value)!=set(DEFAULTS) or type(value['enabled']) is not bool or type(value['applyToNewAccounts']) is not bool:raise ValueError('Choose valid daily reset settings')
 if value['targetTime'] is not None:target_minutes(value['targetTime'])
 if value['enabled'] and value['targetTime'] is None:raise ValueError('Choose a target UTC time before enabling daily reset alignment')
 return dict(value)

def _load():
 if not STATE_PATH.exists():return dict(schema=1,settings=dict(DEFAULTS),accounts={})
 if STATE_PATH.stat().st_size>262144:raise ValueError('Daily reset preferences are too large; existing data preserved')
 data=json.loads(STATE_PATH.read_text(encoding='utf8'))
 if not isinstance(data,dict) or set(data)!={'schema','settings','accounts'} or data.get('schema')!=1 or not isinstance(data['accounts'],dict) or len(data['accounts'])>100:raise ValueError('Daily reset preferences are invalid; existing data preserved')
 _validate_settings(data['settings'])
 for code,row in data['accounts'].items():
  _code(code)
  if not isinstance(row,dict) or set(row)-{'pending','lastConfirmedAt','lastTargetTime'}:raise ValueError('Daily reset history is invalid; existing data preserved')
  pending=row.get('pending')
  required={'allyCode','beforeOffset','targetOffset','targetTime','beforeChanges','quotaResetAt','crystalsBefore','sentAt','clockBase'}
  if pending is not None and (not isinstance(pending,dict) or not required<=set(pending) or set(pending)-required-{'acknowledged','awaitingRelink'}):raise ValueError('Daily reset pending proof is invalid; no request was sent')
  if pending:
   if _code(pending['allyCode'])!=code:raise ValueError('Daily reset pending account mismatch')
   target_minutes(pending['targetTime'])
   for key,lo,hi in [('beforeOffset',-1440,1440),('targetOffset',-1440,1440),('beforeChanges',1,100),('crystalsBefore',0,10**12),('clockBase',0,1439)]:_int(pending[key],lo,hi,key)
   if pending['quotaResetAt'] is not None:_seconds(pending['quotaResetAt'],'quota reset')
   _seconds(pending['sentAt'],'request clock')
   if any(type(pending[key]) is not bool for key in ('acknowledged','awaitingRelink') if key in pending):raise ValueError('Daily reset pending acknowledgement is invalid')
   if pending.get('awaitingRelink') and pending.get('acknowledged') is not True:raise ValueError('Daily reset relink state has no acknowledged request')
 return data

def _write(data):
 STATE_PATH.parent.mkdir(parents=True,exist_ok=True)
 handle,name=tempfile.mkstemp(prefix='daily-reset-',suffix='.tmp',dir=STATE_PATH.parent)
 try:
  with os.fdopen(handle,'w',encoding='utf8') as out:
   json.dump(data,out,separators=(',',':'));out.flush();os.fsync(out.fileno())
  os.replace(name,STATE_PATH)
 finally:Path(name).unlink(missing_ok=True)

def settings():
 with _lock:return dict(_load()['settings'])

def save_settings(value):
 value=_validate_settings(value)
 with _lock:
  data=_load();data['settings']=value;_write(data)
 return dict(value)

def _record(code,**values):
 with _lock:
  data=_load();row=data['accounts'].setdefault(code,{})
  for key,value in values.items():
   if value is None:row.pop(key,None)
   else:row[key]=copy.deepcopy(value)
  _write(data)

def _stored(code):
 with _lock:return copy.deepcopy(_load()['accounts'].get(code,{}))

def _config(raw):
 if not isinstance(raw,dict) or set(raw)-{1,2,3,4,5,6}:raise ValueError('Current native time settings configuration is unsupported')
 allowed=_int(_singular(raw,1),1,100,'time change allowance')
 maximum=_int(_singular(raw,4),1,48,'exclusive time shift limit')
 cooldown=_singular(raw,6)
 if not isinstance(cooldown,bytes) or not re.fullmatch(rb'[A-Za-z0-9_.:-]{1,160}',cooldown):raise ValueError('Native time change cooldown is unavailable')
 offsets=[]
 for item in raw.get(5,[]):
  row=decode(item)
  if set(row)-{1,2}:raise ValueError('Unsupported native time zone definition')
  value=unzigzag(_int(_singular(row,1,0),0,2880,'time zone offset'))
  if value in offsets or not -1440<=value<=1440:raise ValueError('Native time zone choices are ambiguous')
  if _singular(row,2,0) not in (0,1):raise ValueError('Invalid native primary time zone flag')
  offsets.append(value)
 if not 1<=len(offsets)<=200:raise ValueError('Native time zone choices are unavailable')
 return dict(allowedChanges=allowed,maxShiftHoursExclusive=maximum,cooldownId=cooldown.decode(),offsets=offsets)

def runtime_config(session):
 """Pin official retained config to current metadata, or read exact config bit."""
 cached=getattr(session,'_daily_reset_config',None)
 if cached and 0<=time.monotonic()-cached['loadedAt']<3600:return cached['config']
 specs=field(2,'StandaloneWindows64')+field(13,'0.41.1')+field(14,'0.41.2125546')+field(15,'ROW')
 metadata=session.rpc('ContentRpc','GetMetadata',field(1,specs)+field(2,1));version=text(metadata,10)
 if not re.fullmatch(r'\d+\.\d+\.\d+:[A-Za-z0-9_-]{16,80}',version):raise ValueError('Current native data version is unavailable')
 if version==CATALOGUE['version']:
  config={key:copy.deepcopy(CATALOGUE[key]) for key in ('allowedChanges','maxShiftHoursExclusive','cooldownId','offsets')}
 else:
  data=session.rpc('GameRpc','GetGameData',field(1,version)+field(2,'StandaloneWindows64')+field(5,131072))
  raw=_singular(data,51)
  if not isinstance(raw,bytes):raise ValueError('Current native time settings configuration is unavailable')
  config=_config(decode(raw))
 session._daily_reset_config=dict(config=config,loadedAt=time.monotonic(),version=version)
 return config

def _clock(initial,profile):
 if not isinstance(initial,dict):raise ValueError('Fresh native account data is unavailable')
 player=decode(_singular(initial,2,b''));code=_code(_singular(player,19))
 if code!=_code(profile.get('allyCode')):raise ValueError('The native account identity did not match')
 # Proto default zero is normally omitted from a UTC account's Player record.
 raw=_singular(player,23,0)
 offset=unzigzag(_int(raw,0,2880,'signed account time offset'))
 if not -1440<=offset<=1440:raise ValueError('Native account time offset is outside supported bounds')
 now=_seconds(profile.get('serverTime'),'server clock')
 reset=_seconds(_singular(initial,22),'daily reset')
 if not now<reset<=now+172800 or reset%60:raise ValueError('The current native daily reset clock is unavailable')
 minute=int(reset//60)%1440
 return dict(allyCode=code,offset=offset,now=now,reset=reset,minute=minute,base=(minute+offset)%1440,currentTime=f'{minute//60:02d}:{minute%60:02d}')

def _wallet(initial):
 inventory=decode(_singular(initial,5,b''));coins=[]
 for raw in inventory.get(9,[]):
  row=decode(raw)
  if _singular(row,1,1)==2:coins.append(_int(_singular(row,2,0),0,10**12,'crystal balance')+_int(_singular(row,3,0),0,10**12,'bonus crystal balance'))
 if len(coins)!=1:raise ValueError('The native crystal balance is unavailable')
 return coins[0]

def _quota(initial,clock,config):
 raw=_singular(initial,60)
 if not isinstance(raw,bytes):raise ValueError('Native time change quota is unavailable')
 state=decode(raw)
 if set(state)-{1,2}:raise ValueError('Native time change quota has unsupported fields')
 remaining=_int(_singular(state,1,0),0,config['allowedChanges'],'remaining time changes')
 # StatusExpirationMs is explicitly milliseconds, unlike other native clocks.
 raw_expiry=_singular(state,2)
 expiry=_int(raw_expiry,0,2**53-1,'time change quota expiration')/1000 if raw_expiry is not None else None
 cooldown=[]
 for raw in initial.get(31,[]):
  row=decode(raw)
  if text(row,1)==config['cooldownId']:cooldown.append(_seconds(_singular(row,2),'time change cooldown'))
 if len(cooldown)>1:raise ValueError('The native time change cooldown is ambiguous')
 return dict(changesRemaining=remaining,changesAllowed=config['allowedChanges'],quotaStatusPresent=True,quotaExpirationMs=raw_expiry,quotaExpirationPresent=raw_expiry is not None,
   quotaResetAt=expiry if expiry else None,cooldownUntil=cooldown[0] if cooldown and cooldown[0]>clock['now'] else None)

def quote(initial,profile,targetTime,config=None):
 """Pure native admission. Same clock skips before quotas or config checks."""
 target=target_minutes(targetTime)
 result=dict(currentTime=None,targetTime=targetTime,status='blocked',reason=None,crystalsSpent=0,changed=False,reconciliationNeeded=False,timezone='UTC',
   sideEffects=['Daily Activities reset','Squad and Fleet Arena reward times','Free energy reward times'])
 try:
  clock=_clock(initial,profile);result.update(currentTime=clock['currentTime'],currentOffsetMinutes=clock['offset'],nextResetAt=clock['reset'])
  if clock['minute']==target:return dict(result,status='already-correct',reason='This account already resets at the target UTC time')
  if config is None:raise ValueError('Current native time settings configuration is unavailable')
  if clock['offset'] not in config['offsets']:raise ValueError('The current native account offset is not in the verified time zone list')
  candidates=[offset for offset in config['offsets'] if (clock['base']-offset)%1440==target and abs(offset-clock['offset'])<config['maxShiftHoursExclusive']*60]
  if not candidates:raise ValueError('This target time is not an eligible native time zone choice within the shift limit')
  target_offset=min(candidates,key=lambda value:(abs(value-clock['offset']),value));result['targetOffsetMinutes']=target_offset
  result.update(_quota(initial,clock,config))
  # The native TimeSettingsRenderData.Factory.Get admits an unstarted period
  # (omitted/default-zero StatusExpirationMs) when ChangesRemaining is positive.
  # Never manufacture the client-side renewal count when the saved count is 0.
  if result['quotaResetAt'] is not None and result['quotaResetAt']<=clock['now']:raise ValueError('The native time change quota has expired; refresh before applying')
  _wallet(initial)
  if not result['changesRemaining']:raise ValueError('No native time changes remain in this account’s current quota period')
  if result['cooldownUntil']:raise ValueError('This account’s native time change cooldown is still active')
  result.update(status='change-ready',reason='One native time change will be used; no currency purchase is requested')
 except (ValueError,TypeError,KeyError,IndexError,OverflowError) as failure:result['reason']=str(failure) or 'Native time settings could not be verified'
 return result

def _fresh(session):
 if getattr(session,'_smart_snapshot',None) is not None:raise ValueError('Apply time settings after the current Smart run has finished')
 session._account_read_cache=None;session._account_enriched_cache=None
 return account_snapshot(session)

def _proof(initial,profile,pending,config):
 try:
  clock=_clock(initial,profile);quota=_quota(initial,clock,config)
  expiry=quota['quotaResetAt'];before_expiry=pending['quotaResetAt']
  period_matches=(expiry==before_expiry and expiry is not None and expiry>clock['now']) if before_expiry is not None else (expiry is None or expiry>clock['now'])
  return (period_matches and clock['allyCode']==pending['allyCode'] and clock['offset']==pending['targetOffset']
    and clock['currentTime']==pending['targetTime'] and clock['base']==pending['clockBase']
    and quota['changesRemaining']==pending['beforeChanges']-1
    and clock['now']>=pending['sentAt'] and _wallet(initial)>=pending['crystalsBefore'])
 except (ValueError,TypeError,KeyError,IndexError,OverflowError):return False

def _options(payload):
 if not isinstance(payload,dict) or set(payload)!={'targetTime'}:raise ValueError('Choose one target daily reset time')
 target_minutes(payload['targetTime']);return payload['targetTime']

def _pending_result(pending,*,auth_inactive=False,accepted=False,response_code=None):
 """Expose verification state, never the private pre-request wallet/proof."""
 awaiting=auth_inactive or pending.get('awaitingRelink') is True
 accepted=accepted or pending.get('acknowledged') is True
 reason=('The game server accepted the time change. Reopen the official game and use Link running game, then Preview to verify it; no change will be resent.'
   if accepted and awaiting else 'The earlier time change is unconfirmed. Reopen the official game and use Link running game, then Preview to verify it; no change will be resent.')
 result=dict(targetTime=pending['targetTime'],currentTime=None,changesRemaining=None,status='awaiting-relink' if awaiting else 'verification-required',
   reason=reason,restartGameRequired=True,reconciliationNeeded=True,changed=False,crystalsSpent=0,timezone='UTC',running=False,error=None)
 if response_code is not None:result['responseCode']=response_code
 return result

def _verify_pending_held(session,profile,code,pending,config=None):
 """Read-only game verification; the only write is clearing proven local proof."""
 if config is None:
  try:config=runtime_config(session)
  except RpcError as failure:
   return _pending_result(pending,auth_inactive=failure.code in (4,5),response_code=failure.code)
  except Exception:return _pending_result(pending)
 if not _proof(session._initial,profile,pending,config):
  return dict(_pending_result(pending),status='blocked',reason='The linked account has not confirmed the exact earlier offset, reset, quota and crystal proof; no time change was resent')
 _record(code,pending=None,lastConfirmedAt=profile['serverTime'],lastTargetTime=pending['targetTime'])
 verified=quote(session._initial,profile,pending['targetTime'],config)
 verified.update(_quota(session._initial,_clock(session._initial,profile),config))
 return dict(verified,status='already-correct',verifiedAfterRelink=True,
   reason='The earlier time change is verified from fresh linked account data; no time change was resent',running=False,error=None,readOnly=True)

def verify_on_connect(session,profile):
 """Settle an existing request before any tutorial or new-account mutation."""
 if getattr(session,'_smart_snapshot',None) is not None:return profile
 try:code=_code(profile.get('allyCode'))
 except ValueError:return profile
 try:
  pending=_stored(code).get('pending')
  if not pending:return profile
  with _lock:owner_lock=_account_locks.setdefault(code,threading.Lock())
  with owner_lock:
   pending=_stored(code).get('pending')
   if not pending:return profile
   result=_verify_pending_held(session,profile,code,pending)
  profile['dailyResetAlignment']={key:result[key] for key in PUBLIC_FIELDS if key in result}
 except (OSError,ValueError,RpcError):
  profile['dailyResetAlignment']=dict(status='verification-required',reason='The earlier time change could not be verified; Preview after linking the official game',reconciliationNeeded=True,changed=False)
 return profile

def preview(session,payload,progress):
 target=_options(payload);profile=_fresh(session)
 code=_code(profile.get('allyCode'))
 with _lock:owner_lock=_account_locks.setdefault(code,threading.Lock())
 with owner_lock:
  pending=_stored(code).get('pending')
  if pending:
   verified=_verify_pending_held(session,profile,code,pending)
   if verified.get('reconciliationNeeded'):return profile,dict(verified,readOnly=True)
   if target==pending['targetTime']:return profile,verified
   result=quote(session._initial,profile,target,runtime_config(session))
   return profile,dict(result,verifiedAfterRelink=True,running=False,error=None,readOnly=True)
 result=quote(session._initial,profile,target)
 if result['status']!='already-correct':
  try:config=runtime_config(session)
  except Exception:config=None
  result=quote(session._initial,profile,target,config)
 return profile,dict(result,running=False,error=None,readOnly=True)

def sync(session,payload,progress):
 target=_options(payload);policy=settings()
 if not policy['enabled'] or policy['targetTime']!=target:raise ValueError('Save and enable this exact UTC target before applying it to accounts')
 profile=_fresh(session);code=_code(profile.get('allyCode'))
 with _lock:owner_lock=_account_locks.setdefault(code,threading.Lock())
 with owner_lock:
  # Another owner may have completed this account while this action waited.
  profile=_fresh(session)
  result=quote(session._initial,profile,target);pending=_stored(code).get('pending');config=None
  if result['status']=='already-correct' and not pending:return profile,dict(result,running=False,error=None)
  try:config=runtime_config(session)
  except Exception:pass
  result=quote(session._initial,profile,target,config)
  if pending:
   # An invocation that began with pending proof is verification-only, even
   # if the saved global target changed while the original request was held.
   return profile,_verify_pending_held(session,profile,code,pending,config)
  if result['status']!='change-ready':return profile,dict(result,running=False,error=None)
  # Recheck the persisted policy immediately before the irreversible request.
  if settings()!=policy:return profile,dict(result,status='blocked',reason='Daily reset settings changed; preview the new target first',running=False,error=None)
  clock=_clock(session._initial,profile)
  pending=dict(allyCode=code,beforeOffset=clock['offset'],targetOffset=result['targetOffsetMinutes'],targetTime=target,
   beforeChanges=result['changesRemaining'],quotaResetAt=result['quotaResetAt'],crystalsBefore=_wallet(session._initial),sentAt=clock['now'],clockBase=clock['base'])
  _record(code,pending=pending)
  try:
   session.rpc('PlayerRpc','TimeZoneChange',field(1,zigzag(pending['targetOffset'])))
  except RpcError as failure:
   _record(code,pending=None)
   return profile,dict(result,status='blocked',reason='The game server declined this time change; no retry was sent',responseCode=failure.code,running=False,error=None)
  except Exception:
   # The request may have reached the server. Keep durable proof, even across
   # cancellation or process restart; the next invocation may only verify it.
   return profile,dict(result,status='blocked',reason='The time change response was not confirmed; no repeat request will be sent',reconciliationNeeded=True,running=False,error=None)
  pending=dict(pending,acknowledged=True);_record(code,pending=pending)
  try:profile=_fresh(session)
  except RpcError as failure:
   if failure.code in (4,5):
    pending=dict(pending,awaitingRelink=True);_record(code,pending=pending)
    return profile,_pending_result(pending,auth_inactive=True,accepted=True,response_code=failure.code)
   return profile,_pending_result(pending,response_code=failure.code)
  except Exception:return profile,_pending_result(pending)
  if not _proof(session._initial,profile,pending,config):return profile,dict(result,status='blocked',reason='Native offset, reset, quota or crystal verification did not match; no repeat request will be sent',reconciliationNeeded=True,running=False,error=None)
  _record(code,pending=None,lastConfirmedAt=profile['serverTime'],lastTargetTime=target)
  after=quote(session._initial,profile,target,config)
  return profile,dict(after,status='changed',changed=True,reason='Daily reset time changed and verified against fresh native account data',restartGameRequired=True,running=False,error=None)

def on_connect(session,profile,newly_linked=False):
 """Existing pending work is verify-only; new accounts inherit explicit policy."""
 if getattr(session,'_smart_snapshot',None) is not None:return profile
 alignment=profile.get('dailyResetAlignment') or {}
 if alignment.get('verifiedAfterRelink') or alignment.get('reconciliationNeeded'):return profile
 try:
  code=_code(profile.get('allyCode'))
  if _stored(code).get('pending'):return verify_on_connect(session,profile)
  if newly_linked is not True:return profile
  policy=settings()
  if not policy['enabled'] or not policy['applyToNewAccounts']:return profile
  tutorial_context={key:copy.deepcopy(profile[key]) for key in ('tutorialCompletion','tutorials','sessionWarning') if key in profile}
  profile,result=sync(session,{'targetTime':policy['targetTime']},lambda value:None)
  for key,value in tutorial_context.items():profile.setdefault(key,value)
  profile['dailyResetAlignment']={key:result[key] for key in PUBLIC_FIELDS if key in result}
 except (OSError,ValueError,RpcError):profile['dailyResetAlignment']=dict(status='blocked',reason='Automatic daily reset alignment could not be verified; preview this account before applying')
 return profile

def _public(server):
 with _lock:stored=_load();policy=dict(stored['settings']);pending={code:row['pending'] for code,row in stored['accounts'].items() if row.get('pending')}
 with server.lock:
  batch=server.state.get('multiRun') or {};path=batch.get('path','')
  job=None
  if isinstance(path,str) and path.startswith('/api/action/dailyReset.'):
   rows=[]
   for row in batch.get('accounts',[]):
    result=row.get('result') or {}
    code=str(row.get('allyCode',''));error=row.get('error');safe={key:copy.deepcopy(result[key]) for key in PUBLIC_FIELDS if key in result}
    auth_error=isinstance(error,str) and any(part in error.lower() for part in ('saved game session is inactive','no valid saved session','response code 4','response code 5','session expired','session authentication'))
    legacy_refresh=safe.get('status')=='blocked' and safe.get('reason')=='Refresh could not verify the time change; no repeat request will be sent'
    if code in pending and (auth_error or not safe.get('status') or legacy_refresh or safe.get('status') in ('awaiting-relink','verification-required')):
     safe=_pending_result(pending[code],auth_inactive=auth_error or safe.get('status')=='awaiting-relink')
     if error and not auth_error:safe['error']=str(error)[:400]
    elif error and not safe.get('error'):
     safe.update(status=safe.get('status','blocked'),targetTime=safe.get('targetTime',policy['targetTime']),error=str(error)[:400],reason=str(error)[:400])
    rows.append(dict(allyCode=code,name=str(row.get('name','')),result=safe))
   job=dict(path=path,running=bool(batch.get('running')),error=batch.get('error'),accounts=rows)
  busy=bool(server.state.get('busy'))
 accounts=[dict(allyCode=str(row.get('allyCode','')),name=str(row.get('name',''))) for row in server.saved_accounts()]
 names={row['allyCode']:row['name'] for row in accounts}
 pending_rows=[dict(allyCode=code,name=names.get(code,'Saved account'),result=_pending_result(proof)) for code,proof in sorted(pending.items())]
 return dict(settings=policy,accounts=accounts,job=job,busy=busy,pendingAccounts=pending_rows)

def install():
 server=sys.modules.get('__main__')
 if getattr(server,'PORT',None)!=__import__('runtime_config').port() or not hasattr(server,'Handler'):return
 handler=server.Handler
 from get_route_chain import contains
 has_get=contains(handler,__name__,'install.<locals>.do_GET')
 has_post=contains(handler,__name__,'install.<locals>.do_POST',method='do_POST')
 if has_get and has_post:return
 original_get,original_post=handler.do_GET,handler.do_POST
 def do_GET(self):
  if self.path!='/api/daily-reset/settings':return original_get(self)
  if not self.allowed():return self.reply({'error':'Local access required'},403)
  try:value=_public(server)
  except (OSError,ValueError,TypeError):return self.reply({'error':'Daily reset preferences could not be read; existing data preserved'},500)
  return self.reply(value)
 def do_POST(self):
  if self.path!='/api/daily-reset/settings':return original_post(self)
  from web_origin import trusted
  if not __import__('runtime_config').automation_allowed():return self.reply({'error':'Private service is read-only until the account handoff is complete.'},423)
  if not self.allowed() or not trusted(self.headers.get('Origin')) or not secrets.compare_digest(self.headers.get('X-Companion-Nonce',''),server.NONCE):return self.reply({'error':'Trusted origin and local nonce required'},403)
  try:
   length=int(self.headers.get('Content-Length','0'))
   if not 0<length<=2048:raise ValueError('Invalid daily reset settings size')
   value=json.loads(self.rfile.read(length));save_settings(value)
  except (ValueError,TypeError):return self.reply({'error':'Choose valid daily reset settings with an explicit UTC target'},400)
  except OSError:return self.reply({'error':'Daily reset settings could not be saved; no game change was sent'},500)
  return self.reply(dict(_public(server),saved=True))
 do_GET._daily_reset_sync_handler=True;do_POST._daily_reset_sync_handler=True
 do_GET.__wrapped__=original_get;do_POST.__wrapped__=original_post
 if not has_get:handler.do_GET=do_GET
 if not has_post:handler.do_POST=do_POST
 handler._daily_reset_sync_installed=True
