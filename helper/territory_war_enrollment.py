"""One-shot native Territory War opt-in; no battles, deployments or retries.

ProtoOutput0.41.1 JoinTerritoryEventRequest: map instance1, game event type5=8.
Join response2 / GetTerritoryMapStatuses response3 contain TerritoryWarStatus.
Native feature lock65/non-starter Guild precedes server event availability;
own participant11/legacy10 is join evidence, not the generic instance joined14.
"""
import copy,time
from protocol import decode,first,text,field,account_snapshot,profile_from_initial,ALLOWED_METHODS,RpcError
from free_rewards import seconds
from operation_log import emit
from receipt_state import has_unknown

ALLOWED_METHODS.update({('TerritoryRpc','JoinTerritoryEvent'),('TerritoryRpc','GetTerritoryMapStatuses')})
EVENT_TYPE=8
MIN_PLAYER_LEVEL=65 # Native GameConstants0xE94; init RVA0x125CD6A writes0x41.
# Native0.41.1 territoryWarDefinition table: setupDuration, matchmakingDuration.
# TerritoryWarStatusDO.Factory.Get0xFEBE40 derives opt-in end from attack start.
TW_DURATIONS={'tw01A':(82800,60),'tw01B':(82800,60),'tw01C':(82800,60),'tw01D':(82800,60),'ts01A':(43200,60),'ts01A_TEST':(600,60)}
# Native EventInstanceDO.CanBeDisplayed (RVA0x16767B0) opens at
# GameEventInstance.display_start_time minus its 60-second tolerance.
DISPLAY_TOLERANCE=60
NOT_VISIBLE='Territory War has not reached its native display window'


def not_yet_visible(instance,now):
 values=instance.get(4,[])
 return len(values)==1 and type(values[0]) is int and values[0]>0 and now<seconds(values[0])-DISPLAY_TOLERANCE


def participation(status,player_id):
 rows=[decode(raw) for raw in status.get(11,[]) if text(decode(raw),1)==player_id]
 if len(rows)>1:raise ValueError('Duplicate Territory War participant identity')
 if rows:return dict(joined=True,eligible=bool(first(rows[0],3)),joinedAt=seconds(first(rows[0],2)))
 return dict(joined=any(value==player_id.encode() for value in status.get(10,[])),eligible=None,joinedAt=None)


def candidates(events,statuses,player_id,now):
 maps={}
 for raw in statuses.get(3,[]):
  status=decode(raw);identity=text(status,1)
  if not identity or identity in maps:raise ValueError('Ambiguous Territory War map status')
  maps[identity]=status
 result=[];seen=set()
 for raw in events.get(1,[]):
  event=decode(raw)
  if first(event,7,1)!=EVENT_TYPE:continue
  event_id=text(event,1)
  if not event_id:continue
  for raw_instance in event.get(10,[]):
   instance=decode(raw_instance);instance_id=text(instance,1)
   if not instance_id:continue
   identity=event_id+':'+instance_id
   if identity in seen:raise ValueError('Duplicate Territory War event instance')
   seen.add(identity);status=maps.get(identity);joined=participation(status,player_id) if status else dict(joined=False,eligible=None,joinedAt=None)
   durations=TW_DURATIONS.get(text(status,2)) if status else None
   attack_start=seconds(first(instance,2));deadline=attack_start-sum(durations) if durations and attack_start>0 else None
   row=dict(mapId=identity,eventId=event_id,instanceId=instance_id,**joined,available=False,reason=None)
   if row['joined']:row['reason']='Already joined; no opt-in request sent'
   elif not_yet_visible(instance,now):row['reason']=NOT_VISIBLE
   elif first(event,12,1)!=2:row['reason']='The server has not unlocked this Territory War for the account'
   elif status is None:row['reason']='No matching fresh Territory War map status'
   elif durations is None:row['reason']='Native Territory War signup timing is unavailable for this map definition'
   elif first(status,12) or first(status,15):row['reason']='Territory War is excluded or completed'
   elif first(status,3)!=0 or status.get(7):row['reason']='Territory War opt-in phase is closed'
   elif deadline is None or deadline<=0 or now>deadline:row['reason']='Territory War opt-in deadline has passed or is unavailable'
   else:row.update(available=True,deadline=deadline)
   result.append(row)
 return result


def _store_statuses(session,rows):
 from smart_snapshot import upsert,encode
 initial=copy.deepcopy(session._initial)
 initial[52]=upsert(initial.get(52,[]),rows)
 # Keep the held Guild view consistent with the personal map status.
 guild=decode(first(initial,40,b''))
 if guild:guild[11]=upsert(guild.get(11,[]),rows);initial[40]=[encode(guild)]
 local=getattr(session,'_smart_snapshot',None)
 if local is not None:
  if not local.valid:raise local.unavailable(local.stop_reason or 'Territory War account state is unavailable')
  profile=profile_from_initial(session,initial);local.commit(initial,profile);return profile
 session._initial=initial
 return None


