"""Exact-tier quest planning plus explicit bounded daily/challenge execution."""
import re
from urllib.parse import urlsplit,parse_qs
from activities import MISSIONS,mission_key
from protocol import decode
from inbox import localize

PATTERN=re.compile(r'(?:Win|Complete|Finish) \d+ Tier ([IVX]+) (Bounty Hunter|Training Droid) challenges?\.?',re.I)
EVENTS={'bounty hunter':('challenge_CREDIT','CREDIT'),'training droid':('challenge_XP','XP')}

def targets(initial,now,include_complete=False):
 from objectives import overview
 rows=[]
 for parent in overview(initial,now,include_daily=True):
  if parent.get('claimed') or parent.get('passGated'):continue
  for task in parent.get('tasks') or [parent]:
   match=PATTERN.fullmatch(task.get('description',''))
   if not match or task.get('claimed') or task.get('target',0)<=0:continue
   if not include_complete and task.get('current',0)>=task['target']:continue
   event,node=EVENTS[match[2].lower()]
   link=task.get('link') or (parent.get('link') if task is parent else '') or ''
   if not link and task is parent:
    from objectives import DATA
    link=(DATA.get(parent['id'],{}).get('actionLinkDef') or {}).get('link','')
   parsed=urlsplit(link);query=parse_qs(parsed.query)
   if parsed.scheme or parsed.netloc or parsed.path not in ('EVENTS','TRIALS') or query!={'event_id':[event]}:continue
   missions=[key for key,m in MISSIONS.items() if m['campaign']=='EVENTS' and m['map']=='CHALLENGES' and m['node']==node and localize(m['nameKey']).casefold()==('Tier '+match[1]).casefold() and not m['cost'] and not m['conditionalCost']]
   if len(missions)!=1:continue
   rows.append(dict(id=task['id'],parentId=parent['id'],description=task['description'],current=task.get('current',0),target=task['target'],event=event,missionKey=missions[0]))
 return rows

def for_entry(initial,now,event,identifier,include_complete=False):
 key=mission_key(decode(identifier))
 return {row['id']:row for row in targets(initial,now,include_complete) if row['event']==event and row['missionKey']==key}

def changes(before,after):
 return [dict(id=id,before=row['current'],current=after[id]['current'],target=row['target']) for id,row in before.items() if id in after and after[id]['current']>row['current']]


def run(session,payload,progress,enrich_result=True):
 if payload:raise ValueError('Challenge quest completion takes no spending options')
 from protocol import account_snapshot,finish_snapshot
 from rewards import RewardTotals
 from events import run_events
 profile=account_snapshot(session);pending=targets(session._initial,profile['serverTime'])
 if not pending:return (finish_snapshot(session,profile) if enrich_result else profile),dict(results=[],pending=[],claimed=0,running=False,error=None)
 wanted={(row['event'],row['missionKey']) for row in pending}
 needed={key:max(row['target']-row['current'] for row in pending if (row['event'],row['missionKey'])==key) for key in wanted}
 maximum=min(16,sum(needed.values()))
 # Unfinished unlocked tiers need a real entry before their native SIM path
 # becomes eligible. The event planner supplies that path and the exact tier.
 profile,result,claims=run_events(session,progress,event_filter=lambda row:(row['event'],mission_key(decode(row['identifier']))) in wanted,max_battles=maximum)
 totals=RewardTotals();totals.restore(result);totals.restore(claims)
 totals.receipts=result.get('rewardReceipts',0)+claims.get('rewardReceipts',0)
 error=claims.get('error')
 if any(row.get('status')=='unverified' for row in result.get('results',[])):error=error or 'Challenge result could not be confirmed; stopped without retrying'
 unavailable=[row for row in result.get('unavailable',[]) if row.get('event') in {key[0] for key in wanted}]
 if not result.get('results') and not unavailable:
  unavailable=[dict(event=event,reason='Required challenge tier is not currently available in the server event list; no battle or SIM was sent') for event in sorted({key[0] for key in wanted})]
 return (finish_snapshot(session,profile) if enrich_result else profile),dict(results=result.get('results',[]),unavailable=unavailable,pending=targets(session._initial,profile['serverTime']),claimed=claims.get('claimed',0),running=False,error=error,**totals.snapshot())
