"""Galactic War actions derived from fresh server state and native request schemas."""
import gzip,json
from pathlib import Path
from protocol import decode,first,text,field,RpcError,ALLOWED_METHODS,account_snapshot,finish_snapshot
from rewards import RewardTotals
with gzip.open(Path(__file__).with_name('war-catalogue.json.gz'),'rt',encoding='utf8') as f:WARS=json.load(f)
with gzip.open(Path(__file__).with_name('free-catalogue.json.gz'),'rt',encoding='utf8') as f:CAPS=json.load(f)['dailyCaps']
ALLOWED_METHODS.update({('BattleRpc','ClaimWarChest'),('BattleRpc','ResetWar')})

def seconds(n):return n/1000 if n>10**12 else n

def war_quotes(initial,now):
 result=[]
 for raw in initial.get(35,[]):
  war=decode(raw);id=text(war,1);definition=WARS.get(id,{})
  bracket=next((b for b in definition.get('brackets',[]) if b['min']<=first(war,5) and (not b['max'] or first(war,5)<=b['max'])),{})
  nodes=bracket.get('nodes',{});statuses={text(decode(n),1):first(decode(n),3,1) for n in war.get(2,[])}
  battles=[n for n,t in nodes.items() if t==1];chests=[n for n,t in nodes.items() if t in (2,3,4)]
  done=sum(statuses.get(n)==5 for n in battles);chests_done=sum(statuses.get(n)==5 for n in chests);claimable=[n for n in chests if statuses.get(n)==4]
  cap=next((decode(c) for c in initial.get(33,[]) if text(decode(c),1)=='WAR:'+id),{})
  expiry=seconds(first(cap,4));active=not first(cap,5,1) or expiry>now;used=first(cap,2) if active else 0
  cap_definition=CAPS.get(definition.get('cap'),{});limit=cap_definition.get('maxActions',0);invalid=bool(first(war,4));complete=bool(nodes) and all(statuses.get(n)==5 for n in nodes)
  result.append(dict(id=id,battlesCompleted=done,battlesTotal=len(battles),chestsClaimed=chests_done,chestsTotal=len(chests),claimableChests=claimable,warsCompleted=first(war,7),simAvailable=bool(first(war,6)) and not invalid and done<len(battles),complete=complete,resetAvailable=complete and not invalid and limit>used and not cap_definition.get('purchaseCost'),resetAt=expiry if active and used>=limit else 0,invalid=invalid,known=bool(nodes)))
 return result

def execute(session,payload,progress,mode):
 if set(payload)-{'warId'} or not isinstance(payload.get('warId'),str):raise ValueError('A current warId is required')
 profile=session.account();id=payload['warId'];rows=[];totals=RewardTotals();error=None
 def current():return next((w for w in war_quotes(session._initial,profile['serverTime']) if w['id']==id),None)
 war=current()
 if not war or not war['known'] or war['invalid']:raise ValueError('This Galactic War is unavailable')
 try:
  if mode=='restart':
   if not war['resetAvailable']:raise ValueError('A completed war and an available daily restart are required')
   session.rpc('BattleRpc','ResetWar',field(1,id));profile=session.account();after=current()
   verified=bool(after) and not after['complete'] and after['battlesCompleted']<war['battlesCompleted']
   rows.append(dict(activity='Restart Galactic War',status='completed' if verified else 'unverified'))
  elif mode=='sim':
   if not war['simAvailable']:raise ValueError('The server has not enabled simulation for the remaining battles')
   count=war['battlesTotal']-war['battlesCompleted']
   # Native WarDefID is carried in RedeemGrindTicketsRequest.event_id, with type WAR.
   response=session.rpc('BattleRpc','RedeemGrindTicketsMulti',field(1,field(2,count)+field(3,id))+field(2,3));totals.receive({1:response.get(2,[])});profile=session.account();after=current()
   verified=bool(after) and after['battlesCompleted']>war['battlesCompleted']
   rows.append(dict(activity='Sim Galactic War',battles=count,status='completed' if verified else 'unverified'))
  elif mode!='claim':raise ValueError('Unknown Galactic War action')
  if mode in ('claim','sim'):
   for _ in range(24):
    war=current()
    if not war or not war['claimableChests']:break
    node=war['claimableChests'][0];response=session.rpc('BattleRpc','ClaimWarChest',field(1,id));totals.receive({1:response.get(2,[])});profile=session.account();after=current()
    verified=bool(after) and node not in after['claimableChests'] and after['chestsClaimed']>war['chestsClaimed']
    rows.append(dict(activity='Claim Galactic War chest',status='claimed' if verified else 'unverified'));progress(dict(warId=id,results=list(rows),running=True,**totals.snapshot()))
    if not verified:break
 except RpcError as failure:error=f'Galactic War request rejected by the server (code {failure.code}).'
 except ValueError:raise
 except Exception:error='A Galactic War request could not be confirmed. Stopped without retrying.'
 return profile,dict(warId=id,results=rows,running=False,error=error,**totals.snapshot())


