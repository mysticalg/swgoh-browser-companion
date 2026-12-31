"""Typed, sent-once manual guild commands owned by the existing account worker.

Only guild inspection may run inside a Smart planning boundary. Administration
waits until the Smart snapshot scope has ended, retaining all native checks.
"""
import copy,json,os,re,time,uuid
from types import SimpleNamespace
import runtime_config
from protocol import decode,first,text

FIELDS={'promote':{'playerId'},'demote':{'playerId'},'remove':{'playerId'},'transfer':{'playerId'},
 'accept':{'playerId'},'reject':{'playerId'},'revoke':{'playerId'},'invite':{'allyCode'},
 'settings':{'settings'},'enrollment':{'enrollmentStatus'},
 'raid.schedule':{'configKey','enabled','immediate','scheduledUtcOffsetSeconds'},
 'raid.launch':{'configKey'},'raid.cancel':{'raidId','instanceId'}}

def validate(code,kind,payload):
 if not re.fullmatch(r'\d{9}',str(code)):raise ValueError('Choose one saved account.')
 if kind=='guild.view':
  if payload:raise ValueError('Guild inspection does not accept options.')
  return
 action=payload.get('action');fields=FIELDS.get(action) if isinstance(action,str) else None
 if fields is None or set(payload)!=fields|{'action','guildId','actorCode'}:raise ValueError('Choose a supported guild action and its required fields.')
 if payload.get('actorCode')!=str(code) or not isinstance(payload.get('guildId'),str) or not payload['guildId']:raise ValueError('Load the selected account’s guild before changing it.')
 # Full current authority, target and settings checks are repeated natively at
 # execution. Bound the queued public intent before accepting it.
 if len(json.dumps(payload))>3000:raise ValueError('The guild command is too large.')
 for key in fields-{'settings','enabled','immediate','scheduledUtcOffsetSeconds','enrollmentStatus'}:
  if not isinstance(payload[key],str) or not payload[key] or len(payload[key])>200:raise ValueError('Choose valid guild command options.')

def _path(code):return runtime_config.data_directory()/'guild-live-commands'/f'{code}.json'

def journal(code):
 path=_path(code)
 try:
  result=json.loads(path.read_text(encoding='utf8'))
  if result.get('schema')!=1 or result.get('allyCode')!=str(code):raise ValueError('Invalid guild journal')
  return result
 except FileNotFoundError:return None
 except (OSError,ValueError,AttributeError):
  # An unreadable record is not evidence that the previous write was safe.
  return dict(schema=1,allyCode=str(code),status='uncertain',unreadable=True)

def _save(code,value):
 path=_path(code);path.parent.mkdir(parents=True,exist_ok=True)
 temp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
 with temp.open('w',encoding='utf8') as stream:
  stream.write(json.dumps(value,separators=(',',':')));stream.flush();os.fsync(stream.fileno())
 temp.replace(path)

def uncertain(code):
 if not re.fullmatch(r'\d{9}',str(code)):return False
 held=journal(code)
 return bool(held and held.get('status') in ('dispatching','uncertain'))

def public_result(result):
 """Native management already projects these fields; never expose envelopes."""
 value=result.get('management',{});allowed=('inGuild','id','name','description','levelRequirement','enrollmentStatus','enrollmentLabel','memberCount','memberMax','guildLevel','memberLevel','memberRole','canEdit','memberDetailsUnavailable','readOnlyCached','checkedAt','commandReconciliationRequired')
 management={key:copy.deepcopy(value[key]) for key in allowed if key in value}
 collections={'members':('playerId','name','level','memberLevel','role','galacticPower','lastActiveAt','isSelf'),
  'applications':('playerId','name','level','type','expiresAt'),'invitations':('playerId','name','level','type','expiresAt'),
  'raidConfigs':('key','raidId','tier','autoLaunch','immediate','scheduledUtcOffsetSeconds','joinPeriodSeconds','autoSim'),
  'raids':('raidId','instanceId','state','endsAt'),'guildCurrencies':('type','quantity')}
 for name,fields in collections.items():management[name]=[{key:copy.deepcopy(row[key]) for key in fields if key in row} for row in value.get(name,[])[:100]]
 return dict(management=management,results=[{key:row[key] for key in ('activity','status') if key in row} for row in result.get('results',[])[:10]],running=False,error=None)

