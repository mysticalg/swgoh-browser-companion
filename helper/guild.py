"""Guild overview, leader settings, and explicitly requested reward claims."""
from protocol import decode,field,first,text,RpcError
from free_rewards import raid_actions,numbers,seconds
from rewards import RewardTotals

MEMBER_LEVELS={0:'None',1:'Pending',2:'Member',3:'Officer',4:'Leader',5:'Undefined'}
# Native GuildService.UpdateGuild (RVA 0x1798E60) calls
# GuildTranslator.TranslateGuildProfile (RVA 0x17A3D70, length 0x15C).
# This is its complete DO -> Protos field projection. In particular, banners,
# logo, recruitment and entry level accompany an edit; chat/raid/event fields do
# not. A partial profile is not the request produced by the native updater.
PROFILE_UPDATE_FIELDS=frozenset((1,2,3,6,7,8,9,10,11,12,13,14,15,16,17,19,21,25))

def _profile_values(profile,member=b''):
 """Project only the native guild settings needed by the local editor."""
 member=decode(member) if isinstance(member,(bytes,bytearray)) else member
 level=first(member,4,2) if member else None
 return dict(
  id=text(profile,1),
  name=text(profile,2),
  description=text(profile,3),
  levelRequirement=first(profile,13,None),
  enrollmentStatus=first(profile,7,2),
  memberCount=first(profile,9,None),
  memberMax=first(profile,10,None),
  guildLevel=first(profile,11,None),
  memberLevel=level,
  memberRole=MEMBER_LEVELS.get(level,'Unknown'),
  canEdit=level==4,
 )

def _current_player_id(session):
 """Use the already-loaded initial snapshot; do not issue another account read."""
 initial=getattr(session,'_initial',{})
 return text(initial,1) if isinstance(initial,dict) else ''

def _settings_with_profile(session):
 """Read the live guild profile and current member role.

 GetConsolidatedGuild is not accepted by the current live service (it returns
 code 9). GetGuild is the native read used by the game and contains the guild
 profile in field 1 and member records in field 2.
 """
 held=decode(first(getattr(session,'_initial',{}),40,b''));guild_id=text(decode(first(held,1,b'')),1)
 response=session.rpc('GuildRpc','GetGuild',field(1,guild_id) if guild_id else b'')
 native_guild=decode(first(response,1,b''));raw_profile=first(native_guild,1,b'');profile=decode(raw_profile)
 if guild_id and text(profile,1)!=guild_id:raise RuntimeError('The guild identity did not match this account. Refresh before editing settings.')
 player_id=_current_player_id(session)
 member=b''
 if player_id:
  for raw in native_guild.get(2,[]):
   candidate=decode(raw)
   if text(candidate,1)==player_id:
    member=raw
    break
 if not profile:return dict(inGuild=False,canEdit=False,memberRole='Unknown'),b''
 return dict(inGuild=bool(text(profile,1)),**_profile_values(profile,member)),raw_profile

def settings(session):
 return _settings_with_profile(session)[0]

def validate_settings(payload):
 """Only explicitly editable GuildProfile fields can come from the browser."""
 if not isinstance(payload,dict) or not payload:raise ValueError('Change at least one guild setting')
 allowed={'name','description','levelRequirement','enrollmentStatus'}
 if set(payload)-allowed:raise ValueError('Choose only guild title, description, entry level or recruitment')
 changes={}
 if 'name' in payload:
  name=payload['name']
  if not isinstance(name,str) or not 1<=len(name.strip())<=40:raise ValueError('Guild title must be 1–40 characters')
  changes['name']=name.strip()
 if 'description' in payload:
  description=payload['description']
  if not isinstance(description,str) or len(description)>500:raise ValueError('Guild description must be at most 500 characters')
  changes['description']=description
 if 'levelRequirement' in payload:
  level=payload['levelRequirement']
  if type(level) is not int or not 1<=level<=95:raise ValueError('Guild entry level must be between 1 and 95')
  changes['levelRequirement']=level
 if 'enrollmentStatus' in payload:
  enrollment=payload['enrollmentStatus']
  if type(enrollment) is not int or enrollment not in (1,2,3):raise ValueError('Choose Open, By request / invitation, or Closed.')
  changes['enrollmentStatus']=enrollment
 return changes