def battle_context(initial,war_id):
 """Current native node states and persistent roster; no synthetic unlocks."""
 war=next((decode(raw) for raw in initial.get(35,[]) if text(decode(raw),1)==war_id),None)
 if war is None or first(war,4):return None
 definition=WARS.get(war_id,{})
 bracket=next((row for row in definition.get('brackets',[]) if row['min']<=first(war,5) and (not row['max'] or first(war,5)<=row['max'])),{})
 nodes=bracket.get('nodes',{})
 if not nodes:return None
 return dict(id=war_id,kinds=nodes,statuses={text(decode(raw),1):first(decode(raw),3,1) for raw in war.get(2,[]) if text(decode(raw),1) in nodes},roster={text(decode(raw),1):decode(raw) for raw in war.get(3,[]) if text(decode(raw),1)})


def apply_war_receipt(context,raw):
 """WarStatus is a partial update, not the differently tagged initial War."""
 import copy
 status=decode(raw)
 if text(status,1)!=context['id']:return None
 updated=copy.deepcopy(context);seen=set()
 for raw_node in status.get(3,[]):
  node=decode(raw_node);id=text(node,1);value=first(node,2,1)
  if id not in context['kinds'] or id in seen or value not in (1,2,3,4,5):return None
  if context['statuses'].get(id)==5 and value!=5:return None
  seen.add(id);updated['statuses'][id]=value
 for raw_unit in status.get(2,[]):
  unit=decode(raw_unit);id=text(unit,1)
  if not id:return None
  updated['roster'][id]=unit
 return updated


def war_squad(initial,context):
 import math
 from events import UNITS,legacy_entry,eligible_unit,owned_character_cell
 rules=legacy_entry(initial,{'requirements':[]})['requirements'];candidates=[]
 for raw in decode(first(initial,5,b'')).get(1,[]):
  unit=decode(raw);id=text(unit,1);base=text(unit,2).split(':')[0]
  if not id or UNITS.get(base,{}).get('type')!=1 or not eligible_unit(unit,rules):continue
  state=context['roster'].get(id,{})
  if first(state,12):continue
  if 5 in state:
   try:health=float(text(state,5))
   except ValueError:continue
   if not math.isfinite(health) or health<=0:continue
  elif 8 in state and first(state,8)<=0:continue
  candidates.append(unit)
 candidates.sort(key=lambda unit:(first(unit,9),first(unit,19),first(unit,8)),reverse=True)
 if not candidates:return None
 return b''.join(field(1,owned_character_cell(unit,slot)) for slot,unit in enumerate(candidates[:5]))+field(4,8)


def war_win_payload(data,squad,context):
 from battles import win_payload
 request=decode(win_payload(data,3,3));state=first(request,2)
 for raw in decode(squad).get(1,[]):
  id=text(decode(raw),1);prior=context['roster'].get(id,{})
  unit=field(1,id)+field(5,text(prior,5) if 5 in prior else '100')+field(12,0)+field(15,1)
  # Carry known starting health/protection/turn/cooldown values. A reported
  # no-casualty win must not restore a wounded persistent roster to full HP.
  for tag in (6,8,9,10,11,13,16):
   for value in prior.get(tag,[]):unit+=field(tag,value)
  state+=field(6,unit)+field(7,unit)
 return b''.join(field(tag,state if tag==2 else value) for tag,values in request.items() for value in values)


