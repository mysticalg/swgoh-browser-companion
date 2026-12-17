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
 re.compile(r'(?:Win|Finish|Complete) (?:\d+|a|an) Era Arena(?: or Fleet Arena)? battles?\.?',re.I),
)

def _quest_rows(initial,now):
 """Return native Era Arena objective/task counters from the last snapshot."""
 try: rows=objectives.overview(initial,now,include_daily=True)
 except Exception:return []
 found=[]
 for quest in rows:
  if quest.get('passGated'):continue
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
   changes.append(dict(id=row['id'],description=row.get('description') or row['id'],before=old['current'],
                       current=row['current'],target=row['target'],delta=row['current']-old['current']))
 return changes

def combat_criteria(initial,profile,squad):
 """Attach mapped character criteria only for actors in the selected Era team.

 Counters are client-reported; saved server quest deltas establish progress.
 Overlapping quests share one counter using the largest requested value.
 """
 import questcombat
 bases={text(decode(c),2).split(':')[0] for c in decode(squad).get(1,[])}
 rows=[]
 for row in questcombat.conditions(initial,profile):
  if row['kind'] not in ('damage','kills','ability-use','effect-attempt','buff-gain','squad-win'):continue
  required=set(row.get('requiredBases') or ([row['base']] if row.get('base') else []))
  if not required or not required<=bases:continue
  reason=row.get('reason') or ''
  if reason and not reason.startswith('Requires an active-Era battle'):continue
  rows.append(row)
 return questcombat.combined_stats(rows,squad),rows

def combat_progress(initial,profile,before):
 ids={r['id'] for r in before};after=[]
 for quest in objectives.overview(initial,profile['serverTime'],include_daily=True):
  for row in [quest,*quest.get('tasks',[])]:
   if row.get('id') in ids:after.append(row)
 return _quest_delta(before,after)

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

def quest_team_bases(initial,profile):
 """Choose eligible owned Era quest actors, easiest objectives first."""
 import questcombat
 era=ERAS.get(text(decode(first(initial,84,b'')),1),{})
 active=set(era.get('units',[]));owned={u['definition'] for u in profile.get('roster',[])}
 rows=[r for r in questcombat.conditions(initial,profile) if str(r.get('reason') or '').startswith('Requires an active-Era battle')]
 def effort(row):
  per_battle=100000 if row['kind']=='damage' else 10 if row['kind'] in ('kills','ability-use','effect-attempt','buff-gain') else 1
  return ((row['remaining']+per_battle-1)//per_battle,row['remaining'],row['id'])
 selected=[]
 for row in sorted(rows,key=effort):
  bases=row.get('requiredBases') or ([row['base']] if row.get('base') else [])
  if not bases or not set(bases)<=active&owned:continue
  combined=list(dict.fromkeys([*selected,*bases]))
  if len(combined)<=5:selected=combined
 return selected

def team(initial,profile=None):
 inventory=decode(first(initial,5,b''));saved=next((raw for raw in inventory.get(2,[]) if first(decode(raw),4)==60),None)
 cells=decode(saved).get(1,[]) if saved else []
 saved_valid=len([c for c in cells if text(decode(c),1) and text(decode(c),2)])==5
 required=quest_team_bases(initial,profile) if profile is not None else []
 saved_bases={text(decode(c),2).split(':')[0] for c in cells}
 if saved_valid and set(required)<=saved_bases:return saved
 rule=dict(eraExclusive=True,minimumOwnedUnitQuantity=1,minimumRequiredUnitQuantity=5,maximumAllowedUnitQuantity=5)
 if required:rule['mandatoryRosterUnit']=[dict(id=base,slot=slot) for slot,base in enumerate(required)]
 selected=era_squad(initial,dict(combat=1,requirements=[rule]),60)
 if selected:return selected
 # An unavailable quest actor must not disable the working free-Arena path.
 if saved_valid:return saved
 if required:
  rule.pop('mandatoryRosterUnit',None)
  return era_squad(initial,dict(combat=1,requirements=[rule]),60)
 return None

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
  squad=team(session._initial,profile)
  if not squad:results.append(dict(activity='Era Arena',status='blocked',reason='No eligible released Era squad and unexpired loaned allies'));break
  criteria,combat_before=combat_criteria(session._initial,profile,squad)
  if combat_before:emit('Era Arena quest squad: '+', '.join(dict.fromkeys(r['base'] for r in combat_before))+'; '+str(len(combat_before))+' character objectives')
  try:
   emit('Era Arena: finding a normal-difficulty opponent')
   matches=decode(first(session.rpc('SagaRpc','EraArenaMatchmaking',field(1,0)),1,b''))
   opponent=next((decode(r) for r in matches.get(1,[]) if text(decode(r),1) not in seen and first(decode(r),19,1)==1),None)
   if not opponent:results.append(dict(activity='Era Arena',status='blocked',reason='No new normal-difficulty opponent; no paid reroll requested'));break
   id=text(opponent,1);seen.add(id);progress(dict(current='Era Arena battle',results=list(results),running=True))
   data=first(session.rpc('BattleRpc','BattleStart',field(4,squad)+field(7,12)+field(8,id)),1,b'')
   if not data:raise RuntimeError()
   response=session.rpc('BattleRpc','BattleFinish',win_payload(data,12)+(field(10,criteria) if criteria else b''));totals.receive(response);banners=decode(first(response,27,b''));profile=account_snapshot(session)
   after=status(session._initial,profile['serverTime']);verified=first(banners,7)>0 and first(banners,8)>0
   quest_after=_quest_rows(session._initial,profile['serverTime']);quest_changes=_quest_delta(quest_before,quest_after)
   result=dict(activity='Era Arena',status='victory verified' if verified else 'unverified',banners=first(banners,7),rankBefore=before['rank'],rankAfter=after['rank'])
   if quest_before:
    result.update(questStatus='progress verified' if quest_changes else 'no quest progress',questProgress=quest_changes)
   combat_changes=combat_progress(session._initial,profile,combat_before) if combat_before else []
   result['characterQuestProgress']=combat_changes
   for change in combat_changes:
    emit(f"Era character quest: {change.get('description',change['id'])}: {change['before']} -> {change['current']}/{change['target']} verified",'success')
   results.append(result)
   if not verified:error='Era Arena victory could not be confirmed; stopped without retrying';break
   if not after['counterKnown'] or after['used']<=before['used']:
    results.append(dict(activity='Era Arena attempts',status='stopped',reason='Fresh free-attempt consumption was not confirmed; no repeat battle'));break
  except RpcError as failure:results.append(dict(activity='Era Arena',status='server-declined',reason=f'Server code {failure.code}; no automatic retry'));break
  except Exception:error='Era Arena battle could not be confirmed; stopped without retrying';break
 return finish_snapshot(session,profile),dict(results=results,error=error,running=False,**totals.snapshot())
