"""Galactic War uses the current server map, free restart cap and SIM flag."""
import gzip,json
from collections import Counter
from pathlib import Path
import job_control
from protocol import decode,first,text,field,RpcError,ALLOWED_METHODS
from rewards import RewardTotals
from operation_log import emit
with gzip.open(Path(__file__).with_name('war-catalogue.json.gz'),'rt',encoding='utf8') as f:WARS=json.load(f)
with gzip.open(Path(__file__).with_name('free-catalogue.json.gz'),'rt',encoding='utf8') as f:CAPS=json.load(f)['dailyCaps']
ALLOWED_METHODS.update({('BattleRpc','ClaimWarChest'),('BattleRpc','ResetWar')})

def seconds(n):return n/1000 if n>10**12 else n

def war_quotes(initial,now):
 result=[]
 wars=[decode(raw) for raw in initial.get(35,[])]
 counts=Counter(text(w,1) for w in wars)
 caps=[decode(raw) for raw in initial.get(33,[])]
 for war in wars:
  identity=text(war,1);definition=WARS.get(identity,{})
  brackets=[b for b in definition.get('brackets',[]) if b['min']<=first(war,5) and (not b['max'] or first(war,5)<=b['max'])]
  nodes=brackets[0]['nodes'] if len(brackets)==1 else {}
  saved=[decode(n) for n in war.get(2,[])]
  statuses={text(n,1):first(n,3,1) for n in saved}
  known=(bool(nodes) and counts[identity]==1 and len(statuses)==len(saved) and statuses.keys()==nodes.keys()
         and all(len(n.get(1,[]))==1 and len(n.get(3,[]))<=1 and first(n,3,1) in (1,2,3,4,5) for n in saved))
  battles=[n for n,t in nodes.items() if t==1];chests=[n for n,t in nodes.items() if t in (2,3,4)]
  done=sum(statuses.get(n)==5 for n in battles);claimed=sum(statuses.get(n)==5 for n in chests)
  matches=[c for c in caps if text(c,1)=='WAR:'+identity]
  cap=matches[0] if matches else {}
  expiry=seconds(first(cap,4));active=not first(cap,5,1) or expiry>now;used=first(cap,2) if active else 0
  cap_definition=CAPS.get(definition.get('cap'),{});limit=cap_definition.get('maxActions',0)
  valid_cap=(len(matches)<=1 and (not cap or not first(cap,5,1) or expiry>0)
             and 0<=used<limit and cap_definition.get('purchaseCost')==[])
  invalid=bool(first(war,4)) or not known or any(len(war.get(k,[]))>1 for k in (1,4,5,6,7))
  complete=known and all(v==5 for v in statuses.values())
  claimable=[] if invalid else [n for n in chests if statuses.get(n)==4]
  unlocked=first(war,6)==1 and not invalid
  opponent=next((n for n in battles if statuses.get(n)==3),None) if not invalid else None
  result.append(dict(id=identity,battlesCompleted=done,battlesTotal=len(battles),chestsClaimed=claimed,
   chestsTotal=len(chests),claimableChests=claimable,warsCompleted=first(war,7),simUnlocked=unlocked,
   simAvailable=unlocked and done<len(battles),nextBattle=battles.index(opponent)+1 if opponent else None,
   complete=complete,resetAvailable=complete and not invalid and valid_cap,
   resetAt=expiry if active and used>=limit else 0,invalid=invalid,known=known))
 return result

def _current(initial,profile,identity):
 rows=[w for w in war_quotes(initial,profile['serverTime']) if w['id']==identity]
 if len(rows)==1 and rows[0]['known'] and not rows[0]['invalid']:return rows[0]

def _crystals(profile):
 return next((c['quantity'] for c in profile.get('currencies',[]) if c['type']==2),0)

def _held(session):
 return getattr(session,'_galactic_war_pending',None) or getattr(session,'_galactic_war_final_rosters',None)

def _expect(session,w):
 local=getattr(session,'_smart_snapshot',None)
 if local is not None:
  local.war_expected=(w['id'],w['warsCompleted'],w['battlesCompleted'],w['chestsClaimed'])

