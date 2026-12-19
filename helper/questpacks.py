"""Unqualified data-card quests using a bounded, ally-point-only Bronzium buy."""
import re
import activities,objectives,job_control
from protocol import account_snapshot
from farming import balance
from rewards import RewardTotals
from operation_log import emit

OPEN=re.compile(r'Open (\d+) data cards? in the Store\.?',re.I)

def plans(initial,profile):
 rows=[]
 for q in objectives.overview(initial,profile['serverTime'],include_daily=True):
  if any(q.get(k) for k in ('claimed','ready','passGated','claimBlocked','shardRequirements')):continue
  for task in q.get('tasks') or [q]:
   if not OPEN.fullmatch(task.get('description','')) or task.get('claimed') or task.get('target',0)<=task.get('current',0):continue
   rows.append(dict(parentId=q['id'],id=task['id'],activity=task['description'],current=task.get('current',0),target=task['target']))
 return sorted(rows,key=lambda r:(r['target']-r['current'],r['id']))

def run(session,payload,progress):
 if set(payload)-{'maxCards'}:raise ValueError('Unknown data-card quest setting')
 maximum=payload.get('maxCards',20)
 if type(maximum)!=int or not 1<=maximum<=100:raise ValueError('Choose 1–100 quest data cards')
 profile=account_snapshot(session);results=[];cards=spent=crystals=0;error=None;totals=RewardTotals();seen=set()
 while cards<maximum:
  job_control.checkpoint()
  row=next((r for r in plans(session._initial,profile) if r['id'] not in seen),None)
  if not row:break
  seen.add(row['id']);quote=activities.bronzium_quote(session._initial,profile)
  if not quote.get('available'):
   results.append(dict(activity=row['activity'],questId=row['id'],status='blocked',reason=quote.get('reason','Not enough ally points for a quest card')));continue
  count=min(maximum-cards,row['target']-row['current'],quote['cards']);before=balance(profile,2)
  emit(f"Data-card quest · {count} Bronzium cards maximum · {count*250} ally points maximum")
  profile,receipt=activities.spend_ally_points(session,progress,previous=dict(budget=count*250))
  cards+=receipt.get('cards',0);spent+=receipt.get('spent',0)
  crystals+=max(0,before-balance(profile,2))
  previous=totals.receipts;totals.restore(receipt);totals.receipts+=previous
  if receipt.get('error') or balance(profile,2)<before:
   error=receipt.get('error') or 'Data-card quest spent crystals unexpectedly; stopped without retrying';break
  parent=next((q for q in objectives.overview(session._initial,profile['serverTime'],include_daily=True) if q['id']==row['parentId']),{})
  after=next((t for t in parent.get('tasks',[]) if t['id']==row['id']),{}) if parent.get('tasks') else parent
  current=after.get('current',0);verified=bool(parent.get('claimed')) or current>row['current']
  results.append(dict(activity=row['activity'],questId=row['id'],status='progress verified' if verified else 'blocked',before=row['current'],current=current,target=row['target'],cards=receipt.get('cards',0),reason=None if verified else 'Cards opened but this quest counter did not advance; no further cards attempted for it'))
  emit(f"{row['activity']}: {row['current']} → {current}/{row['target']}"+(' · verified' if verified else ' · paused'),'success' if verified else 'warning')
  if verified and current<row['target'] and current-row['current']==receipt.get('cards',0):seen.discard(row['id'])
 return profile,dict(results=results,cards=cards,allyPointsSpent=spent,crystalsSpent=crystals,running=False,error=error,**totals.snapshot())
