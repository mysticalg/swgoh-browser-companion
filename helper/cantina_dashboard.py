"""Read-only native account/event/guild projections for the Cantina tables."""
import copy,json,re,threading,time
from types import SimpleNamespace
import runtime_config
from protocol import decode,first,text,field,native_session,account_snapshot,energy_snapshot

_path=runtime_config.data_directory()/'cantina-dashboard-v1.json'
_lock=globals().get('_lock') or threading.RLock()
_mission_index=None
_mission_owner=None


def load():
 try:
  value=json.loads(_path.read_text(encoding='utf8'))
  if value.get('schema')==1 and isinstance(value.get('accounts'),dict) and isinstance(value.get('guilds'),dict):return value
 except (OSError,ValueError,AttributeError):pass
 return dict(schema=1,accounts={},guilds={})


def save(value):
 _path.parent.mkdir(parents=True,exist_ok=True);temp=_path.with_suffix('.tmp')
 temp.write_text(json.dumps(value,separators=(',',':')),encoding='utf8');temp.replace(_path)


def identity(initial):
 value=str(first(decode(first(initial,2,b'')),19,''))
 return value if re.fullmatch(r'\d{9}',value) else None


def profile_for(initial,now):
 player=decode(first(initial,2,b''));inventory=decode(first(initial,5,b''))
 return dict(allyCode=identity(initial),name=text(player,7),level=first(player,3),serverTime=now,
  currencies=[dict(type=first(decode(raw),1,1),quantity=first(decode(raw),2)) for raw in inventory.get(9,[])],
  energy=[energy_snapshot(raw,now) for raw in player.get(4,[])])


def overcharge_summary(initial,now):
 import era_overcharge
 definition=era_overcharge.definition(initial,now)
 if definition is None:return dict(pointsPerUnit=None,units=[])
 status=era_overcharge._status(initial);allowance=min(era_overcharge._int(status,7),definition['maxPoints'])
 records={loaned:era_overcharge._records(status,loaned) for loaned in (False,True)}
 return dict(pointsPerUnit=allowance,units=[dict(base=base,loaned=loaned,applied=records[loaned].get(base,{}).get('applied',0),
  allowance=allowance,unallocated=max(0,allowance-records[loaned].get(base,{}).get('applied',0))) for base,loaned in era_overcharge.targets(initial,definition,now)])


def snapshot(initial,profile):
 import arena,era_arena,coliseum_roster,guild,questera,era_overcharge,era_progression,events
 now=profile['serverTime'];player=decode(first(initial,2,b''));era=decode(first(initial,84,b''))
 raw_guild=decode(first(initial,40,b''));guild_profile=decode(first(raw_guild,1,b''))
 code=identity(initial)
 if code!=str(profile.get('allyCode') or ''):raise ValueError('Cantina snapshot account identity changed')
 resources=profile_for(initial,now);resources.update({k:profile[k] for k in ('level','name') if k in profile})
 points=first(era,7);era_id,levels=questera.levels(initial)
 owned=[decode(raw) for raw in decode(first(initial,5,b'')).get(1,[])]
 fallback=next((text(unit,2).split(':')[0] for unit in owned if events.UNITS.get(text(unit,2).split(':')[0],{}).get('type')==1),None)
 return dict(allyCode=code,playerId=text(initial,1),name=str(profile.get('name') or text(player,7) or 'Saved account'),
  level=profile.get('level',first(player,3)),portraitId=profile.get('portraitId') or text(decode(first(initial,58,b'')),1),fallbackDefinition=fallback,
  galacticPower=profile.get('highestGalacticPower'),guildId=text(guild_profile,1),guildName=text(guild_profile,2),
  serverTime=now,syncedAt=profile.get('syncedAt',int(time.time())),confirmed=True,
  eraArena=era_arena.status(initial,now),arena=arena.availability(initial,resources),coliseum=coliseum_roster.status(initial,now),
  raids=guild.overview(initial).get('raids',[]),
  currencies=resources['currencies'],energy=resources['energy'],
  era=dict(id=era_id,overchargePoints=points,overcharge=overcharge_summary(initial,now),ownedLevels=levels,loanedLevel=first(era,5),upgradePreview=era_progression.preview(initial,resources)),
  dailies=[{k:r.get(k) for k in ('id','description','current','target','claimed')} for r in profile.get('dailies',[])],
  snapshotRevision=profile.get('snapshotRevision'))