def snapshot_noop(session,profile,player_id):
 """Only positive, fresh, exact-event evidence can avoid native lookups."""
 age=time.time()-profile.get('syncedAt',0)
 if not 0<=age<=300:return None
 # Native server_time is the last confirmed clock, not a ticking clock.
 # Include time elapsed since this snapshot so a cached future event cannot
 # keep skipping after its display window opens.
 now=max(profile['serverTime']+age,getattr(session,'server_time',0))
 events=[]
 for raw in session._initial.get(13,[]):
  event=decode(raw)
  if first(event,7,1)!=EVENT_TYPE:continue
  # Missing/expired instance data cannot establish this account's current TW.
  if not event.get(10) or any(seconds(first(decode(r),3))<=now for r in event[10]):return None
  events.append(raw)
 if not events:return None
 guild=decode(first(session._initial,40,b''));by_id={}
 for raw in [*session._initial.get(52,[]),*guild.get(11,[])]:
  key=text(decode(raw),1)
  if not key or key in by_id and by_id[key]!=raw:return None
  by_id[key]=raw
 try:rows=candidates({1:events},{3:list(by_id.values())},player_id,now)
 except (ValueError,TypeError):return None
 terminal={'Already joined; no opt-in request sent',NOT_VISIBLE,'Territory War is excluded or completed','Territory War opt-in phase is closed','Territory War opt-in deadline has passed or is unavailable'}
 # The last reason also covers unknown timing, so require a mapped native
 # definition and positive attack start before admitting a deadline skip.
 if not rows or any(r['available'] or r['reason'] not in terminal for r in rows):return None
 for row in rows:
  # A future event can be present before the server creates its map. Its
  # positive display-start proof must not force lookups for an existing war
  # which already contains this account's own participant record.
  if row['reason']==NOT_VISIBLE:continue
  status=decode(by_id.get(row['mapId'],b''))
  if not status:return None
  if row['joined']:continue
  if text(status,2) not in TW_DURATIONS:return None
  if row['reason']=='Territory War opt-in deadline has passed or is unavailable':
   event=next(decode(e) for e in events if text(decode(e),1)==row['eventId'])
   instance=next(decode(i) for i in event[10] if text(decode(i),1)==row['instanceId'])
   if seconds(first(instance,2))<=sum(TW_DURATIONS[text(status,2)]):return None
 return rows

def run(session,payload,progress=lambda _:None):
 if payload:raise ValueError('Territory War signup does not accept target or roster overrides')
 profile=account_snapshot(session);player_id=text(session._initial,1);guild=decode(first(session._initial,40,b''));guild_profile=decode(first(guild,1,b''));results=[];error=None
 if profile.get('level',0)<MIN_PLAYER_LEVEL:return profile,dict(results=[dict(activity='Territory War signup',status='blocked',reason='Territory Wars unlocks at player level 65')],running=False,error=None)
 if not player_id or not text(guild_profile,1):return profile,dict(results=[dict(activity='Territory War signup',status='blocked',reason='The account is not in a confirmed Guild')],running=False,error=None)
 if text(guild_profile,21):return profile,dict(results=[dict(activity='Territory War signup',status='blocked',reason='Territory Wars are unavailable in a starter Guild')],running=False,error=None)
 known=snapshot_noop(session,profile,player_id)
 if known is not None:
  return profile,dict(results=[dict(activity='Territory War signup',status='already joined' if row['joined'] else 'blocked',source='fresh account snapshot',**row) for row in known],running=False,error=None)
 events=session.rpc('BattleRpc','GetEvents')
 if not any(first(decode(raw),7,1)==EVENT_TYPE for raw in events.get(1,[])):return profile,dict(results=[dict(activity='Territory War signup',status='skipped',reason='No current Territory War event is available')],running=False,error=None)
 try:statuses=session.rpc('TerritoryRpc','GetTerritoryMapStatuses',field(1,EVENT_TYPE))
 except RpcError as failure:
  if failure.code!=9:raise
  return profile,dict(results=[dict(activity='Territory War signup',status='blocked',reason='No Territory War map is available to this account (server code 9)')],running=False,error=None)
 profile=_store_statuses(session,statuses.get(3,[])) or profile
 now=getattr(session,'server_time',profile['serverTime']);choices=candidates(events,statuses,player_id,now)
 for row in choices:
  if not row['available']:
   results.append(dict(activity='Territory War signup',status='already joined' if row['joined'] else 'blocked',**row));continue
  # A rejected or uncertain join is never repeated in this invocation.
  progress(dict(current='Territory War signup',results=list(results),running=True));emit('Territory War signup: joining current opt-in event')
  try:
   response=session.rpc('TerritoryRpc','JoinTerritoryEvent',field(1,row['mapId'])+field(5,EVENT_TYPE))
   if not isinstance(response,dict) or has_unknown(response,{1,2,3}):raise ValueError('Unsupported Territory War join response')
   returned=[raw for raw in response.get(2,[]) if text(decode(raw),1)==row['mapId']]
   if len(returned)!=1:raise ValueError('Join response omitted the requested Territory War map')
   profile=_store_statuses(session,response[2]) or profile
   refreshed=session.rpc('TerritoryRpc','GetTerritoryMapStatuses',field(1,EVENT_TYPE))
   observed=[raw for raw in refreshed.get(3,[]) if text(decode(raw),1)==row['mapId']]
   if len(observed)!=1:raise ValueError('Fresh status omitted the joined Territory War map')
   profile=_store_statuses(session,refreshed.get(3,[])) or profile;proof=participation(decode(observed[0]),player_id)
   if not proof['joined']:raise ValueError('Fresh Territory War status did not confirm this account joined')
   results.append(dict(activity='Territory War signup',status='joined',mapId=row['mapId'],**proof));emit('Territory War signup: own participation confirmed','success')
  except RpcError as failure:
   if failure.code==9:
    results.append(dict(activity='Territory War signup',status='blocked',mapId=row['mapId'],reason='The server declined signup eligibility or the window closed (code 9); no retry sent'));break
   error=f'Territory War signup rejected by the server (code {failure.code}); no retry sent';results.append(dict(activity='Territory War signup',status='rejected',mapId=row['mapId'],reason=error));break
  except Exception:
   error='Territory War signup could not be confirmed; stopped without retrying';results.append(dict(activity='Territory War signup',status='unverified',mapId=row['mapId'],reason=error));break
 if not results:results.append(dict(activity='Territory War signup',status='skipped',reason='No current Territory War event is available'))
 return profile,dict(results=results,running=False,error=error)