def _confirmed(held,after):
 """Settle only the stored intention's exact fresh postcondition; never resend."""
 intent=held.get('intent',{});action=intent.get('action');before=held.get('before',{})
 if held.get('unreadable') or after.get('id')!=intent.get('guildId'):return False
 target=held.get('target') or intent.get('playerId');members={r['playerId']:r for r in after.get('members',[])}
 old_members={r['playerId']:r for r in before.get('members',[])}
 if action in ('promote','demote','transfer'):
  expected={'promote':3,'demote':2,'transfer':4}[action]
  if target not in old_members or members.get(target,{}).get('memberLevel')!=expected:return False
  return action!='transfer' or next((r.get('memberLevel') for r in members.values() if r.get('isSelf')),None) in (2,3)
 if action=='remove':return target in old_members and target not in members
 if action in ('settings','enrollment'):
  from guild import validate_settings
  expected=validate_settings(intent['settings'] if action=='settings' else {'enrollmentStatus':intent['enrollmentStatus']})
  return bool(expected) and all(after.get(key)==value for key,value in expected.items())
 # Application/invite/raid lists are privileged. An empty unauthorized list
 # must never be mistaken for proof of a removal or cancellation.
 if not after.get('canEdit'):return False
 if action=='accept':return target in members and not any(r['playerId']==target for r in after['applications'])
 if action in ('reject','revoke'):
  collection='applications' if action=='reject' else 'invitations'
  return any(r['playerId']==target for r in before.get(collection,[])) and not any(r['playerId']==target for r in after[collection])
 if action=='invite':return bool(target) and (target in members or any(r['playerId']==target for r in after['invitations']))
 if action=='raid.schedule':
  config=next((r for r in after['raidConfigs'] if r['key']==intent['configKey']),None)
  return bool(config and all(config.get(key)==intent[value] for key,value in [('autoLaunch','enabled'),('immediate','immediate'),('scheduledUtcOffsetSeconds','scheduledUtcOffsetSeconds')]))
 if action=='raid.cancel':return any(r.get('instanceId')==intent['instanceId'] for r in before.get('raids',[])) and not any(r['raidId']==intent['raidId'] and r['instanceId']==intent['instanceId'] and r['state']==1 for r in after['raids'])
 if action=='raid.launch':
  config=next((r for r in before.get('raidConfigs',[]) if r['key']==intent['configKey']),None)
  previous={r.get('instanceId') for r in before.get('raids',[])}
  return bool(config and any(r['raidId']==config['raidId'] and r['instanceId'] and r['instanceId'] not in previous and r['state']==1 for r in after['raids']))
 return False

def view(session,code):
 import guild_management
 actual=str(first(decode(first(session._initial,2,b'')),19))
 if actual!=str(code):raise RuntimeError('The selected account changed; no guild command was sent.')
 profile,result=guild_management.view(session,{},lambda _:None)
 held=journal(code)
 if held and held.get('status') in ('dispatching','uncertain') and _confirmed(held,result['management']):
  _save(code,dict(held,status='confirmed',confirmedAt=time.time(),confirmedBy='fresh-guild-read'))
 result['management'].update(checkedAt=time.time(),readOnlyCached=False,commandReconciliationRequired=uncertain(code))
 return profile,result

def change(session,code,command):
 import guild_management
 validate(code,'guild.manage',command['payload'])
 if getattr(session,'_smart_snapshot',None) is not None:raise RuntimeError('Guild changes wait until the current run finishes.')
 if uncertain(code):raise RuntimeError('An earlier guild change is unconfirmed. Refresh guild management before another change.')
 actual=str(first(decode(first(session._initial,2,b'')),19))
 if actual!=str(code):raise RuntimeError('The selected account changed; no guild command was sent.')
 old=journal(code)
 if old and old.get('status')=='confirmed' and command.get('requestId') and command['requestId']==old.get('requestId'):
  return view(session,code)
 # The existing change handler re-reads native authority and validates every
 # target/configuration. Observe only that one intended mutation, after all
 # its validation, and save its intent before dispatch.
 original=session.rpc;had_own='rpc' in getattr(session,'__dict__',{});own=getattr(session,'__dict__',{}).get('rpc')
 held=None;before=None
 def rpc(service,method,payload=b'',*args,**kwargs):
  nonlocal held,before
  if service=='GuildRpc' and method in guild_management.METHODS-{'GetGuild'}:
   if held is not None:raise RuntimeError('A guild command may only be sent once.')
   intent=copy.deepcopy(command['payload'])
   held=dict(schema=1,allyCode=str(code),commandId=command['id'],requestId=command.get('requestId'),status='dispatching',intent=intent,before=before or {},target=text(decode(payload),1) if intent['action'] in ('invite','promote','demote','remove','transfer','accept','reject','revoke') else None,sentAt=time.time())
   _save(code,held)
  result=original(service,method,payload,*args,**kwargs)
  if service=='GuildRpc' and method=='GetGuild' and held is None:
   before=guild_management.management(session,decode(first(result,1,b'')))
  return result
 session.rpc=rpc
 try:
  profile,result=guild_management.change(session,command['payload'],lambda _:None)
  if held is None:raise RuntimeError('No guild change was dispatched.')
  _save(code,dict(held,status='confirmed',confirmedAt=time.time()))
  result['management'].update(checkedAt=time.time(),readOnlyCached=False,commandReconciliationRequired=False)
  return profile,result
 except BaseException:
  if held is not None:_save(code,dict(held,status='uncertain'))
  raise
 finally:
  if had_own:session.rpc=own
  else:del session.rpc

def cached(state,lock,code):
 """No Session, authentication or RPC. Cached roles never grant authority."""
 import guild_management,cantina_dashboard
 with lock:record=copy.deepcopy(state.get('_accountInspection',{}).get(code))
 if not record or str(record['profile'].get('allyCode'))!=code:return None
 initial=record['initial']
 if str(first(decode(first(initial,2,b'')),19))!=code:return None
 value=decode(first(initial,40,b''));profile=record['profile']
 session=SimpleNamespace(_initial=initial,server_time=profile.get('serverTime',0))
 result=guild_management.management(session,value)
 previous=cantina_dashboard.load().get('guilds',{}).get(result.get('id'),{})
 members={r['playerId']:r for r in previous.get('members',[])}
 for row in result['members']:
  known=members.get(row['playerId'],{})
  if not row['name']:row['name']=known.get('name','')
  if row['level'] is None:row['level']=known.get('level')
 result.update(canEdit=False,readOnlyCached=True,checkedAt=previous.get('checkedAt') or profile.get('balanceSyncedAt') or profile.get('serverTime'),commandReconciliationRequired=uncertain(code))
 return dict(management=result,results=[],running=False,error=None)
