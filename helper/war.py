"""Galactic War actions derived from fresh server state and native request schemas."""
import gzip,json
from pathlib import Path
from protocol import decode,first,text,field,RpcError,ALLOWED_METHODS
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
