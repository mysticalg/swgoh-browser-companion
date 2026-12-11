"""Owned-shard promotion lessons with native counter and claim verification."""
import re
import objectives,upgrades,questcombat,job_control
from events import UNITS
from protocol import decode,first,text,account_snapshot
from farming import balance
from rewards import RewardTotals
from operation_log import emit

GROUP=re.compile(r'Promote (\d+) (.+?) to (\d)[- ]Stars?(?: to use in .+? Journey)?\.?',re.I)
STAR=re.compile(r'(?:(?:Promote|Get) .+? to \d(?:[- ]Stars?|\*)(?: or more)?(?: to use in .+? Journey)?|Own \d[- ]Star .+)\.?',re.I)
ACTION=re.compile(r'(?:Promote (?:a|\d+) Characters?(?:\(s\))?|Promote (?:a Unit|\d+ Units) to \d\*|Perform \d+ ship rarity upgrades)\.?',re.I)

def counter(initial,id):
 raw=next((decode(r) for r in initial.get(21,[]) if text(decode(r),1)==id),{})
 return dict(current=first(raw,2),target=first(raw,3),claimed=bool(first(raw,4))) if raw else None

def plans(initial,profile):
 if not initial.get(21):return []
 rows=[];unreleased=objectives.unreleased_era_units(initial,profile['serverTime'])
 for parent in objectives.overview(initial,profile['serverTime'],include_daily=True):
  if any(parent.get(k) for k in ('claimed','ready','passGated','claimBlocked','shardRequirements')):continue
  tasks=parent.get('tasks') or [parent]
  if len(tasks)!=1:continue
  task=tasks[0];description=task.get('description','');group=GROUP.fullmatch(description)
  if task.get('claimed') or task.get('current',0)>=task.get('target',0) or not (group or STAR.fullmatch(description) or ACTION.fullmatch(description)):continue
  if group:
   members,_=questcombat.group_units(group[2]);members=members or set();rarity=int(group[3])
   requirements=[dict(base=u['definition'],name=objectives.item_name('character',u['definition']),kind='star',target=rarity) for u in profile.get('roster',[]) if u['definition'] in members and u['definition'] not in unreleased and u.get('stars',0)<rarity and UNITS.get(u['definition'],{}).get('type')==1]
  else:requirements=[r for r in objectives.upgrade_targets(initial,profile,quest_ids={parent['id']},include_journeys=False) if r['kind']=='star' and r['base'] not in unreleased]
  action=bool(ACTION.fullmatch(description));effort=task['target']-task.get('current',0) if group or action else 1
  rows.append(dict(id=task['id'],parentId=parent['id'],activity=description,current=task.get('current',0),target=task['target'],requirements=requirements,action=action,effort=effort))
 return sorted(rows,key=lambda r:(r['effort'],not r['action'],r['id']))

def run(session,payload,progress):
 if set(payload)-{'maxPromotions'}:raise ValueError('Unknown promotion quest option')
 maximum=payload.get('maxPromotions',20)
 if type(maximum)!=int or not 1<=maximum<=100:raise ValueError('Choose 1–100 promotions')
 profile=account_snapshot(session);results=[];blocked=set();promoted=0;credits=0;crystals=0;error=None;totals=RewardTotals()
 for _ in range(maximum):
  job_control.checkpoint();selected=None
  for lesson in plans(session._initial,profile):
   if lesson['id'] in blocked:continue
   choices=[]
   for req in lesson['requirements']:
    quotes=upgrades.quotes(session._initial,profile,'QUESTS',requirements=[req])
    row=next((q for q in quotes if q['kind']=='star' and q['target']>=req['target'] and q['credits']==0),None)
    if row:choices.append((sum(m['quantity'] for m in row['materials']),req['base'],req,row))
   if choices:
    choice=min(choices,key=lambda q:q[:2]);selected=(lesson,choice[2],choice[3]);break
   blocked.add(lesson['id']);results.append(dict(activity=lesson['activity'],questId=lesson['id'],status='blocked',reason='No released owned unit can meet this promotion objective with verified owned-shard costs'))
  if selected is None:break
  lesson,req,quote=selected;req=dict(req,questCounter=dict(id=lesson['id'],current=lesson['current'],target=lesson['target']))
  before=counter(session._initial,lesson['id']);before_crystals=balance(profile,2)
  emit('Promotion quest: '+lesson['activity']+' · '+req['name']+' · native highest affordable rarity, quoted from owned shards')
  def report(value):progress(dict(value,current=lesson['activity']+' · '+req['name']))
  profile,result=upgrades.run(session,dict(legendGoal='QUESTS',creditLimit=0),report,requirements=[req],max_actions=1,enrich_result=False)
  credits+=result.get('creditsSpent',0);crystals+=max(0,before_crystals-balance(profile,2));after=counter(session._initial,lesson['id'])
  advanced=bool(before and after and (after['current']>before['current'] or after['claimed']))
  error=result.get('error')
  if credits or crystals:error=error or 'Promotion spent currency outside its zero-currency preview; stopped without retrying'
  if not advanced:error=error or 'Promotion quest counter did not advance; stopped without retrying'
  results.append(dict(activity=lesson['activity'],questId=lesson['id'],base=req['base'],status='progress verified' if advanced and not error else 'unverified',before=lesson['current'],current=after['current'] if after else None,target=lesson['target'],rarity=quote['target'],materialsSpent=quote['materials'] if advanced and not error else None,upgrades=result.get('results',[])))
  if error:break
  promoted+=1;blocked.clear();emit(f"{lesson['activity']}: {before['current']} → {after['current']}/{after['target']} · promotion quest progress verified",'success')
  emit(f"{req['name']}: {quote['target']} stars saved · {sum(m['quantity'] for m in quote['materials'])} owned shards used",'success')
  ready=after['claimed'] or after['current']>=after['target'] or any(q.get('ready') for q in objectives.overview(session._initial,profile['serverTime'],include_daily=True))
  if ready:
   before_crystals=balance(profile,2);profile,claims=objectives.run(session,{},report,enrich_result=False)
   receipts=totals.receipts;totals.restore(claims);totals.receipts+=receipts
   crystals+=max(0,before_crystals-balance(profile,2))
   if claims.get('error') or crystals:error=claims.get('error') or 'Promotion reward claim changed crystals unexpectedly; stopped without retrying';break
  progress(dict(current=lesson['activity'],results=list(results),promoted=promoted,creditsSpent=credits,crystalsSpent=crystals,running=True,**totals.snapshot()))
 return profile,dict(results=results,promoted=promoted,creditsSpent=credits,crystalsSpent=crystals,error=error,running=False,**totals.snapshot())
