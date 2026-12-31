"""Use saved Arena teams and free attempts; never purchase resets or wait through cooldowns.

Arena battle receipts are authoritative for the battle itself, while quest
counters and cooldowns live in the account snapshot. Smart uses its native
receipt projection between attempts; standalone runs refresh the account.
"""
import re
from protocol import decode,first,text,field,RpcError,account_snapshot
from battles import enter_and_report_win
from rewards import RewardTotals
import objectives

_QUEST_PATTERNS={
 1: (
  re.compile(r'(?:Attempt|Win) (?:\d+|a) Squad Arena or Fleet Arena battles?\.?',re.I),
  re.compile(r'(?:Attempt|Win) (?:\d+|a) (?:Squad )?Arena battles?\.?',re.I),
  re.compile(r'Win (?:\d+|a) Arena battles?\.?',re.I),
 ),
 2: (
  re.compile(r'(?:Attempt|Win) (?:\d+|a) Squad Arena or Fleet Arena battles?\.?',re.I),
  re.compile(r'(?:Attempt|Win) (?:\d+|a) Fleet Arena battles?\.?',re.I),
 )
}

def _quest_rows(initial,now,combat):
 """Return native Arena objective/task counters for one combat stream."""
 try: rows=objectives.overview(initial,now,include_daily=True)
 except Exception: return []
 patterns=_QUEST_PATTERNS[combat]
 found=[]
 for quest in rows:
  candidates=[quest,*quest.get('tasks',[])]
  for row in candidates:
   description=row.get('description') or ''
   if any(pattern.fullmatch(description.strip()) for pattern in patterns):
    found.append(dict(id=row.get('id') or quest.get('id'),description=description,
                      current=int(row.get('current') or 0),target=int(row.get('target') or 0),
                      claimed=bool(row.get('claimed'))))
 return found

def _quest_delta(before,after):
 before_by_id={row['id']:row for row in before};changes=[]
 for row in after:
  prior=before_by_id.get(row['id'])
  if prior and row['current']>prior['current']:
   changes.append(dict(id=row['id'],description=row['description'],before=prior['current'],
                       current=row['current'],target=row['target'],delta=row['current']-prior['current']))
 return changes

def availability(initial,profile):
 """Rank, free counters and legacy energy are separate pieces of evidence."""
 from free_rewards import CATALOGUE,seconds
 now=profile['serverTime']
 overview=decode(first(decode(first(initial,87,b'')),4,b''))
 stats={}
 for combat,name,kind in ((1,'squad',2),(2,'fleet',4)):
  key='PVP_'+name.upper()+'_DAILY_BATTLE_CAP'
  aliases={key,'PVP'+name.upper()}
  maximum=CATALOGUE['dailyCaps'].get(key,{}).get('maxActions')
  legacy=next((e.get('current') for e in profile.get('energy',[]) if e.get('type')==kind),None)
  if type(legacy) is not int or legacy<0:legacy=None
  rows=[]
  for raw in initial.get(33,[]):
   cap=decode(raw)
   if text(cap,1) not in aliases:continue
   if any(len(cap.get(tag,[]))>1 for tag in (1,2,4,5)) or type(first(cap,2)) is not int or first(cap,2)<0:
    rows=[(None,None),(None,None)];break
   if first(cap,5,1) not in (0,1) or first(cap,5,1) and (len(cap.get(4,[]))!=1 or first(cap,4)<=0):
    rows=[(None,None),(None,None)];break
   expiry=seconds(first(cap,4))
   if first(cap,5,1) and expiry<=now:
    # Native status FeatureId is PVPSQUAD/PVPFLEET, distinct from the
    # definition's PVP_*_DAILY_BATTLE_CAP. An explicitly expired observed
    # daily status contributes zero uses; missing evidence remains unknown.
    rows.append((0,profile.get('dailyResetAt') if profile.get('dailyResetVerified') else None));continue
   rows.append((first(cap,2),expiry if first(cap,5,1) else None))
  used,reset=rows[0] if len(rows)==1 else (None,None)
  remaining=None if len(rows)>1 else max(0,maximum-used) if used is not None and maximum else legacy
  timers=[];cooldown_known=True
  for raw in initial.get(31,[]):
   timer=decode(raw)
   if text(timer,1) not in aliases:continue
   expiry=first(timer,2)
   if len(timer.get(1,[]))!=1 or len(timer.get(2,[]))!=1 or type(expiry) is not int or expiry<=0:
    cooldown_known=False;break
   timers.append(seconds(expiry))
  if len(timers)>1:cooldown_known=False
  cooldown=timers[0] if cooldown_known and timers and timers[0]>now else None
  rank=first(overview,combat)
  stats[name]=dict(rank=rank if 0<rank<2**31 else None,maximum=maximum,used=used,remaining=remaining,
                   counterKnown=remaining is not None,resetAt=reset or None,cooldownUntil=cooldown,cooldownKnown=cooldown_known)
 return stats

def unavailable_reason(label,stat):
 if not stat['counterKnown']:
  return f"{label} did not return a free-attempt count. No battle was started."
 if stat['remaining']==0:
  return f"{label} has no free attempts left."
 return f"{label} returned a daily limit without a playable battle entry."