def run(session,payload,progress):
 """Bounded native WAR entries, confirmed by WarStatus and one final read."""
 if set(payload)-{'warId','maxBattles'} or not isinstance(payload.get('warId'),str):raise ValueError('A current warId is required')
 maximum=payload.get('maxBattles',12)
 if type(maximum)!=int or not 1<=maximum<=12:raise ValueError('Choose 1–12 Galactic War battles')
 from job_control import checkpoint
 from operation_log import emit
 profile=account_snapshot(session);id=payload['warId'];context=battle_context(session._initial,id)
 if context is None:raise ValueError('This Galactic War is unavailable')
 rows=[];totals=RewardTotals();error=None;played=0;confirmed=[];claims=0;wrote=False
 def observe():progress(dict(warId=id,results=list(rows),battles=played,running=True,**totals.snapshot()))
 def refreshed():
  nonlocal profile
  profile=account_snapshot(session)
  return battle_context(session._initial,id)
 try:
  while played<maximum or any(context['kinds'][node] in (2,3,4) and value==4 for node,value in context['statuses'].items()):
   checkpoint()
   chest=next((node for node,value in context['statuses'].items() if context['kinds'][node] in (2,3,4) and value==4),None)
   if chest:
    if claims>=24:break
    wrote=True;response=session.rpc('BattleRpc','ClaimWarChest',field(1,id));claims+=1;totals.receive({1:response.get(2,[])})
    gained=RewardTotals();gained.receive({1:response.get(2,[])})
    after=apply_war_receipt(context,first(response,4,b'')) if response.get(4) else None
    if after is None or after['statuses'].get(chest)!=5:after=refreshed()
    verified=after is not None and after['statuses'].get(chest)==5
    rows.append(dict(activity='Claim Galactic War chest',nodeId=chest,status='claimed' if verified else 'unverified'))
    if not verified:error='Galactic War chest was not confirmed; stopped without retrying';break
    context=after;emit('Galactic War chest claimed · '+chest,'success',gained.snapshot().get('rewards',[]),'Rewards');observe();continue
   if played>=maximum:break
   node=next((node for node,value in context['statuses'].items() if context['kinds'][node]==1 and value==3),None)
   if node is None:break
   squad=war_squad(session._initial,context)
   if not squad:
    rows.append(dict(activity='Galactic War battle',nodeId=node,status='blocked',reason='No surviving eligible ordinary characters are available'));break
   emit('Galactic War battle · '+node+' · using surviving owned characters','info',category='Battles')
   wrote=True;start=session.rpc('BattleRpc','BattleStart',field(4,squad)+field(6,node)+field(7,3));data=first(start,1,b'')
   if not data:raise RuntimeError('Galactic War entry returned no battle data')
   response=session.rpc('BattleRpc','BattleFinish',war_win_payload(data,squad,context));played+=1;totals.receive(response)
   after=apply_war_receipt(context,first(response,17,b'')) if response.get(17) else None
   if after is None or after['statuses'].get(node)!=5:after=refreshed()
   verified=after is not None and after['statuses'].get(node)==5
   rows.append(dict(activity='Galactic War battle',nodeId=node,status='completed' if verified else 'unverified'))
   if not verified:error='Galactic War node did not advance; stopped without retrying';break
   confirmed.append(node);context=after;emit('Galactic War node completed · '+node,'success',category='Battles');observe()
 except RpcError as failure:error=f'Galactic War request rejected by the server (code {failure.code}); stopped without retrying'
 except Exception as failure:error=f'Galactic War request could not be confirmed ({type(failure).__name__}); stopped without retrying'
 if wrote:
  profile=account_snapshot(session);fresh=battle_context(session._initial,id)
  if confirmed and (fresh is None or any(fresh['statuses'].get(node)!=5 for node in confirmed)):
   error='Galactic War batch did not match the saved server nodes; stopped without retrying'
 return finish_snapshot(session,profile),dict(warId=id,results=rows,battles=played,running=False,error=error,**totals.snapshot())
