"""Finish affordable training lessons in order, claiming between native targets."""
import re
import objectives,upgrades,job_control
from protocol import decode,first,text,account_snapshot
from farming import balance
from rewards import RewardTotals
from operation_log import emit

LESSON=re.compile(r'(?:Train|Level|Upgrade) .+? to level \d+(?: to qualify them for Mods)?\.?',re.I)

def counter(initial,id):
 row=next((decode(r) for r in initial.get(21,[]) if text(decode(r),1)==id),{})
 return dict(current=first(row,2),target=first(row,3),claimed=bool(first(row,4))) if row else None

def plans(initial,profile,excluded_training_bases=()):
 if not initial.get(21):return []
 owned={u['definition']:u for u in profile.get('roster',[])};rows=[]
 for parent in objectives.overview(initial,profile['serverTime'],include_daily=True):
  if any(parent.get(k) for k in ('claimed','ready','passGated','claimBlocked','shardRequirements')):continue
  tasks=parent.get('tasks') or [parent]
  if len(tasks)!=1:continue
  task=tasks[0]
  if task.get('claimed') or task.get('current',0)>=task.get('target',0) or not LESSON.fullmatch(task.get('description','')):continue
  targets=objectives.upgrade_targets(initial,profile,quest_ids={parent['id']},include_journeys=False,exclude_training_bases=excluded_training_bases)
  if not targets or any(t['kind']!='level' or t['base'] not in owned or t['target']>profile.get('level',0) for t in targets):continue
  if any(t['base'] in excluded_training_bases and owned[t['base']].get('level',1)<t['target'] for t in targets):continue
  targets=[t for t in targets if owned[t['base']].get('level',1)<t['target']]
  if not targets:continue
  effort=sum(t['target']-owned[t['base']].get('level',1) for t in targets)
  rows.append(dict(id=task['id'],parentId=parent['id'],activity=task['description'],current=task.get('current',0),target=task['target'],requirements=targets,effort=effort))
 return sorted(rows,key=lambda r:(max(t['target'] for t in r['requirements']),r['effort'],r['id']))