def inspect_attempts(session,payload,progress):
 """Read native counter and saved-team evidence without entering a battle."""
 if payload:raise ValueError('Arena inspection takes no battle or purchase options')
 profile=account_snapshot(session)
 own=session.rpc('PlayerRpc','GetPlayerArenaProfile',field(1,text(session._initial,1)))
 caps=[]
 for raw in session._initial.get(33,[]):
  row=decode(raw);identity=text(row,1)
  if 'PVP' in identity or 'ARENA' in identity:caps.append(dict(id=identity,used=first(row,2),purchased=first(row,3),expiresAt=first(row,4),expires=bool(first(row,5,1))))
 return profile,dict(results=[],running=False,error=None,battles=0,crystalsSpent=0,attempts=availability(session._initial,profile),
  nativeCaps=caps,nativeCooldowns=[dict(id=text(decode(raw),1),expiresAt=first(decode(raw),2)) for raw in session._initial.get(31,[])],energyTypes=[row['type'] for row in profile.get('energy',[])],
  teams=[dict(tab=first(decode(raw),1,1),rank=first(decode(raw),2),saved=bool(first(decode(raw),3,b''))) for raw in own.get(5,[])])

def run(session,payload,progress):
 if set(payload)-{'maxBattles'}:raise ValueError('Unknown Arena option')
 maximum=payload.get('maxBattles',5)
 if type(maximum)!=int or not 1<=maximum<=5:raise ValueError('Choose 1–5 free battles per Arena')
 profile=account_snapshot(session);results=[];totals=RewardTotals();error=None
 for combat,label,kind in ((1,'Squad Arena',2),(2,'Fleet Arena',4)):
  stat=availability(session._initial,profile)['fleet' if combat==2 else 'squad']
  if not stat['cooldownKnown'] or stat['cooldownUntil']:
   results.append(dict(activity=label,status='waiting' if stat['cooldownKnown'] else 'blocked',
    reason='Native Arena battle cooldown is active' if stat['cooldownKnown'] else 'Native Arena cooldown could not be read unambiguously',retryAt=stat['cooldownUntil'],attempts=stat));continue
  attempts_left=min(maximum,max(0,stat['remaining'] or 0))
  if attempts_left<=0:
   results.append(dict(activity=label,status='waiting' if stat['remaining']==0 else 'blocked',
                       reason=unavailable_reason(label,stat),retryAt=stat['resetAt'],attempts=stat))
   continue
  quest_before=_quest_rows(session._initial,profile.get('serverTime',0),combat)
  battle_count=0;own=None
  for _ in range(attempts_left):
   if own is None:own=session.rpc('PlayerRpc','GetPlayerArenaProfile',field(1,text(session._initial,1)))
   tab=next((decode(r) for r in own.get(5,[]) if first(decode(r),1,1)==combat),{})
   team=first(tab,3,b'');before=first(tab,2)
   if not team:results.append(dict(activity=label,status='blocked',reason='Save an Arena team in the game first'));break
   matches=session.rpc('MatchMakingRpc','FindPlayer',field(4,combat));opponent=next((decode(r) for r in matches.get(1,[]) if text(decode(r),1)),None)
   if not opponent:results.append(dict(activity=label,status='blocked',reason='No opponent returned'));break
   try:
    _,response=enter_and_report_win(session,field(4,team)+field(7,2)+field(8,text(opponent,1)),2,refresh=False);totals.receive(response)
    battle_count+=1
    # This is the existing receipt-backed projection inside Smart. It does
    # not add an intermediate GetInitialData to the two-snapshot route.
    profile=account_snapshot(session)
    updated=session.rpc('PlayerRpc','GetPlayerArenaProfile',field(1,text(session._initial,1)));after=next((first(decode(r),2) for r in updated.get(5,[]) if first(decode(r),1,1)==combat),before)
    verified=bool(before and after and after<before)
    results.append(dict(activity=label,status='rank improved' if verified else 'unverified',rankBefore=before,rankAfter=after))
    if not verified:error='Arena rank improvement could not be confirmed; stopped without retrying';break
    # The post-battle read is also the next attempt's confirmed team/rank.
    own=updated
    latest=availability(session._initial,profile)['fleet' if combat==2 else 'squad']
    if not latest['cooldownKnown'] or latest['cooldownUntil']:
     results.append(dict(activity=label,status='waiting' if latest['cooldownKnown'] else 'blocked',
      reason='Native Arena battle cooldown is active' if latest['cooldownKnown'] else 'Native Arena cooldown could not be read unambiguously',retryAt=latest['cooldownUntil'],attempts=latest));break
   except RpcError as failure:results.append(dict(activity=label,status='blocked',reason=f'Server code {failure.code}; cooldown or eligibility may apply'));break
   progress(dict(results=list(results),running=True,**totals.snapshot()))
   if error:break
  if battle_count:
   # Use the same confirmed/projected profile for objective counters.
   quest_after=_quest_rows(session._initial,profile.get('serverTime',0),combat)
   changes=_quest_delta(quest_before,quest_after)
   if quest_before:
    results.append(dict(activity=label+' quest counters',status='progress verified' if changes else 'no quest progress',
                        battles=battle_count,progress=changes,
                        reason=None if changes else 'Native Arena win/rank receipt was confirmed, but no matching quest counter advanced'))
    progress(dict(results=list(results),running=True,**totals.snapshot()))
  if error:break
 return profile,dict(results=results,running=False,error=error,**totals.snapshot())
