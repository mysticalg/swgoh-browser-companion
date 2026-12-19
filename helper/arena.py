"""Use saved Arena teams and free attempts; never purchase resets or wait through cooldowns.

Arena battle receipts are authoritative for the battle itself, while quest
counters live in the account snapshot.  Keep the fast path by submitting a
batch of free battles without a snapshot after every finish, then take one
snapshot per Arena type and reconcile all matching quest counters together.
"""
import re
from protocol import decode,first,text,field,RpcError
from battles import enter_and_report_win
from farming import energy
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

def run(session,payload,progress):
 if set(payload)-{'maxBattles'}:raise ValueError('Unknown Arena option')
 maximum=payload.get('maxBattles',5)
 if type(maximum)!=int or not 1<=maximum<=5:raise ValueError('Choose 1–5 free battles per Arena')
 profile=session.account();results=[];totals=RewardTotals();error=None
 for combat,label,kind in ((1,'Squad Arena',2),(2,'Fleet Arena',4)):
  attempts_left=min(maximum,max(0,energy(profile,kind)))
  if attempts_left<=0:results.append(dict(activity=label,status='blocked',reason='No free attempts returned'));continue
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
    # BattleStart/BattleFinish are still submitted for every attempt, but the
    # complete account snapshot is deferred until this Arena type's batch is
    # finished.  This avoids a full refresh after every battle.
    profile,response=enter_and_report_win(session,field(4,team)+field(7,2)+field(8,text(opponent,1)),2,refresh=False);totals.receive(response)
    battle_count+=1
    updated=session.rpc('PlayerRpc','GetPlayerArenaProfile',field(1,text(session._initial,1)));after=next((first(decode(r),2) for r in updated.get(5,[]) if first(decode(r),1,1)==combat),before)
    verified=bool(before and after and after<before)
    results.append(dict(activity=label,status='rank improved' if verified else 'unverified',rankBefore=before,rankAfter=after))
    if not verified:error='Arena rank improvement could not be confirmed; stopped without retrying';break
    # The post-battle read is also the next attempt's confirmed team/rank.
    own=updated
   except RpcError as failure:results.append(dict(activity=label,status='blocked',reason=f'Server code {failure.code}; cooldown or eligibility may apply'));break
   progress(dict(results=list(results),running=True,**totals.snapshot()))
   if error:break
  if battle_count:
   # Reconcile objective progress and resource balances once per Arena type.
   profile=session.account()
   quest_after=_quest_rows(session._initial,profile.get('serverTime',0),combat)
   changes=_quest_delta(quest_before,quest_after)
   if quest_before:
    results.append(dict(activity=label+' quest counters',status='progress verified' if changes else 'no quest progress',
                        battles=battle_count,progress=changes,
                        reason=None if changes else 'Native Arena win/rank receipt was confirmed, but no matching quest counter advanced'))
    progress(dict(results=list(results),running=True,**totals.snapshot()))
  if error:break
 return profile,dict(results=results,running=False,error=error,**totals.snapshot())
