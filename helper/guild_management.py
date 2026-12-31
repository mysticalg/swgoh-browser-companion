"""Explicit guild administration, using native member identities and receipts.

These actions are never part of Smart Complete. A fresh guild read establishes
the acting member's authority and every mutation is sent once, then checked.
"""
import hashlib
from protocol import decode,first,text,field,profile_from_initial,ALLOWED_METHODS
from free_rewards import seconds
import guild
import job_control

METHODS={'GetGuild','PromoteMember','DemoteMember','RemoveMember','AcceptJoinRequest',
         'RejectJoinRequest','InviteToGuild','RevokeInvite','UpdateGuild',
         'ActivateRaid','CancelRaid','UpdateGuildRaidLaunchConfig'}
ALLOWED_METHODS.update(('GuildRpc',method) for method in METHODS)
ALLOWED_METHODS.add(('PlayerRpc','GetBatchNucleusPlayerPreview'))
ENROLLMENT={1:'Open',2:'By request / invitation',3:'Closed'}

def read_guild(session,guild_id=None):
 if guild_id is None:
  held=decode(first(getattr(session,'_initial',{}),40,b''))
  guild_id=text(decode(first(held,1,b'')),1)
 response=session.rpc('GuildRpc','GetGuild',field(1,guild_id) if guild_id else b'')
 value=decode(first(response,1,b''));profile=decode(first(value,1,b''))
 if guild_id and text(profile,1)!=guild_id:raise RuntimeError('The guild identity did not match the requested guild.')
 return value

def _members(value):
 rows={}
 for raw in value.get(2,[]):
  member=decode(raw);identity=text(member,1)
  if not identity or identity in rows:raise RuntimeError('The native guild member list is ambiguous; refresh before changing members.')
  rows[identity]=member
 return rows

def _actor(session,value):
 identity=text(getattr(session,'_initial',{}),1)
 if not identity:raise RuntimeError('A confirmed account identity is required.')
 return identity,_members(value).get(identity,{})

def _invites(value,now):
 guild_id=text(decode(first(value,1,b'')),1);rows=[]
 for raw in value.get(3,[]):
  row=decode(raw);expiry=seconds(first(row,2))
  if text(row,1) not in ('',guild_id) or not text(row,3) or expiry and expiry<=now:continue
  kind=first(row,4,1)
  if kind in (1,2):rows.append(dict(playerId=text(row,3),name=text(row,8) or 'Player',level=first(row,7),type=kind,expiresAt=expiry))
 return rows

def _raid_configs(value):
 profile=decode(first(value,1,b''));rows={}
 for raw in profile.get(22,[])+profile.get(26,[])+profile.get(27,[]):
  row=decode(raw);raid_id=text(row,1);identifier=first(row,2,b'')
  if not raid_id or not identifier:continue
  key=hashlib.sha256(raid_id.encode()+b'\0'+identifier).hexdigest()[:24]
  rows[key]=(row,raw)
 return rows

def _config_public(key,row):
 identifier=decode(first(row,2,b''))
 return dict(key=key,raidId=text(row,1),tier=text(identifier,5) or text(identifier,3),
             autoLaunch=bool(first(row,3)),immediate=bool(first(row,8)),
             scheduledUtcOffsetSeconds=first(row,9),joinPeriodSeconds=first(row,6),autoSim=bool(first(row,7)))

