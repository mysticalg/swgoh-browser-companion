"""Explicit ally requests/acceptance and guild joins for saved Cantina accounts."""
import re
from protocol import decode,first,text,field,profile_from_initial,ALLOWED_METHODS
from free_rewards import seconds
from guild_management import read_guild

ALLOWED_METHODS.update({('PlayerRpc','GetPlayerProfile'),('AllyListRpc','GetAllyList'),
 ('AllyListRpc','RequestAllyByAllyCode'),('GuildRpc','JoinGuild'),('GuildRpc','LeaveGuild'),('GuildRpc','GetGuildInvites')})

def code(value):
 if not isinstance(value,str) or not re.fullmatch(r'\d{3}-?\d{3}-?\d{3}',value):raise ValueError('Enter a nine-digit ally code.')
 return value.replace('-','')

def player_by_code(session,value):
 target=code(value);response=session.rpc('PlayerRpc','GetPlayerProfile',field(2,target))
 if str(first(response,6))!=target or not text(response,7):raise RuntimeError('The player identity could not be confirmed from the ally code.')
 return dict(allyCode=target,playerId=text(response,7),name=text(response,1),level=first(response,2),guildId=text(response,11),guild=text(response,12))

def _target(session,payload):
 if not isinstance(payload,dict) or set(payload)!={'targetAllyCode'}:raise ValueError('Choose one saved account as the target.')
 target=player_by_code(session,payload['targetAllyCode']);own=str(first(decode(first(session._initial,2,b'')),19))
 if target['allyCode']==own:raise ValueError('Choose a different account.')
 return target

def _allies(session):
 response=session.rpc('AllyListRpc','GetAllyList',b'');listing=decode(first(response,1,b''))
 return {text(decode(raw),1):decode(raw) for raw in listing.get(1,[])},first(listing,2)

def ally(session,payload,progress):
 profile=profile_from_initial(session,session._initial);target=_target(session,payload);allies,maximum=_allies(session)
 existing=allies.get(target['playerId'])
 if existing is not None:
  status=first(existing,3,0)
  if status==0:return profile,dict(status='allied',target=target,results=[],running=False,error=None)
 if maximum and sum(first(row,3,0)==0 for row in allies.values())>=maximum:raise ValueError('This account has reached its ally limit.')
 message=None
 for raw in decode(first(session._initial,16,b'')).get(1,[]):
  row=decode(raw);sender=decode(first(row,12,b''));expiry=first(row,6);start=first(row,11);now=profile['serverTime']
  if first(row,8,1)==2 and text(sender,6)==target['playerId'] and text(row,1) and (not expiry or seconds(expiry)>now) and (not start or seconds(start)<=now):message=row;break
 if message is None and existing is not None and first(existing,3,0)==1:
  return profile,dict(status='pending',target=target,results=[],running=False,error=None)
 if message is not None:session.rpc('PlayerRpc','UpdateInbox',field(1,text(message,1))+field(2,0)+field(4,2))
 else:session.rpc('AllyListRpc','RequestAllyByAllyCode',field(1,target['allyCode']))
 after,_=_allies(session);saved=after.get(target['playerId']);status=first(saved,3,0) if saved is not None else -1
 if status not in (0,1) or message is not None and status!=0:raise RuntimeError('The ally change could not be confirmed. No request was retried; check the game inbox before trying again.')
 return profile,dict(status='allied' if status==0 else 'pending',target=target,results=[dict(activity='Accept ally request' if message is not None else 'Send ally request',status='confirmed')],running=False,error=None)

