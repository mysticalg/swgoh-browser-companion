"""Use saved Arena teams and free attempts; never purchase resets or wait through cooldowns.

Arena battle receipts are authoritative for the battle itself, while quest
counters live in the account snapshot.  Keep the fast path by submitting a
batch of free battles without a snapshot after every finish, then take one
snapshot per Arena type and reconcile all matching quest counters together.
"""
import re
from protocol import decode,first,text,field,RpcError,account_snapshot,finish_snapshot
from battles import enter_and_report_win
from farming import energy
from rewards import RewardTotals
import objectives,job_control
from operation_log import emit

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
  if quest.get('passGated'):continue
  candidates=[quest,*quest.get('tasks',[])]
  for row in candidates:
   description=row.get('description') or ''
   if any(pattern.fullmatch(description.strip()) for pattern in patterns):
    found.append(dict(id=row.get('id') or quest.get('id'),description=description,
                      current=int(row.get('current') or 0),target=int(row.get('target') or 0),
                      claimed=bool(row.get('claimed') or quest.get('claimed'))))
 return found

def quest_targets(initial,now,combat=None):
 modes=(combat,) if combat is not None else (1,2)
 found={}
 for mode in modes:
  for row in _quest_rows(initial,now,mode):
   if not row['claimed'] and row['target']>row['current']:
    found[row['id']]=row
 return list(found.values())


def _run_deferrals(session):
 token=job_control.current();identifier=token.get('id') if token else None
 if not identifier:return {}
 if getattr(session,'_arena_deferred_job',None)!=identifier:
  session._arena_deferred_job=identifier;session._arena_deferred_modes={}
 return session._arena_deferred_modes


def quest_run_needed(session,profile):
 deferred=_run_deferrals(session)
 return any(combat not in deferred and energy(profile,kind)>0 and quest_targets(session._initial,profile.get('serverTime',0),combat) for combat,kind in ((1,2),(2,4)))


def _quest_delta(before,after):
 before_by_id={row['id']:row for row in before};changes=[]
 for row in after:
  prior=before_by_id.get(row['id'])
  if prior and row['current']>prior['current']:
   changes.append(dict(id=row['id'],description=row['description'],before=prior['current'],
                       current=row['current'],target=row['target'],delta=row['current']-prior['current']))
 return changes

def run(session,payload,progress):
 if set(payload)-{'maxBattles','questOnly'}:raise ValueError('Unknown Arena option')
 if 'questOnly' in payload and type(payload['questOnly']) is not bool:raise ValueError('Choose whether to run only needed Arena quests')
 quest_only=payload.get('questOnly',False)
 maximum=payload.get('maxBattles',5)
 if type(maximum)!=int or not 1<=maximum<=5:raise ValueError('Choose 1–5 free battles per Arena')
 profile=account_snapshot(session);results=[];totals=RewardTotals();error=None;deferred=_run_deferrals(session)
 for combat,label,kind in ((1,'Squad Arena',2),(2,'Fleet Arena',4)):
  pending=quest_targets(session._initial,profile.get('serverTime',0),combat) if quest_only else []
  if quest_only and not pending:continue
  if combat in deferred:
   results.append(dict(activity=label,status='deferred',reason=deferred[combat]));continue
  attempts_left=min(maximum,max(0,energy(profile,kind)))
  if quest_only:attempts_left=min(attempts_left,max(row['target']-row['current'] for row in pending))
  if attempts_left<=0:results.append(dict(activity=label,status='blocked',reason='No free attempts returned'));continue
  quest_before=_quest_rows(session._initial,profile.get('serverTime',0),combat)
  battle_count=0
  for _ in range(attempts_left):
   own=session.rpc('PlayerRpc','GetPlayerArenaProfile',field(1,text(session._initial,1)));tab=next((decode(r) for r in own.get(5,[]) if first(decode(r),1,1)==combat),{})
   team=first(tab,3,b'');before=first(tab,2)
   if not team:
    deferred[combat]='Save an Arena team in the game first; deferred for the rest of this run'
    results.append(dict(activity=label,status='blocked',reason=deferred[combat]));break
   matches=session.rpc('MatchMakingRpc','FindPlayer',field(4,combat));opponent=next((decode(r) for r in matches.get(1,[]) if text(decode(r),1)),None)
   if not opponent:
    deferred[combat]='No opponent returned; deferred for the rest of this run'
    results.append(dict(activity=label,status='blocked',reason=deferred[combat]));break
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
   except RpcError as failure:
    reason=f'Server code {failure.code}; cooldown or eligibility may apply; deferred for the rest of this run'
    deferred[combat]=reason;results.append(dict(activity=label,status='blocked',reason=reason));break
   progress(dict(results=list(results),running=True,**totals.snapshot()))
   if error:break
  if battle_count:
   # Reconcile objective progress and resource balances once per Arena type.
   profile=account_snapshot(session)
   quest_after=_quest_rows(session._initial,profile.get('serverTime',0),combat)
   changes=_quest_delta(quest_before,quest_after)
   if quest_only and changes and error=='Arena rank improvement could not be confirmed; stopped without retrying':
    # A saved quest increment is authoritative for the requested objective,
    # even when the rank itself is unchanged. Do not call it a rank gain or
    # retry that mode again during this run.
    error=None;results[-1].update(status='quest progress verified',reason='Saved quest progress confirmed; Arena rank did not improve')
    deferred[combat]='Quest progress was verified but rank did not improve; deferred for the rest of this run'
   for change in changes:emit(f"{change['description']}: {change['before']} → {change['current']}/{change['target']}",'success',category='Quests')
   if quest_only and quest_before and not changes:deferred[combat]='No matching Arena quest advanced after the confirmed battle; deferred for the rest of this run'
   if quest_before:
    results.append(dict(activity=label+' quest counters',status='progress verified' if changes else 'no quest progress',
                        battles=battle_count,progress=changes,
                        reason=None if changes else 'Native Arena win/rank receipt was confirmed, but no matching quest counter advanced'))
    progress(dict(results=list(results),running=True,**totals.snapshot()))
  if error:break
 return finish_snapshot(session,profile),dict(results=results,running=False,error=error,**totals.snapshot())