def management(session,value):
 actor_id,actor=_actor(session,value);profile=decode(first(value,1,b''));members=_members(value)
 result=dict(inGuild=bool(text(profile,1)),**guild._profile_values(profile,actor))
 result['enrollmentLabel']=ENROLLMENT.get(result['enrollmentStatus'],'Unknown')
 result['members']=[dict(playerId=identity,name=text(row,2),level=_player_level(first(row,3)),memberLevel=first(row,4,2),
                         role=guild.MEMBER_LEVELS.get(first(row,4,2),'Unknown'),galacticPower=first(row,13),
                         lastActiveAt=seconds(first(row,8)),isSelf=identity==actor_id)
                    for identity,row in members.items()]
 result['members'].sort(key=lambda row:(-row['memberLevel'],row['name'].casefold(),row['playerId']))
 result['applications']=[];result['invitations']=[];result['raidConfigs']=[];result['raids']=[]
 if result['canEdit']:
  invites=_invites(value,getattr(session,'server_time',0))
  result['applications']=[r for r in invites if r['type']==1]
  result['invitations']=[r for r in invites if r['type']==2]
  result['raidConfigs']=[_config_public(key,row) for key,(row,_) in _raid_configs(value).items()]
  for raw in value.get(4,[]):
   row=decode(raw)
   result['raids'].append(dict(raidId=text(row,1),instanceId=text(row,11),state=first(row,17,1),endsAt=seconds(first(row,2))))
  inventory=decode(first(value,5,b''))
  result['guildCurrencies']=[dict(type=first(decode(raw),1,1),quantity=first(decode(raw),2)) for raw in inventory.get(1,[])]
 return result

def _player_level(value):
 return value if type(value) is int and value>0 else None


def member_details(session,value,result,progress=lambda _:None):
 """Hydrate omitted GuildMember display fields without changing IDs or roles.

 Native PlayerService uses GetBatchNucleusPlayerPreview for these summaries.
 The small arena-profile read with PlayerDetailsOnly covers legacy members.
 Neither path requests full rosters or changes the guild.
 """
 wanted={row['playerId']:row for row in result['members'] if not row['name'].strip() or row['level'] is None}
 if not wanted:return result
 native=_members(value);nucleus={}
 for identity in wanted:
  account=text(native[identity],21)
  if account:nucleus.setdefault(account,[]).append(identity)
 def fill(row,name,level):
  if not row['name'].strip() and isinstance(name,str) and name.strip():row['name']=name
  if row['level'] is None:row['level']=_player_level(level)
 if nucleus and len(wanted)<=100:
  progress(dict(current='Loading guild member names and levels',running=True,results=[]))
  try:
   response=session.rpc('PlayerRpc','GetBatchNucleusPlayerPreview',b''.join(field(1,key) for key in nucleus))
   candidates={};ambiguous=set()
   for raw in response.get(1,[]):
    preview=decode(raw);account=text(preview,6);identity=text(preview,5)
    if any(len(preview.get(tag,[]))>1 for tag in (1,2,5,6)):continue
    matches=nucleus.get(account,[])
    if len(matches)!=1 or identity and identity!=matches[0]:continue
    identity=matches[0];info=(text(preview,1),_player_level(first(preview,2)))
    if identity in candidates and candidates[identity]!=info:ambiguous.add(identity)
    else:candidates[identity]=info
   for identity,info in candidates.items():
    if identity not in ambiguous:fill(wanted[identity],*info)
  except job_control.JobCancelled:raise
  except (OSError,RuntimeError,ValueError,TypeError,KeyError,IndexError):pass
 remaining=[row for row in wanted.values() if not row['name'].strip() or row['level'] is None]
 for index,row in enumerate(remaining[:100]):
  job_control.checkpoint()
  progress(dict(current=f'Loading guild member details {index+1}/{len(remaining)}',running=True,results=[]))
  try:
   response=session.rpc('PlayerRpc','GetPlayerArenaProfile',field(1,row['playerId'])+field(3,1))
   if text(response,4)!=row['playerId'] or any(len(response.get(tag,[]))>1 for tag in (1,2,4)):continue
   fill(row,text(response,1),first(response,2))
  except job_control.JobCancelled:raise
  except (OSError,RuntimeError,ValueError,TypeError,KeyError,IndexError):continue
 result['memberDetailsUnavailable']=sum(not row['name'].strip() or row['level'] is None for row in result['members'])
 result['members'].sort(key=lambda row:(-row['memberLevel'],row['name'].casefold(),row['playerId']))
 return result