def reconcile(session,profile):
 import galactic_war_combat
 galactic_war_combat.reconcile(session,profile)
 expected=getattr(getattr(session,'_smart_snapshot',None),'war_expected',None)
 if not expected:return
 identity,wins,battles,chests=expected
 w=_current(session._initial,profile,identity)
 if (not w or w['warsCompleted']<wins or w['battlesCompleted']!=battles or w['chestsClaimed']<chests):
  raise RuntimeError('Galactic War progress did not match the final account update. No action was retried.')

def waiting_reason(w):
 if w['complete']:return 'Today’s free restart has been used' if w['resetAt'] else 'No free restart is available'
 if w['battlesCompleted']==w['battlesTotal']:return 'Waiting for the remaining chest to become claimable'
 node=f"Battle {w['nextBattle']} of {w['battlesTotal']}" if w['nextBattle'] else 'The next Galactic War opponent'
 return f"{node} is ready for supported battles. The game has not enabled SIM for this war."

def execute(session,payload,progress,mode):
 if set(payload)-{'warId','maxBattles'} or not isinstance(payload.get('warId'),str):raise ValueError('A current warId is required')
 maximum=payload.get('maxBattles',24)
 if type(maximum) is not int or not 1<=maximum<=24:raise ValueError('Choose 1–24 Galactic War battles')
 if mode not in ('restart','claim','sim','run'):raise ValueError('Unknown Galactic War action')
 profile=session.account();identity=payload['warId']
 return _advance(session,profile,identity,progress,mode,max_battles=maximum)

