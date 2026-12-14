"""Guild overview, leader settings, and explicitly requested reward claims."""
from protocol import decode,field,first,text,RpcError
from free_rewards import raid_actions,numbers,seconds
from rewards import RewardTotals

MEMBER_LEVELS={0:'None',1:'Pending',2:'Member',3:'Officer',4:'Leader',5:'Undefined'}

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

def settings(session):
 """Read the live guild profile and current member role.

 GetConsolidatedGuild is not accepted by the current live service (it returns
 code 9). GetGuild is the native read used by the game and contains the guild
 profile in field 1 and member records in field 2.
 """
 response=session.rpc('GuildRpc','GetGuild',b'')
 guild=decode(first(response,1,b''))
 profile=decode(first(guild,1,b''))
 player_id=_current_player_id(session)
 member=b''
 if player_id:
  for raw in guild.get(2,[]):
   candidate=decode(raw)
   if text(candidate,1)==player_id:
    member=raw
    break
 if not profile:return dict(inGuild=False,canEdit=False,memberRole='Unknown')
 return dict(inGuild=bool(text(profile,1)),**_profile_values(profile,member))

def update_settings(session,payload):
 """Patch native GuildProfile fields and verify with a fresh live guild read."""
 if not isinstance(payload,dict):raise ValueError('Guild settings must be an object')
 current=settings(session)
 if not current.get('inGuild'):raise RuntimeError('This account is not in a guild.')
 if not current.get('canEdit'):raise RuntimeError('This account is not the guild leader.')
 allowed={'name','description','levelRequirement'}
 if set(payload)-allowed:raise ValueError('Choose only guild title, description, or entry level')
 profile_id=current.get('id')
 if not profile_id:raise RuntimeError('The guild identity could not be confirmed.')
 profile=field(1,profile_id)
 name=payload.get('name')
 description=payload.get('description')
 level=payload.get('levelRequirement')
 if name is not None:
  if not isinstance(name,str) or not 1<=len(name.strip())<=40:raise ValueError('Guild title must be 1–40 characters')
  profile+=field(2,name.strip())
 if description is not None:
  if not isinstance(description,str) or len(description)>500:raise ValueError('Guild description must be at most 500 characters')
  profile+=field(3,description)
 if level is not None:
  if type(level) is not int or not 1<=level<=95:raise ValueError('Guild entry level must be between 1 and 95')
  profile+=field(13,level)
 if len(profile)==len(field(1,profile_id)):raise ValueError('Change at least one guild setting')
 response=session.rpc('GuildRpc','UpdateGuild',field(1,profile))
 # The update response contains a delta/profile, but the fresh guild read is
 # the authoritative confirmation and also handles servers that return only a
 # success envelope.
 confirmed=settings(session)
 expected={
  'name':name.strip() if isinstance(name,str) else None,
  'description':description if isinstance(description,str) else None,
  'levelRequirement':level,
 }
 for key,value in expected.items():
  if value is not None and confirmed.get(key)!=value:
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
  raids.append(dict(id=text(raid,1),state={1:'In progress',2:'Tallying',3:'Complete',4:'Expired',5:'Finishing'}.get(first(raid,17,1),'Unknown'),personalPoints=score,guildPoints=first(raid,28),participated=bool(first(raid,15)),eligibleForRewards=bool(first(raid,19)),endsAt=seconds(first(raid,2)),tiers=tiers))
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