def event_rows(initial,response,now,*,confirmed):
 global _mission_index,_mission_owner
 import events,activities
 from free_rewards import active,seconds
 from inbox import localize
 profile=profile_for(initial,now);plans=events.public_events(events.event_plan(initial,response,profile))
 planned={row['event']:row for row in plans};progress={}
 if _mission_owner is not activities.MISSIONS:
  _mission_index={}
  for key,mission in activities.MISSIONS.items():
   scope=tuple(mission[name] for name in ('campaign','map','node','difficulty'))
   _mission_index.setdefault(scope,[]).append((key,mission))
  _mission_owner=activities.MISSIONS
 for raw in initial.get(62,[]):
  row=decode(raw);progress[activities.mission_key(decode(first(row,1,b'')))]=first(row,2)
 result=[]
 for raw in response.get(1,[]):
  event=decode(raw);event_id=text(event,1)
  instances=[decode(r) for r in event.get(10,[]) if active(first(decode(r),2),first(decode(r),3),now)]
  if not event_id or not instances:continue
  row=planned.get(event_id,{});tiers={};ends=[]
  for instance in instances:
   ends.append(seconds(first(instance,3)));parent=decode(first(instance,7,b''))
   scope=tuple(first(parent,tag) if tag==4 else text(parent,tag) for tag in (1,2,3,4))
   for key,mission in _mission_index.get(scope,[]):
    mask=progress.get(key);stars=mask-4 if mask in (5,6,7) else 0
    usage=events.attempt_usage(initial,mission,now);maximum=events.CATALOGUE['dailyCaps'].get(mission.get('cap'),{}).get('maxActions')
    tiers[key]=dict(id=key,title=localize(mission.get('nameKey','')) or mission['mission'],stars=stars,
     known=mask is not None,unlocked=mask in (3,4,5,6,7),complete=mask==7,used=usage,maximum=maximum,repeatable=events.sim_enabled(mission))
  unlocked=[t for t in tiers.values() if t['unlocked']]
  all_complete=bool(tiers) and all(t['complete'] for t in tiers.values())
  available=bool(row.get('mission')) and row.get('mode') in ('sim','win')
  reason=row.get('reason')
  reward_complete=bool(unlocked) and all(t['complete'] for t in unlocked) and not available and all(
   not t['repeatable'] or t['maximum'] is not None and t['used'] is not None and t['used']>=t['maximum'] for t in unlocked)
  result.append(dict(id=event_id,title=localize(text(event,3)) or event_id,image=text(event,6),icon=text(event,18),marqueePortrait=text(event,44),
   summary=localize(text(event,4)),description=localize(text(event,5)),type=first(event,7,1),location=first(event,17,5),endsAt=min(ends) if ends else None,
   unlocked=first(event,12)==2,complete=all_complete if confirmed and tiers else None,
   unlockedComplete=bool(unlocked) and all(t['complete'] for t in unlocked) if confirmed else None,
   rewardsComplete=reward_complete if confirmed and tiers else None,available=available,reason=reason,
   tiers=list(tiers.values()),nextTier=row.get('missionName'),requirements=row.get('requirements',[]),confirmed=confirmed))
 return result


def note_snapshot(session,profile):
 if not native_session(session) or not getattr(session,'endpoint',None):return
 try:
  initial=session._initial;row=snapshot(initial,profile);code=row['allyCode']
  if getattr(session,'_cantina_dashboard_events',None) is not None:row['events']=event_rows(initial,session._cantina_dashboard_events,profile['serverTime'],confirmed=True)
  with _lock:
   value=load();old=value['accounts'].get(code,{})
   value['accounts'][code]={**old,**row};save(value)
 except (ValueError,TypeError,KeyError,ArithmeticError,OSError):pass


def _standing(raw):
 values=decode(raw)
 if any(len(values.get(tag,[]))>1 for tag in (1,3,5)):raise ValueError('Ambiguous native standing')
 rank,score,tier=(first(values,tag) for tag in (1,3,5))
 if any(type(v) is not int or not 0<=v<2**31 for v in (rank,score,tier)):raise ValueError('Invalid native standing')
 return dict(rank=rank or None,score=score,tier=tier)


def board_rows(response,kind,now):
 from inbox import localize
 result=[]
 for raw in response.get(5,[]):
  board=decode(raw);board_id=text(board,1)
  if not board_id:continue
  players=[]
  for entry in board.get(2,[])[:100]:
   player=decode(entry);uid=text(player,1)
   if not uid or len(player.get(10,[]))!=1:continue
   title_id=text(player,12);title=localize(title_id+'_NAME') if title_id else ''
   if title==title_id+'_NAME':title=''
   players.append(dict(playerId=uid,name=text(player,2),level=first(player,3),portraitId=text(player,14),title=title,
    **_standing(first(player,10))))
  self_status=_standing(first(board,3)) if len(board.get(3,[]))==1 else None
  result.append(dict(id=board_id,type=kind,players=players,self=self_status,checkedAt=now))
 return result