def _advance(session,profile,identity,progress,mode,*,max_battles=24):
 """One pass can finish a carried war and use at most one free restart."""
 w=_current(session._initial,profile,identity)
 if not w:raise ValueError('This Galactic War is unavailable')
 if _held(session):raise ValueError('The previous Galactic War battle needs an account update first')
 import galactic_war_combat
 galactic_war_combat.admission(session,profile,identity)
 if mode=='restart' and not w['resetAvailable']:raise ValueError('A completed war and an available daily restart are required')
 if mode=='sim' and not w['simAvailable']:raise ValueError('The server has not enabled simulation for the remaining battles')
 rows=[];totals=RewardTotals();error=None;restarts=sims=battles=0;crystals=0
 if mode=='daily':max_battles=1
 def report(running):
  return dict(warId=identity,results=list(rows),running=running,error=error,sims=sims,
              restarts=restarts,battles=battles,crystalsSpent=crystals,**totals.snapshot())
 # Each successful action must change the returned server state. Two maps
 # can contain at most two SIMs, one reset and two sets of chests.
 for _ in range(2*(w['chestsTotal']+w['battlesTotal'])+4):
  job_control.checkpoint()
  if w['claimableChests'] and mode!='restart':
   node=w['claimableChests'][0];method='ClaimWarChest';request=field(1,identity)
   row=dict(activity='Claim Galactic War chest')
  elif (mode in ('run','restart','daily') and w['resetAvailable'] and not restarts and (mode!='daily' or not sims)
        and not (battles and getattr(session,'_smart_snapshot',None) is not None)):
   method='ResetWar';request=field(1,identity);row=dict(activity='Restart Galactic War')
  elif mode in ('run','sim','daily') and w['simAvailable'] and (mode=='run' or not sims):
   count=w['battlesTotal']-w['battlesCompleted']
   method='RedeemGrindTicketsMulti';request=field(1,field(2,count)+field(3,identity))+field(2,3)
   row=dict(activity='Sim Galactic War',battles=count)
  elif mode in ('run','daily') and w['nextBattle'] and not w['simUnlocked'] and battles<max_battles:
   import galactic_war_combat
   before=_crystals(profile)
   try:profile,row,response,error=galactic_war_combat.attempt(session,profile)
   except ValueError as failure:
    from galactic_war_journal import PendingAttempt
    if isinstance(failure,PendingAttempt):
     error=str(failure)
     local=getattr(session,'_smart_snapshot',None)
     if local is not None:local.unavailable(error)
    rows.append(dict(activity='Galactic War',status='blocked',reason=f"Battle {w['nextBattle']}: {failure}"));break
   battles+=int(row.get('entryAccepted',False));totals.receive(response)
   crystals+=max(0,before-_crystals(profile))
   if crystals:error='Galactic War unexpectedly reduced crystals; stopped for review'
   rows.append(row)
   if error:
    local=getattr(session,'_smart_snapshot',None)
    if local is not None and row.get('entryAccepted'):local.unavailable(error)
    break
   w=_current(session._initial,profile,identity)
   if not w:error='The Galactic War map changed after battle confirmation';break
   _expect(session,w);progress(report(True))
   emit(f"Galactic War battle · {w['battlesCompleted']}/{w['battlesTotal']} confirmed by native progress",'success')
   continue
  else:break
  before=_crystals(profile);ally=profile.get('allyCode')
  try:
   response=session.rpc('BattleRpc',method,request)
   if method!='ResetWar':totals.receive({1:response.get(2,[])})
   profile=session.account()
   after=_current(session._initial,profile,identity)
   crystals+=max(0,before-_crystals(profile))
   verified=bool(after and after['battlesTotal']==w['battlesTotal'] and not crystals
                 and (not ally or profile.get('allyCode')==ally) and after['warsCompleted']>=w['warsCompleted'])
   if method=='ClaimWarChest':
    verified=(verified and node not in after['claimableChests'] and after['chestsClaimed']==w['chestsClaimed']+1
              and after['battlesCompleted']==w['battlesCompleted'])
   elif method=='ResetWar':
    verified=(verified and after['battlesCompleted']==0 and after['chestsClaimed']==0 and not after['complete']
              and (after['nextBattle'] or after['simAvailable']))
    if verified:restarts+=1
   else:
    verified=(verified and after['battlesCompleted']==w['battlesCompleted']+count
              and after['chestsClaimed']>=w['chestsClaimed'])
    if verified:sims+=count;row['sims']=count
   if not verified:error='Galactic War progress or cost did not match the requested action. Stopped without retrying.'
  except RpcError as failure:error=f'Galactic War request rejected by the server (code {failure.code}).'
  except Exception:error='A Galactic War request could not be confirmed. Stopped without retrying.'
  if error:
   rows.append(dict(row,status='unverified',reason=error));break
  w=after;_expect(session,w)
  row.update(status='claimed' if method=='ClaimWarChest' else 'completed',
             battlesCompleted=w['battlesCompleted'],chestsClaimed=w['chestsClaimed'])
  rows.append(row)
  emit(f"{row['activity']} · {w['battlesCompleted']}/{w['battlesTotal']} battles · {w['chestsClaimed']}/{w['chestsTotal']} chests",'success')
  progress(report(True))
  if mode=='restart':break
 if mode=='run' and not error and (not rows or not w['complete']):
  reason=waiting_reason(w)
  rows.append(dict(activity='Galactic War',status='complete' if w['complete'] else 'waiting',reason=reason,
                   battlesCompleted=w['battlesCompleted'],battlesTotal=w['battlesTotal']))
  emit(f"Galactic War · {w['battlesCompleted']}/{w['battlesTotal']} · {reason}")
 return profile,report(False)

def automatic(session,progress,*,include_daily=False,daily_only=False):
 """Treat the daily counter and the map as independent server facts."""
 from activities import remaining
 profile=session.account()
 def daily_due():return include_daily and remaining(profile,'complete_galactic_war')>0
 if daily_only and not daily_due():return profile,dict(results=[],running=False,error=None)
 from galactic_war_bootstrap import start
 profile,opened=start(session,profile) if daily_due() else (profile,[])
 wars=war_quotes(session._initial,profile['serverTime'])
 if len(wars)!=1 or wars[0]['invalid'] or _held(session):
  reason=('No Galactic War map is open yet. Smart Complete checks again on each run.' if not wars
          else 'The current Galactic War needs a fresh, unambiguous account update.')
  return profile,dict(results=[dict(activity='Galactic War',status='waiting',reason=reason)],running=False,error=None)
 identity=wars[0]['id']
 profile,result=_advance(session,profile,identity,progress,'daily' if daily_only else 'run')
 result['results']=opened+result['results']
 if result['error'] or not daily_due():return profile,result
 result['results'].append(dict(activity='Galactic War daily',status='incomplete',
                               reason='The game has not confirmed Galactic War daily credit'))
 return profile,result