def view(session,payload,progress):
 if payload:raise ValueError('Guild management inspection does not accept options.')
 profile=profile_from_initial(session,session._initial);value=read_guild(session)
 result=member_details(session,value,management(session,value),progress)
 import cantina_dashboard
 cantina_dashboard.note_guild(session,result)
 return profile,dict(management=result,results=[],running=False,error=None)

def _encode(row):return b''.join(field(tag,value) for tag,values in row.items() for value in values)

def _same_config(left,right):
 return text(left,1)==text(right,1) and first(left,2,b'')==first(right,2,b'') and all(first(left,tag)==first(right,tag) for tag in (3,8,9))

def change(session,payload,progress):
 if not isinstance(payload,dict):raise ValueError('Choose one guild management action.')
 action=payload.get('action');common={'action','guildId','actorCode'}
 fields={'promote':{'playerId'},'demote':{'playerId'},'remove':{'playerId'},'transfer':{'playerId'},
         'accept':{'playerId'},'reject':{'playerId'},'revoke':{'playerId'},'invite':{'allyCode'},
         'settings':{'settings'},'enrollment':{'enrollmentStatus'},'raid.schedule':{'configKey','enabled','immediate','scheduledUtcOffsetSeconds'},
         'raid.launch':{'configKey'},'raid.cancel':{'raidId','instanceId'}}
 if not isinstance(action,str) or action not in fields or set(payload)!=common|fields[action]:raise ValueError('Choose a supported action and its required fields.')
 actual=str(first(decode(first(session._initial,2,b'')),19))
 if payload['actorCode']!=actual:raise RuntimeError('The selected account changed; load guild management again.')
 value=read_guild(session);before=management(session,value)
 if not before.get('canEdit'):raise RuntimeError('This account is not the guild leader.')
 if not before.get('id') or payload['guildId']!=before['id']:raise RuntimeError('The guild changed; load guild management again.')
 actor_id,_=_actor(session,value);members=_members(value);target=payload.get('playerId');method=None;request=None;expected=None
 if 'playerId' in payload and (not isinstance(target,str) or not target):raise ValueError('Choose a valid player identity.')
 if 'configKey' in payload and not isinstance(payload['configKey'],str):raise ValueError('Choose a current raid configuration.')
 if action in ('promote','demote','remove','transfer'):
  if target not in members or target==actor_id:raise ValueError('Choose another current guild member.')
  level=first(members[target],4,2)
  if action=='promote':
   if level!=2:raise ValueError('Only a member can be promoted to officer.')
   method='PromoteMember';request=field(1,target)+field(2,3);expected=3
  elif action=='demote':
   if level!=3:raise ValueError('Only an officer can be demoted to member.')
   method='DemoteMember';request=field(1,target);expected=2
  elif action=='transfer':
   if level!=3:raise ValueError('Promote the intended new leader to officer first.')
   method='PromoteMember';request=field(1,target)+field(2,4);expected=4
  else:
   if level not in (2,3):raise ValueError('The guild leader cannot be removed.')
   method='RemoveMember';request=field(1,target)
 elif action in ('accept','reject','revoke'):
  kind=2 if action=='revoke' else 1
  if not any(row['playerId']==target and row['type']==kind for row in _invites(value,getattr(session,'server_time',0))):
   raise ValueError('This guild request or invitation is no longer available.')
  if action=='accept' and (before.get('memberMax') is None or before.get('memberCount') is None):raise RuntimeError('The guild capacity could not be confirmed.')
  if action=='accept' and before['memberCount']>=before['memberMax']:raise ValueError('The guild is full.')
  method={'accept':'AcceptJoinRequest','reject':'RejectJoinRequest','revoke':'RevokeInvite'}[action];request=field(1,target)
 elif action=='invite':
  from social import player_by_code
  player=player_by_code(session,payload['allyCode']);target=player['playerId']
  if target in members:raise ValueError('This player is already a guild member.')
  if any(r['playerId']==target and r['type']==2 for r in _invites(value,getattr(session,'server_time',0))):raise ValueError('This player already has a guild invitation.')
  method='InviteToGuild';request=field(1,target)
 elif action in ('settings','enrollment'):
  expected=guild.validate_settings(payload['settings'] if action=='settings' else {'enrollmentStatus':payload['enrollmentStatus']})
  method='UpdateGuild';request=guild.settings_request(first(value,1,b''),expected)
 elif action in ('raid.schedule','raid.launch'):
  pair=_raid_configs(value).get(payload['configKey'])
  if not pair:raise ValueError('Choose a raid tier returned by the current guild configuration.')
  config=decode(pair[1]);raid_id=text(config,1)
  if action=='raid.schedule':
   if any(type(payload[k]) is not bool for k in ('enabled','immediate')):raise ValueError('Choose valid raid launch switches.')
   offset=payload['scheduledUtcOffsetSeconds']
   if type(offset) is not int or offset not in range(0,86400,3600):raise ValueError('Choose a whole-hour raid schedule in UTC.')
   config[3]=[int(payload['enabled'])];config[8]=[int(payload['immediate'])];config[9]=[offset]
   method='UpdateGuildRaidLaunchConfig';request=field(1,_encode(config))
  else:
   if any(first(decode(raw),17,1) in (1,2,5) for raw in value.get(4,[])):raise ValueError('A raid is already active or being tallied.')
   config[8]=[1];config[3]=[0]
   method='ActivateRaid';request=field(3,_encode(config))
 elif action=='raid.cancel':
  match=next((decode(raw) for raw in value.get(4,[]) if text(decode(raw),1)==payload['raidId'] and text(decode(raw),11)==payload['instanceId']),None)
  if match is None or first(match,17,1)!=1:raise ValueError('This active raid instance is no longer available.')
  method='CancelRaid';request=field(1,payload['raidId'])
 response=session.rpc('GuildRpc',method,request)
 after_value=read_guild(session,before['id']);after=management(session,after_value);after_members=_members(after_value)
 verified=False
 if action in ('promote','demote','transfer'):
  verified=target in after_members and first(after_members[target],4,2)==expected
  if action=='transfer':verified=verified and first(after_members.get(actor_id,{}),4,2) in (2,3)
 elif action=='remove':verified=target not in after_members
 elif action=='accept':verified=target in after_members and first(after_members[target],4,2) in (2,3,4) and not any(r['playerId']==target for r in after['applications'])
 elif action in ('reject','revoke'):verified=not any(r['playerId']==target for r in _invites(after_value,getattr(session,'server_time',0)))
 elif action=='invite':verified=any(r['playerId']==target for r in after['invitations']) or target in after_members
 elif action in ('settings','enrollment'):verified=all(after.get(key)==value for key,value in expected.items())
 elif action=='raid.schedule':
  confirmed=decode(first(decode(first(after_value,1,b'')),27,b''))
  verified=_same_config(config,confirmed)
 elif action=='raid.launch':
  old_instances={r['instanceId'] for r in before['raids']}
  verified=any(r['raidId']==raid_id and r['instanceId'] and r['instanceId'] not in old_instances and r['state']==1 for r in after['raids'])
 elif action=='raid.cancel':verified=not any(r['raidId']==payload['raidId'] and r['instanceId']==payload['instanceId'] and r['state']==1 for r in after['raids'])
 if not verified:raise RuntimeError('The guild change could not be confirmed. No retry was sent; refresh guild management before another action.')
 profile=session.account()
 return profile,dict(management=member_details(session,after_value,after,progress),results=[dict(activity=action,status='confirmed')],running=False,error=None)