def capture_reply(session,pair,payload,response):
 if not native_session(session) or not getattr(session,'endpoint',None) or not isinstance(response,dict):return
 if pair not in (('BattleRpc','GetEvents'),('TerritoryRpc','GetTerritoryMapStatuses'),('LeaderboardRpc','GetLeaderboard')):return
 try:
  initial=getattr(session,'_initial',{});code=identity(initial)
  if not code:return
  now=int(getattr(session,'server_time',time.time()));changes={}
  if pair==('BattleRpc','GetEvents'):
   session._cantina_dashboard_events=copy.deepcopy(response)
   owner=getattr(session,'_smart_snapshot',None)
   changes['events']=event_rows(initial,response,now,confirmed=owner is None or not owner.dirty)
   changes['eventsCheckedAt']=now
  elif pair==('TerritoryRpc','GetTerritoryMapStatuses'):
   import grand_arena
   changes['grandArena']=grand_arena.overview(response,text(initial,1),now);changes['grandArenaCheckedAt']=now
  else:
   kind=first(decode(payload),5,1)
   if kind not in (10,11,12,13,14,15):return
   boards=board_rows(response,kind,now)
   with _lock:
    value=load();account=value['accounts'].setdefault(code,{})
    account.setdefault('boards',{})[str(kind)]=boards
    if kind==12:
     import coliseum_roster,coliseum_scores
     current=coliseum_roster.status(initial,now)
     account['coliseumStanding']=dict(coliseum_scores._standing(response,current),dayIndex=current.get('dayIndex'),checkedAt=now)
    if kind==15:
     valid=[row for row in boards if row['self'] is not None]
     account['eraArenaStanding']=dict(valid[0]['self'],checkedAt=now) if len(valid)==1 else None
    save(value)
   return
  with _lock:
   value=load();value['accounts'].setdefault(code,{}).update(changes);save(value)
 except (ValueError,TypeError,KeyError,ArithmeticError,OSError):pass


def note_guild(session,management):
 if not management.get('id'):return
 row={k:management.get(k) for k in ('id','name','memberCount','memberMax','guildLevel')}
 row['members']=[{k:m.get(k) for k in ('playerId','name','level','role','memberLevel','galacticPower')} for m in management.get('members',[])][:100]
 row['checkedAt']=int(getattr(session,'server_time',time.time()))
 with _lock:
  value=load();value['guilds'][row['id']]=row;save(value)


def public(state,lock,*,saved=None):
 if saved is None:
  import session_store
  saved=session_store.list_accounts()
 with lock:cached=copy.deepcopy(state.get('_accountInspection',{}))
 with _lock:
  value=load()
  for account in saved:
   code=str(account.get('allyCode') or '');held=cached.get(code)
   if not held:continue
   profile=held['profile']
   if profile.get('pendingReconciliation') or profile.get('snapshotSource')!='account-snapshot':continue
   try:value['accounts'][code]={**value['accounts'].get(code,{}),**snapshot(held['initial'],profile)}
   except (ValueError,KeyError,TypeError,ArithmeticError):continue
  rows=[]
  for account in saved:
   code=str(account.get('allyCode') or '')
   if not re.fullmatch(r'\d{9}',code):continue
   row=value['accounts'].get(code,{})
   rows.append(dict(row,allyCode=code,name=row.get('name') or account.get('name') or 'Saved account',saved=True))
  # The display cache intentionally contains no account aliases or sessions.
  return dict(schema=1,accounts=rows,guilds=list(value['guilds'].values()),generatedAt=int(time.time()))


def refresh(session,payload,progress):
 """Explicit read-only refresh, serialized by the existing account owner."""
 if payload:raise ValueError('The activity overview refresh takes no spending options')
 import events,guild_management
 profile=account_snapshot(session);note_snapshot(session,profile)
 response=session.rpc('BattleRpc','GetEvents');capture_reply(session,('BattleRpc','GetEvents'),b'',response)
 # A missing GameEventType requests the default event family, not Grand Arena.
 request=field(1,10);response=session.rpc('TerritoryRpc','GetTerritoryMapStatuses',request)
 capture_reply(session,('TerritoryRpc','GetTerritoryMapStatuses'),request,response)
 for kind in (15,14,12,11):
  try:
   request=field(1,1)+field(5,kind);response=session.rpc('LeaderboardRpc','GetLeaderboard',request)
   capture_reply(session,('LeaderboardRpc','GetLeaderboard'),request,response)
  except (OSError,RuntimeError,ValueError):continue
 guild_id=text(decode(first(decode(first(session._initial,40,b'')),1,b'')),1)
 with _lock:old=load()['guilds'].get(guild_id,{})
 if guild_id and profile['serverTime']-old.get('checkedAt',0)>300:
  value=guild_management.read_guild(session)
  management=guild_management.member_details(session,value,guild_management.management(session,value),progress)
  note_guild(session,management)
 with _lock:row=load()['accounts'].get(identity(session._initial),{})
 return profile,dict(results=[],error=None,running=False,battles=0,crystalsSpent=0,overviewUpdated=True,
  events=len(row.get('events',[])),grandArena=row.get('grandArena',[]))