def run(session,payload,progress):
 if set(payload)-{'creditLimit','maxLessons'}:raise ValueError('Unknown training quest option')
 budget=payload.get('creditLimit',0);maximum=payload.get('maxLessons',20)
 if type(budget)!=int or not 0<=budget<=10**12 or type(maximum)!=int or not 1<=maximum<=100:raise ValueError('Choose valid training credit and lesson limits')
 profile=account_snapshot(session);spent=0;crystals=0;results=[];totals=RewardTotals();seen=set();error=None;completed=0;unavailable={};attempted=0
 from daily_training_recovery import rejected_bases
 from rewards import item_name
 unavailable.update({base:dict(base=base,name=item_name('character',base),serverCode=32,reason='Daily training record unavailable in this Smart run') for base in rejected_bases(session)})
 for _ in range(maximum+3):
  if attempted>=maximum:break
  job_control.checkpoint();lesson=None
  for candidate in plans(session._initial,profile,unavailable):
   if candidate['id'] in seen:continue
   quotes=upgrades.quotes(session._initial,profile,'QUESTS',requirements=candidate['requirements'])
   if any(q['kind']=='training' and 0<q['credits']<=min(budget-spent,balance(profile,1)) for q in quotes):lesson=candidate;break
  if lesson is None:break
  seen.add(lesson['id']);before=counter(session._initial,lesson['id']);before_crystals=balance(profile,2)
  emit('Training lesson: '+lesson['activity']+' · use owned credits and droids, then claim before later lessons')
  progress(dict(current=lesson['activity'],results=list(results),creditsSpent=spent,running=True))
  def training_progress(value):progress(dict(value,current=lesson['activity'],creditsSpent=spent+value.get('creditsSpent',0)))
  profile,result=upgrades.run(session,dict(legendGoal='QUESTS',creditLimit=max(0,budget-spent)),training_progress,requirements=lesson['requirements'],enrich_result=False)
  spent+=result.get('creditsSpent',0);crystals+=max(0,before_crystals-balance(profile,2))
  rejection=result.get('rejection')
  generic=re.fullmatch(r'(?:Train|Level|Upgrade) (?:a|\d+) (?:(?:light side|dark side) )?(?:characters?|ships?) to level \d+(?: to qualify them for Mods)?\.?',lesson['activity'],re.I)
  if generic and rejection and rejection.get('serverCode')==32 and rejection.get('kind')=='training':
   # The server explicitly rejected this candidate. Reconcile once; never
   # retry its request, conceal a debit, or change a named-character objective.
   profile=account_snapshot(session)
   if upgrades.rejected_training_unchanged(rejection,session._initial,profile):
    unavailable[rejection['base']]=dict(base=rejection['base'],name=rejection['name'],serverCode=32,reason='Server record unavailable for ordinary training')
    after=counter(session._initial,lesson['id'])
    results.append(dict(activity=lesson['activity'],questId=lesson['id'],status='blocked candidate',reason=result['error'],before=before['current'] if before else None,current=after['current'] if after else None,target=lesson['target'],creditsSpent=result.get('creditsSpent',0),upgrades=result.get('results',[])))
    emit(rejection['name']+': record unavailable; fresh state confirms no rejected-request debit. Choosing another eligible unit for the group lesson.','warning')
    progress(dict(current=lesson['activity'],results=list(results),creditsSpent=spent,blockedTrainingUnits=list(unavailable.values()),running=True))
    if len(unavailable)>=3:error='Three training candidates returned record-not-found; stopped further training attempts';break
    seen.discard(lesson['id']);continue
  attempted+=1
  after=counter(session._initial,lesson['id']);advanced=bool(before and after and (after['current']>before['current'] or after['claimed']))
  verified=not result.get('error') and advanced and not crystals and spent<=budget
  status='completed' if verified and (after['claimed'] or after['current']>=after['target']) else 'progress verified' if verified else 'unverified'
  results.append(dict(activity=lesson['activity'],questId=lesson['id'],status=status,before=before['current'] if before else None,current=after['current'] if after else None,target=lesson['target'],creditsSpent=result.get('creditsSpent',0),upgrades=result.get('results',[])))
  error=result.get('error')
  if spent>budget or crystals:error=error or 'Training spending exceeded its preview or crystal allowance; stopped without retrying'
  if not advanced:error=error or 'Training lesson counter did not advance; stopped without retrying'
  if error:break
  emit(f"{lesson['activity']}: {before['current']} → {after['current']}/{after['target']} · training quest progress verified",'success')
  if status=='completed':
   completed+=1;before_crystals=balance(profile,2)
   profile,claims=objectives.run(session,{},progress,enrich_result=False)
   previous=totals.receipts;totals.restore(claims);totals.receipts+=previous
   crystals+=max(0,before_crystals-balance(profile,2))
   if claims.get('error') or crystals:error=claims.get('error') or 'Quest claim spent crystals unexpectedly; stopped without retrying';break
  progress(dict(current=lesson['activity'],results=list(results),creditsSpent=spent,crystalsSpent=crystals,completed=completed,running=True,**totals.snapshot()))
 remaining=plans(session._initial,profile,unavailable)
 reason='Training lesson limit reached' if remaining and attempted>=maximum else 'Training credit limit reached' if remaining and spent>=budget else 'No further affordable training lesson with owned droids and current unlocks' if remaining else 'No further eligible training lessons'
 return profile,dict(results=results,creditsSpent=spent,crystalLimit=0,crystalsSpent=crystals,creditLimit=budget,completed=completed,blockedTrainingUnits=list(unavailable.values()),error=error,reason=reason,remaining=[dict(id=r['id'],activity=r['activity'],current=r['current'],target=r['target']) for r in remaining],running=False,**totals.snapshot())
