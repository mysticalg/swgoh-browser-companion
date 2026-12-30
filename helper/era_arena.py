"""Era Arena matchmaking and verified free attempts; never buy resets or rerolls."""
import re
from protocol import decode,first,text,field,account_snapshot,finish_snapshot,ALLOWED_METHODS,RpcError
from activities import ERAS
from events import era_squad
from battles import win_payload
from free_rewards import CATALOGUE,seconds
from rewards import RewardTotals
from operation_log import emit
import objectives
ALLOWED_METHODS.update({('SagaRpc','EraArenaMatchmaking'),('SagaRpc','EraArenaDailyReward')})

_QUEST_PATTERNS=(
 re.compile(r'(?:Win|Finish) (?:\d+|a) Era Arena(?: or Fleet Arena)? battles?\.?',re.I),
 re.compile(r'(?:Win|Finish) (?:\d+|a) Era Arena(?: or Fleet Arena)? battle\.?',re.I),
)

def _quest_rows(initial,now):
 """Return native Era Arena objective/task counters from the last snapshot."""
 try: rows=objectives.overview(initial,now,include_daily=True)
 except Exception:return []
 found=[]
 for quest in rows:
  for row in [quest,*quest.get('tasks',[])]:
   description=(row.get('description') or '').strip()
   if any(pattern.fullmatch(description) for pattern in _QUEST_PATTERNS):
    found.append(dict(id=row.get('id') or quest.get('id'),description=description,
                      current=int(row.get('current') or 0),target=int(row.get('target') or 0),
                      claimed=bool(row.get('claimed'))))
 return found

def _quest_delta(before,after):
 prior={row['id']:row for row in before};changes=[]
 for row in after:
  old=prior.get(row['id'])
  if old and row['current']>old['current']:
   changes.append(dict(id=row['id'],description=row['description'],before=old['current'],
                       current=row['current'],target=row['target'],delta=row['current']-old['current']))
 return changes

def status(initial,now):
 arena=decode(first(decode(first(initial,87,b'')),4,b''));used=0;found=False;reset=None
 maximum=CATALOGUE['dailyCaps'].get('ERA_ARENA_BATTLE_CAP',{}).get('maxActions',5)
 for raw in initial.get(33,[]):
  cap=decode(raw);key=text(cap,1).replace('_','').upper()
  if 'ERAARENA' not in key:continue
  if first(cap,5,1) and seconds(first(cap,4))<=now:continue
  used=first(cap,2);found=True;reset=seconds(first(cap,4));break
 cooldown=next((seconds(first(decode(r),2)) for r in initial.get(31,[]) if 'ERAARENA' in text(decode(r),1).replace('_','').upper() and seconds(first(decode(r),2))>now),None)
 return dict(rank=first(arena,7),highWatermark=first(arena,8),rewardReady=bool(first(arena,12)),used=used,remaining=max(0,maximum-used),counterKnown=found,resetAt=reset,cooldownUntil=cooldown)

def team(initial):
 inventory=decode(first(initial,5,b''));saved=next((raw for raw in inventory.get(2,[]) if first(decode(raw),4)==60),None)
 if saved and len([c for c in decode(saved).get(1,[]) if text(decode(c),1) and text(decode(c),2)])==5:return saved
 return era_squad(initial,dict(combat=1,requirements=[dict(eraExclusive=True,minimumOwnedUnitQuantity=1,minimumRequiredUnitQuantity=5,maximumAllowedUnitQuantity=5)]),60)

def daily(session,progress,*,crystal_limit=0):
 import coliseum_daily_refill
 profile=account_snapshot(session)
 profile,refill=coliseum_daily_refill.purchase_era_arena(session,profile,crystal_limit)
 profile,result=run(session,dict(maxBattles=1),progress)
 if refill:
  result['results'].insert(0,refill)
  result['crystalsSpent']=result.get('crystalsSpent',0)+refill['crystalsSpent']
 return profile,result

def optional(session,profile,progress):
 """Protect one free attempt if another daily window opens before the cap resets."""
 from daily_reset import daily_reset_metadata
 now=profile.get('serverTime',0)
 initial=getattr(session,'_initial',{})
 info=status(initial,now)
 next_daily=profile.get('dailyResetAt') if profile.get('dailyResetVerified') else None
 if not next_daily and now:
  reset=daily_reset_metadata(initial,now)
  if reset.get('dailyResetVerified'):next_daily=reset.get('dailyResetAt')
 pending=any(not row.get('claimed') and row['current']<row['target'] and
             'era arena' in row.get('description','').lower() for row in profile.get('dailies',[]))
 reserve=bool(info['counterKnown'] and info['remaining'] and next_daily and info['resetAt'] and
              now<next_daily<info['resetAt'] and not pending)
 if not reserve:return run(session,dict(maxBattles=5),progress)
 maximum=info['remaining']-1
 if maximum:
  profile,result=run(session,dict(maxBattles=maximum),progress)
 else:
  result=dict(results=[],running=False,error=None)
 if not result.get('error'):
  result['results'].append(dict(activity='Era Arena',status='waiting',retryAt=next_daily,
      reason='One free Era Arena attempt reserved for the next daily reset.'))
  result['reservedForDaily']=1
 return profile,result