def settings_request(raw_profile,changes):
 """Match the native updater's GuildProfile projection, then apply edits.

 Preserve fresh banner/logo, recruitment, guild type and other forwarded fields.
 Read-only chat, message criteria, event and raid-launch data are not forwarded
 by GuildTranslator and stay out of the request. Keep retained wire bytes exact.
 """
 changes=validate_settings(changes)
 if not isinstance(raw_profile,bytes) or not text(decode(raw_profile),1):raise RuntimeError('The complete current guild profile is required before saving.')
 tags={'name':2,'description':3,'enrollmentStatus':7,'levelRequirement':13};replacements={tags[key]:value for key,value in changes.items()}
 pos=0;kept=[]
 def read_varint():
  nonlocal pos
  value=0;shift=0
  while pos<len(raw_profile):
   byte=raw_profile[pos];pos+=1;value|=(byte&127)<<shift
   if byte<128:return value
   shift+=7
   if shift>70:raise ValueError('Invalid native guild profile')
  raise ValueError('Truncated native guild profile')
 while pos<len(raw_profile):
  start=pos;key=read_varint();tag=key>>3;wire=key&7
  if not tag:raise ValueError('Invalid native guild profile field')
  if wire==0:read_varint()
  elif wire==1:pos+=8
  elif wire==2:
   length=read_varint();pos+=length
  elif wire==5:pos+=4
  else:raise ValueError('Unsupported native guild profile field')
  if pos>len(raw_profile):raise ValueError('Truncated native guild profile field')
  if tag in PROFILE_UPDATE_FIELDS and tag not in replacements:kept.append(raw_profile[start:pos])
 profile=b''.join(kept)+b''.join(field(tag,value) for tag,value in replacements.items())
 return field(1,profile)

def update_settings(session,payload):
 """Preserve the complete native profile and verify an explicit settings edit."""
 changes=validate_settings(payload);current,raw_profile=_settings_with_profile(session)
 if not current.get('inGuild'):raise RuntimeError('This account is not in a guild.')
 if not current.get('canEdit'):raise RuntimeError('This account is not the guild leader.')
 profile_id=current.get('id')
 if not profile_id:raise RuntimeError('The guild identity could not be confirmed.')
 response=session.rpc('GuildRpc','UpdateGuild',settings_request(raw_profile,changes))
 # The update response contains a delta/profile, but the fresh guild read is
 # the authoritative confirmation and also handles servers that return only a
 # success envelope.
 confirmed=settings(session)
 if confirmed.get('id')!=profile_id:raise RuntimeError('The guild changed during confirmation. No retry was sent.')
 for key,value in changes.items():
  if confirmed.get(key)!=value:
   raise RuntimeError('Guild settings changed but could not be confirmed after refresh.')
 return confirmed

def overview(initial):
 guild=decode(first(initial,40,b''));profile=decode(first(guild,1,b''));player=text(initial,1);raids=[]
 for raw in guild.get(4,[]):
  raid=decode(raw);member=next((decode(m) for m in raid.get(23,[]) if text(decode(m),1)==player),{})
  score=first(member,2);claimed=set(numbers(raid.get(30,[])));tiers=[]
  for raw_tier in decode(first(raid,31,b'')).get(2,[]):
   tier=decode(raw_tier);rank=first(tier,1)
   if rank>0 and (tier.get(3) or tier.get(4)):tiers.append(dict(points=rank,claimed=rank in claimed,earned=bool(member) and score>=rank))
  raids.append(dict(id=text(raid,1),instance=text(raid,11),attempts=first(member,4),state={1:'In progress',2:'Tallying',3:'Complete',4:'Expired',5:'Finishing'}.get(first(raid,17,1),'Unknown'),personalPoints=score,guildPoints=first(raid,28),participated=bool(first(raid,15)),eligibleForRewards=bool(first(raid,19)),endsAt=seconds(first(raid,2)),tiers=tiers))
 return dict(name=text(profile,2),inGuild=bool(text(profile,1)),raids=raids,claimable=len(raid_actions(initial)))

def claim_rewards(session,payload,progress):
 if payload:raise ValueError('This action does not accept options')
 profile=session.account();results=[];totals=RewardTotals();error=None;seen=set()
 while len(seen)<100:
  available=list({a['key']:a for a in raid_actions(session._initial) if a['key'] not in seen}.values())[:min(20,100-len(seen))]
  if not available:break
  attempted=[]
  for action in available:
   seen.add(action['key']);attempted.append(action)
   try:
    response=session.rpc(action['service'],action['method'],action['payload'])
    if not isinstance(response,dict):raise ValueError('Missing claim response')
    totals.receive(response)
   except RpcError as failure:
    error=f'Raid reward rejected by the server (code {failure.code}).';break
   except Exception:
    error='A raid reward could not be confirmed. Stopped without retrying.';break
  # Reconcile all sent claims, including an ambiguous final request. Absence
  # from the ready list is insufficient: require the exact raid instance flag.
  saved=set()
  try:
   profile=session.account()
   for raw in decode(first(session._initial,40,b'')).get(4,[]):
    raid=decode(raw)
    saved.update('raid:'+text(raid,1)+':'+text(raid,11)+':'+str(rank) for rank in numbers(raid.get(30,[])))
  except Exception:
   error=error or 'The raid reward batch could not be confirmed. Stopped without retrying.'
  for action in attempted:
   verified=action['key'] in saved
   results.append(dict(activity=action['title'],status='claimed' if verified else 'unverified'))
   if not verified:error=error or 'The reward claim could not be confirmed. Stopped without retrying.'
  progress(dict(results=list(results),running=True,**totals.snapshot()))
  if error:break
 if not error and len(seen)==100 and raid_actions(session._initial):error='More earned raid rewards remain after the claim safety limit.'
 return profile,dict(results=results,running=False,error=error,**totals.snapshot())
