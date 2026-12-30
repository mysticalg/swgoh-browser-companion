"""Guild territory deployment previews. Commit only the reviewed, unchanged roster and target."""
import gzip,json,secrets,time
from pathlib import Path
from protocol import decode,first,text,field,ALLOWED_METHODS,RpcError,finish_snapshot
from operation_log import emit
from free_rewards import seconds
from inbox import localize
from events import UNITS,eligible_unit,fleet_squad,legacy_entry
from rewards import item_name
with gzip.open(Path(__file__).with_name('territory-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
with Path(__file__).with_name('territory-map-alignments.json').open(encoding='utf-8') as f:_alignments=json.load(f)
for _identity,_alignment in _alignments['maps'].items():
 if _identity in DATA['tb']:DATA['tb'][_identity]['alignment']=_alignment
ALLOWED_METHODS.update({('TerritoryRpc','GetTerritoryMapStatuses'),('TerritoryRpc','DeployUnits')})
MIN_TB_PLAYER_LEVEL=65 # Native GameConstants +0xE90, initializer RVA 0x125CD60: 0x41.
def alignment(meta):return 2 if 'alignment_light' in meta.get('categories',[]) else 3 if 'alignment_dark' in meta.get('categories',[]) else 1

def zone_alignment(definition,zone):
 parent=definition.get('alignment',1);child=zone.get('alignment',1)
 if parent not in (1,2,3) or child not in (1,2,3) or parent!=1 and child!=1 and parent!=child:
  raise ValueError('Conflicting native territory alignment restrictions')
 return child if child!=1 else parent

def scan(session,modes=('tb','tw')):
 profile=session.account();events=session.rpc('BattleRpc','GetEvents');instances={};unlocked=set()
 for raw in events.get(1,[]):
  event=decode(raw)
  for r in event.get(10,[]):
   instance=decode(r);identity=text(event,1)+':'+text(instance,1);instances[identity]=instance
   if first(event,12,1)==2:unlocked.add(identity)
 maps=[];raw_maps={};unavailable={}
 for mode,kind,key in (('tb',9,1),('tw',8,3)):
  if mode not in modes:continue
  try:response=session.rpc('TerritoryRpc','GetTerritoryMapStatuses',field(1,kind))
  except RpcError as failure:
   # Code 9 means this account has no map available for this territory-mode
   # request. It is a read-only lookup, so skip the mode without aborting Smart.
   if failure.code==9:unavailable[mode]=failure.code;continue
   raise
  for raw in response.get(key,[]):
   m=decode(raw);id=text(m,1);definition=DATA[mode].get(text(m,2),{});instance=instances.get(id,{});now=profile['serverTime'];round=first(m,9 if mode=='tb' else 3);end=seconds(first(m,11 if mode=='tb' else 4));joined=bool(first(instance,14));deadline=seconds(first(instance,17))
   available=round>0 and end>now and not first(m,16 if mode=='tb' else 15)
   if mode=='tb':available=available and bool(first(m,17)) and id in unlocked and profile.get('level',0)>=MIN_TB_PLAYER_LEVEL
   else:available=available and joined and deadline>now and not first(m,12)
   player=decode(first(m,8,b''));used={text(decode(r),1) for r in player.get(2,[]) if text(decode(r),2)}
   snapshot={text(decode(r),14) for r in player.get(3,[])} if mode=='tw' else None
   inventory=decode(first(session._initial,5,b''));roster=[]
   for r in inventory.get(1,[]):
    u=decode(r);unitid=text(u,1);base=text(u,2).split(':')[0];meta=UNITS.get(base,{})
    if unitid in used or snapshot is not None and unitid not in snapshot:continue
    if mode=='tb' and not eligible_unit(u,legacy_entry(session._initial,dict(requirements=[]))['requirements']):continue
    roster.append(dict(id=unitid,base=base,name=item_name('character',base),type=meta.get('type'),alignment=alignment(meta),level=first(u,9),stars=first(u,8)))
   zones=[];raw_zones=m.get(5,[]) if mode=='tb' else decode(first(m,6,b'')).get(2,[])
   for r in raw_zones:
    container=decode(r);zone=decode(first(container,5 if mode=='tb' else 1,b''));zoneid=text(zone,1);meta=definition.get('zones',{}).get(zoneid,{})
    command=first(zone,6,1);state=first(zone,2,1);capacity=first(container,2);count=first(container,4)
    reason=None
    if mode=='tb' and profile.get('level',0)<MIN_TB_PLAYER_LEVEL:reason='Territory Battles unlocks at player level 65'
    elif not available:reason='Deployment phase is not open or this account is not participating'
    elif state not in (2,3):reason='Zone is locked or complete'
    elif command==3:reason='Guild officers marked this zone to avoid'
    elif not meta:reason='Zone requirements are not available'
    elif mode=='tw' and count>=capacity:reason='Defense slots are full'
    effective_alignment=zone_alignment(definition,meta)
    zones.append(dict(id=zoneid,name=localize(meta.get('name','')) or zoneid,command={1:'No order',2:'Priority',3:'Avoid'}.get(command,'Unknown'),message=text(zone,5),state=state,score=first(zone,3),combat=meta.get('combat',1),unitType=meta.get('unitType',1),alignment=effective_alignment,capacity=capacity,count=count,available=not reason,reason=reason))
   maps.append(dict(id=id,mode=mode,name=localize(definition.get('name','')) or text(m,2),round=round,endsAt=end,available=available,zones=zones,units=roster))
   raw_maps[id]=(m,definition,used,mode,raw_zones)
 session._territory_scan=raw_maps;session._territory_unavailable=unavailable
 return profile,maps

def build_plan(session,payload,snapshot=None):
 if set(payload)-{'mapId','zoneId','unitIds','allAvailable'}:raise ValueError('Unknown deployment option')
 profile,maps=snapshot if snapshot is not None else scan(session);m=next((m for m in maps if m['id']==payload.get('mapId')),None)
 z=next((z for z in m['zones'] if z['id']==payload.get('zoneId')),None) if m else None
 if not z or not z['available']:raise ValueError(z['reason'] if z else 'Choose a current territory target')
 raw,definition,used,mode,_=session._territory_scan[m['id']];meta=definition['zones'][z['id']];rules=meta.get('rules',{});inventory=decode(first(session._initial,5,b''));owned={u['id']:u for u in m['units']}
 if payload.get('allAvailable'):
  if mode!='tb':raise ValueError('Choose a specific squad for Territory War defense')
  selected=list(owned)
 else:
  selected=payload.get('unitIds',[])
  if not isinstance(selected,list) or not all(isinstance(i,str) for i in selected) or len(selected)!=len(set(selected)):raise ValueError('Choose distinct roster units')
 if not selected or any(i not in owned for i in selected):raise ValueError('Selected units are unavailable or already deployed')
 raw_units={text(decode(r),1):decode(r) for r in inventory.get(1,[])};eligible=[]
 for id in selected:
  u=owned[id];base=u['base'];unit_type=UNITS.get(base,{}).get('type');side=alignment(UNITS.get(base,{}))
  if mode=='tb':
   if not eligible_unit(raw_units[id],legacy_entry(session._initial,dict(requirements=[]))['requirements']):
    if payload.get('allAvailable'):continue
    raise ValueError('A selected unit belongs to the active Era roster and is unavailable for this deployment')
   required_alignment=zone_alignment(definition,meta)
   accepted=(meta.get('unitType')==3 or unit_type==meta.get('combat',1)) and (required_alignment==1 or side==required_alignment)
   if payload.get('allAvailable') and not accepted:continue
   if not accepted:raise ValueError('A selected unit does not meet this deployment zone type or alignment')
  elif not eligible_unit(raw_units[id],[rules],commander=UNITS.get(base,{}).get('capital',False)):raise ValueError('A selected unit does not meet this defense requirement')
  eligible.append(id)
 if not eligible:raise ValueError('No eligible undeployed units for this target')
 if len(eligible)>meta.get('maxUnits',2147483647):raise ValueError('Selected roster exceeds the zone deployment limit')
 command=next(first(decode(first(decode(r),5 if mode=='tb' else 1,b'')),6,1) for r in session._territory_scan[m['id']][4] if text(decode(first(decode(r),5 if mode=='tb' else 1,b'')),1)==z['id'])
 request=field(1,m['id'])+field(2,z['id'])+field(5,9 if mode=='tb' else 8)+field(7,command)
 if mode=='tb':request+=b''.join(field(4,field(1,id)) for id in eligible)
 else:
  if z['combat']==1:
   if any(owned[id]['type']!=1 for id in eligible) or not max(1,rules.get('minimumRequiredUnitQuantity',1))<=len(eligible)<=rules.get('maximumAllowedUnitQuantity',5):raise ValueError('Choose the required number of characters; first selected unit is the leader')
   squad=b''.join(field(1,field(1,id)+field(2,text(raw_units[id],2))+field(3,i)+field(12,2 if i==0 else 1)) for i,id in enumerate(eligible))+field(4,54)
  else:
   filtered=dict(session._initial);filtered[5]=[b''.join(field(k,v) for k,vs in inventory.items() for v in ([r for r in vs if text(decode(r),1) in eligible or UNITS.get(text(decode(r),2).split(':')[0],{}).get('type')==1] if k==1 else vs))]
   squad=fleet_squad(filtered,[rules],54)
   if not squad:raise ValueError('Choose a legal fleet including its capital ship, required ships and crew')
  request+=field(6,squad)
 public=dict(mapId=m['id'],zoneId=z['id'],mapName=m['name'],zoneName=z['name'],mode=mode,round=m['round'],command=z['command'],message=z['message'],units=[owned[id] for id in eligible],count=len(eligible),minimumGp=rules.get('minimumGalacticPower',0),note='Deployment commits these units for this event. Territory War GP and snapshot requirements are checked by the game server.')
 return profile,public,request

def execute(session,payload,progress,mode):
 if mode=='scan':
  if payload:raise ValueError('Scan does not accept options')
  profile,maps=scan(session);return profile,dict(maps=maps,results=[],running=False)
 if mode=='preview':
  profile,plan,request=build_plan(session,payload);token=secrets.token_urlsafe(18);session._territory_plan=dict(token=token,expires=time.time()+300,payload=dict(payload),plan=plan,request=request)
  return profile,dict(plan=plan,token=token,results=[],running=False)
 if mode!='deploy' or set(payload)!={'token'}:raise ValueError('Preview a target and roster before deploying')
 saved=getattr(session,'_territory_plan',None)
 if not saved or saved['token']!=payload['token'] or saved['expires']<time.time():raise ValueError('Deployment preview expired; create a fresh preview')
 profile,plan,request=build_plan(session,saved['payload'])
 if request!=saved['request'] or plan!=saved['plan']:raise ValueError('Target, guild orders or roster changed; review a new preview')
 session._territory_plan=None
 return _deploy(session,profile,plan,request)

def _deploy(session,profile,plan,request,refresh=None):
 try:
  session.rpc('TerritoryRpc','DeployUnits',request);profile,maps=(refresh or scan)(session)
  ids={u['id'] for u in plan['units']};raw=session._territory_scan.get(plan['mapId']);player=decode(first(raw[0],8,b'')) if raw else {}
  confirmed={text(decode(r),1) for r in player.get(2,[]) if text(decode(r),2)==plan['zoneId']};verified=ids<=confirmed
  return profile,dict(plan=plan,maps=maps,results=[dict(activity=plan['zoneName'],status='deployed' if verified else 'unverified',count=plan['count'])],running=False,error=None if verified else 'Deployment could not be confirmed; stopped without retrying')
 except RpcError as failure:return profile,dict(plan=plan,results=[],running=False,error=f'Deployment rejected by the game server (code {failure.code}); no automatic retry')

def auto_deploy_tb(session,payload,progress):
 """Deploy once per fresh eligible target; never modify Territory War defense."""
 if payload:raise ValueError('Automatic TB deployment does not accept target overrides')
 profile,maps=scan(session,modes=('tb',));results=[];attempted=set();error=None
 if type(profile.get('level')) is int and profile['level']<MIN_TB_PLAYER_LEVEL:
  return finish_snapshot(session,profile),dict(results=[dict(activity='Territory Battles deployment',status='skipped',reason='Territory Battles unlocks at player level 65')],running=False,error=None)
 for _ in range(40):
  choices=[]
  for m in maps:
   if m['mode']!='tb':continue
   eligible=[]
   for z in m['zones']:
    if not z['available'] or (m['id'],z['id']) in attempted:continue
    units=[u['id'] for u in m['units'] if (z['unitType']==3 or u['type']==z['combat']) and (z['alignment']==1 or u['alignment']==z['alignment'])]
    if units:eligible.append((z,units))
   priorities=[item for item in eligible if item[0]['command']=='Priority']
   for z,units in priorities or eligible:choices.append((m,z,units))
  if not choices:break
  # No-order zones are an automatic fallback, not a reason to leave the
  # roster unused. Concentrate on an already-scoring zone; break ties by the
  # stable native zone ID. A fresh status and officer order are read after
  # every deployment. Avoid/closed targets never enter choices.
  m,z,units=sorted(choices,key=lambda item:(item[0]['id'],item[1]['command']!='Priority',-item[1].get('score',0),item[1]['id']))[0];attempted.add((m['id'],z['id']))
  meta=session._territory_scan[m['id']][1]['zones'][z['id']];units=units[:meta.get('maxUnits',2147483647)]
  profile,plan,request=build_plan(session,dict(mapId=m['id'],zoneId=z['id'],unitIds=units),snapshot=(profile,maps))
  emit(f"TB deployment · {plan['zoneName']}: {plan['count']} units · {plan['command']}")
  profile,value=_deploy(session,profile,plan,request,refresh=lambda s:scan(s,modes=('tb',)))
  results.extend(value['results']);error=value.get('error');maps=value.get('maps',maps)
  emit(f"Guild TB deployment · {plan['zoneName']}: "+(f"verified · {plan['count']} units" if not error else error),'warning' if error else 'success')
  progress(dict(current='Territory Battles deployment',results=list(results),running=True,error=error))
  if error:break
 if not results:
  code=getattr(session,'_territory_unavailable',{}).get('tb')
  reason=f'No Territory Battles deployment map is available to this account (server code {code})' if code else 'No eligible undeployed units or currently open deployment target'
  results.append(dict(activity='Territory Battles deployment',status='skipped',reason=reason))
 return finish_snapshot(session,profile),dict(results=results,running=False,error=error)