def run(session,payload,progress):
 if set(payload)-{'maxBattles'}:raise ValueError('Unknown Era Arena option')
 maximum=payload.get('maxBattles',5)
 if type(maximum)!=int or not 1<=maximum<=5:raise ValueError('Choose 1–5 free Era Arena battles')
 profile=account_snapshot(session);results=[];error=None;totals=RewardTotals();seen=set()
 if status(session._initial,profile['serverTime'])['rewardReady']:
  try:
   emit('Era Arena: claiming earned daily reward');response=session.rpc('SagaRpc','EraArenaDailyReward');totals.receive(response);profile=account_snapshot(session)
   verified=not status(session._initial,profile['serverTime'])['rewardReady']
   results.append(dict(activity='Era Arena daily reward',status='claimed' if verified else 'unverified'))
   if not verified:error='Era Arena reward could not be confirmed; stopped without retrying'
  except Exception:error='Era Arena reward could not be confirmed; stopped without retrying'
 for _ in range(maximum):
  if error:break
  before=status(session._initial,profile['serverTime']);quest_before=_quest_rows(session._initial,profile['serverTime']);era=ERAS.get(text(decode(first(session._initial,84,b'')),1),{})
  if not era or not int(era['start'])<=profile['serverTime']*1000<int(era['end']):results.append(dict(activity='Era Arena',status='blocked',reason='No active Era'));break
  if before['remaining']<=0:
   reason=f"All {before['used']} free Era Arena attempts used; waiting for the daily server reset"
   results.append(dict(activity='Era Arena',status='blocked',reason=reason,retryAt=before['resetAt']));emit(reason);break
  if before['cooldownUntil']:
   reason='Era Arena battle cooldown is active; free attempts remain'
   results.append(dict(activity='Era Arena',status='blocked',reason=reason,retryAt=before['cooldownUntil']));emit(reason);break
  squad=team(session._initial)
  if not squad:results.append(dict(activity='Era Arena',status='blocked',reason='No eligible released Era squad and unexpired loaned allies'));break
  try:
   emit('Era Arena: finding a normal-difficulty opponent')
   matches=decode(first(session.rpc('SagaRpc','EraArenaMatchmaking',field(1,0)),1,b''))
   opponent=next((decode(r) for r in matches.get(1,[]) if text(decode(r),1) not in seen and first(decode(r),19,1)==1),None)
   if not opponent:results.append(dict(activity='Era Arena',status='blocked',reason='No new normal-difficulty opponent; no paid reroll requested'));break
   id=text(opponent,1);seen.add(id);progress(dict(current='Era Arena battle',results=list(results),running=True))
   data=first(session.rpc('BattleRpc','BattleStart',field(4,squad)+field(7,12)+field(8,id)),1,b'')
   if not data:raise RuntimeError()
   response=session.rpc('BattleRpc','BattleFinish',win_payload(data,12));totals.receive(response);banners=decode(first(response,27,b''));profile=account_snapshot(session)
   after=status(session._initial,profile['serverTime']);verified=first(banners,7)>0 and first(banners,8)>0
   quest_after=_quest_rows(session._initial,profile['serverTime']);quest_changes=_quest_delta(quest_before,quest_after)
   result=dict(activity='Era Arena',status='victory verified' if verified else 'unverified',banners=first(banners,7),rankBefore=before['rank'],rankAfter=after['rank'])
   if quest_before:
    result.update(questStatus='progress verified' if quest_changes else 'no quest progress',questProgress=quest_changes)
   results.append(result)
   if not verified:error='Era Arena victory could not be confirmed; stopped without retrying';break
   if not after['counterKnown'] or after['used']<=before['used']:
    results.append(dict(activity='Era Arena attempts',status='stopped',reason='Fresh free-attempt consumption was not confirmed; no repeat battle'));break
  except RpcError as failure:results.append(dict(activity='Era Arena',status='server-declined',reason=f'Server code {failure.code}; no automatic retry'));break
  except Exception:error='Era Arena battle could not be confirmed; stopped without retrying';break
 return finish_snapshot(session,profile),dict(results=results,error=error,running=False,**totals.snapshot())