def join_guild(session,payload,progress):
 profile=profile_from_initial(session,session._initial);target=_target(session,payload)
 if not target['guildId']:raise ValueError('This account is not currently in a guild.')
 own=player_by_code(session,str(profile['allyCode']))
 if own['guildId']==target['guildId']:return profile,dict(status='already-member',guild=target['guild'],results=[],running=False,error=None)
 value=read_guild(session,target['guildId']);guild_profile=decode(first(value,1,b''));enrollment=first(guild_profile,7,2)
 if enrollment not in (1,2):raise ValueError('This guild is closed to new members.')
 if first(guild_profile,10)<=0 or first(guild_profile,9)>=first(guild_profile,10):raise ValueError('This guild has no available member slots.')
 if profile.get('level',0)<first(guild_profile,13):raise ValueError('This account does not meet the guild entry level.')
 results=[];left=False
 if own['guildId']:
  if own['playerId']!=text(session._initial,1):raise RuntimeError('The acting account identity could not be confirmed; no guild change was sent.')
  old=read_guild(session,own['guildId'])
  members=[decode(raw) for raw in old.get(2,[]) if text(decode(raw),1)==own['playerId']]
  if len(members)!=1 or first(members[0],4,2) not in (2,3,4):raise RuntimeError('The current guild membership could not be confirmed; no guild change was sent.')
  if first(members[0],4,2)==4:raise ValueError('This account leads its current guild. Transfer leadership in Guild management before joining another guild.')
  # Native LeaveGuildRequest only carries an optional new_leader_id. Members
  # and officers leave with an empty request; never choose a successor or
  # disband a guild as a side effect of joining another one.
  try:
   session.rpc('GuildRpc','LeaveGuild',b'')
   departed=player_by_code(session,str(profile['allyCode']))
  except Exception as failure:
   raise RuntimeError('Leaving the old guild could not be confirmed. No leave or join was retried; refresh before trying again. '+str(failure)) from failure
  if departed['playerId']!=own['playerId'] or departed['guildId']:raise RuntimeError('Leaving the old guild could not be confirmed. No leave or join was retried; refresh before trying again.')
  left=True;results.append(dict(activity='Leave previous guild',status='confirmed'))
  if progress:progress(dict(results=list(results),running=True,error=None))
 try:return _join_destination(session,target,own,profile,guild_profile,results,left)
 except Exception as failure:
  if not left:raise
  raise RuntimeError('Left the previous guild, but the new guild membership could not be confirmed. No join was retried; refresh before trying again. '+str(failure)) from failure

def _join_destination(session,target,own,profile,guild_profile,results,left):
 response=session.rpc('GuildRpc','JoinGuild',field(1,target['guildId'])+field(2,2))
 joined=decode(first(response,2,b''));joined_profile=decode(first(joined,1,b''))
 if text(joined_profile,1)==target['guildId']:
  confirmed=read_guild(session,target['guildId'])
  if not any(text(decode(raw),1)==text(session._initial,1) and first(decode(raw),4,2) in (2,3,4) for raw in confirmed.get(2,[])):raise RuntimeError('Guild membership could not be confirmed; no join was retried.')
  profile=session.account()
  if profile.get('guildId')!=target['guildId'] or profile.get('guildMemberLevel') not in (2,3,4):raise RuntimeError('The final account snapshot did not confirm the joined guild identity and membership.')
  return profile,dict(status='joined',guild=profile['guild'],results=results+[dict(activity='Join guild',status='confirmed')],running=False,error=None)
 pending=decode(first(response,1,b''));invites=session.rpc('GuildRpc','GetGuildInvites',b'')
 confirmed=any(text(decode(raw),1)==target['guildId'] and text(decode(raw),3)==own['playerId'] and first(decode(raw),4,1)==1 for raw in invites.get(1,[]))
 if text(pending,1)!=target['guildId'] or not confirmed:raise RuntimeError('The guild join request could not be confirmed; no join was retried.')
 if left:
  profile=session.account()
  if profile.get('guild') or profile.get('guildId'):raise RuntimeError('The final account snapshot did not confirm departure while the membership request is pending. No request was retried.')
 return profile,dict(status='requested',guild=text(guild_profile,2),results=results+[dict(activity='Request guild membership',status='confirmed')],running=False,error=None)
