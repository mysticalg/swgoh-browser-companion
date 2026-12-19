"""Reach the nearest player-level quest with native SIMs and bounded refills."""
import re
import campaigns,objectives
from protocol import account_snapshot,finish_snapshot
from operation_log import emit

LEVEL=re.compile(r'Reach (?:Player )?Level (\d+)(?: to .+)?\.?',re.I)

def plans(initial,profile):
 rows=[]
 for parent in objectives.overview(initial,profile['serverTime']):
  if parent.get('claimed') or parent.get('ready') or parent.get('passGated') or parent.get('claimBlocked'):continue
  for task in parent.get('tasks') or [parent]:
   match=LEVEL.fullmatch(task.get('description',''))
   if not match or task.get('claimed') or task.get('target',0)<=task.get('current',0):continue
   target=int(match[1])
   if not 1<=target<=campaigns.PLAYER_LEVEL_CAP or profile.get('level',target)>=target:continue
   rows.append(dict(parentId=parent['id'],id=task['id'],activity=task['description'],current=task.get('current',0),target=task['target'],targetLevel=target))
 return sorted(rows,key=lambda row:(row['targetLevel'],row['id']))

def run(session,payload,progress):
 if set(payload)-{'maxSims','questId','crystalLimit'}:raise ValueError('Unknown player-level quest option')
 maximum=payload.get('maxSims',20);qid=payload.get('questId');budget=payload.get('crystalLimit',0)
 if type(maximum)!=int or not 1<=maximum<=100:raise ValueError('Choose 1–100 player-level quest SIMs')
 if type(budget)!=int or not 0<=budget<=100000:raise ValueError('Choose a valid player-level quest crystal limit')
 if qid is not None and (not isinstance(qid,str) or not 1<=len(qid)<=300):raise ValueError('Choose a valid player-level quest')
 profile=account_snapshot(session);rows=plans(session._initial,profile)
 if qid is not None:rows=[r for r in rows if qid in (r['parentId'],r['id'])]
 if not rows:return profile,dict(results=[],sims=0,crystalsSpent=0,running=False,error=None)
 row=rows[0];emit('Player-level quest: '+row['activity'])
 # Use the same bounded native SIM batches as campaign leveling. Reaching
 # beyond a minimum-level requirement is valid; confirm its actual counter
 # afterward instead of forcing one network round trip per SIM ticket.
 profile,result=campaigns.level_player(session,profile,dict(maxSims=maximum,targetLevel=row['targetLevel'],batchSize=min(20,maximum),crystalLimit=budget),progress,enrich_result=False)
 parent=next((q for q in objectives.overview(session._initial,profile['serverTime']) if q['id']==row['parentId']),{})
 after=next((t for t in parent.get('tasks',[]) if t['id']==row['id']),{}) if parent.get('tasks') else parent
 reached=profile.get('level',0)>=row['targetLevel'];verified=bool(after.get('claimed')) or after.get('current',0)>=row['target']
 result['results'].append(dict(activity=row['activity'],questId=row['id'],status='progress verified' if reached and verified else 'unverified' if reached else 'in progress' if result['sims'] else 'blocked',before=row['current'],current=after.get('current'),target=row['target'],playerLevel=profile.get('level'),reason=None if reached else result.get('error') or result.get('reason') or 'Needs further eligible mission XP'))
 if reached and not verified:result['error']='Player level reached but the quest counter could not be confirmed; stopped without retrying'
 return finish_snapshot(session,profile),result
