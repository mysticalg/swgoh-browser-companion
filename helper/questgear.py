"""Owned-resource gear action lessons, bounded by verified native counters."""
import re
import objectives,upgrades,traincraft,job_control
from protocol import decode,first,text,account_snapshot
from farming import balance
from events import UNITS
from operation_log import emit

SLOT=re.compile(r'(?:Equip Gear once|Fill \d+ Character Gear slot\(s\))\.?',re.I)
TIER=re.compile(r"Upgrade a character's gear level \d+ times?\.?",re.I)

def plans(initial,profile):
 rows=[]
 for q in objectives.overview(initial,profile['serverTime'],include_daily=True):
  if q.get('claimed') or q.get('ready') or q.get('passGated') or q.get('claimBlocked') or q.get('shardRequirements'):continue
  for task in q.get('tasks') or [q]:
   description=task.get('description','')
   if task.get('claimed') or task.get('target',0)<=task.get('current',0) or not (SLOT.fullmatch(description) or TIER.fullmatch(description)):continue
   rows.append(dict(id=task['id'],activity=description,current=task.get('current',0),target=task['target'],slot=bool(SLOT.fullmatch(description))))
 return sorted(rows,key=lambda row:(not row['slot'],row['target']-row['current'],row['id']))

def tier_cost(initial,profile,unit,base,one_slot=False):
 """Reserve a complete next tier, including recursively crafted owned gear."""
 inventory=decode(first(initial,5,b''));gear=traincraft.counts(inventory,10);materials=traincraft.counts(inventory,5);credits=0
 def consume(id,stack=()):
  nonlocal credits
  if gear.get(id,0)>0:gear[id]-=1;return True
  if id in stack:return False
  recipe=traincraft.DATA['recipes'].get(traincraft.DATA['gearRecipes'].get(id,''),{})
  result=recipe.get('result') or {}
  if not recipe or recipe.get('craftRequirement') or recipe.get('requiredEraLevel') or recipe.get('unlockLevel',0)>profile.get('level',0) or result.get('minQuantity')!=1 or result.get('maxQuantity')!=1:return False
  for c in recipe.get('ingredients',[]):
   qty=c.get('minQuantity',0)
   if type(qty)!=int or qty<=0 or qty!=c.get('maxQuantity'):return False
   if c['type']==11:
    if not all(consume(c['id'],stack+(id,)) for _ in range(qty)):return False
   elif c['type']==7:
    if materials.get(c['id'],0)<qty:return False
    materials[c['id']]-=qty
   elif c['type']==3 and c['id']=='GRIND':credits+=qty
   else:return False
  return bool(recipe.get('ingredients'))
 equipment=upgrades.DATA['units'].get(base,{}).get(str(first(unit,19,1)),[])
 slots={first(decode(r),2):text(decode(r),1) for r in unit.get(18,[]) if text(decode(r),1)}
 if len(equipment)!=6 or any(slot not in range(6) or equipment[slot]!=id for slot,id in slots.items()):return None
 for slot,id in enumerate(equipment):
  if slot in slots:continue
  meta=upgrades.DATA['equipment'].get(id,{})
  if not meta or meta.get('level',999)>first(unit,9) or meta.get('rarity',8) not in (0,8) and meta['rarity']>first(unit,8) or not consume(id):return None
  if one_slot:return credits
 return credits

def run(session,payload,progress):
 if set(payload)-{'creditLimit','maxActions'}:raise ValueError('Unknown gear quest option')
 limit=payload.get('creditLimit',0);maximum=payload.get('maxActions',100)
 if type(limit)!=int or not 0<=limit<=10**12 or type(maximum)!=int or not 1<=maximum<=500:raise ValueError('Choose valid gear quest limits')
 profile=account_snapshot(session);results=[];spent=0;actions=0;error=None;excluded=set()
 for _ in range(maximum):
  job_control.checkpoint();lesson=next((q for q in plans(session._initial,profile) if q['id'] not in excluded),None)
  if not lesson:break
  choices=[]
  for raw in decode(first(session._initial,5,b'')).get(1,[]):
   unit=decode(raw);base=text(unit,2).split(':')[0];tier=first(unit,19,1)
   if UNITS.get(base,{}).get('type')!=1 or not 1<=tier<13:continue
   req=dict(base=base,name=UNITS.get(base,{}).get('name',base),kind='gear',target=tier+1,questCounter=dict(id=lesson['id'],current=lesson['current'],target=lesson['target']),slotCounter=lesson['slot'])
   rows=upgrades.quotes(session._initial,profile,'QUESTS',requirements=[req]);row=next(iter(rows),None)
   if not row:continue
   if lesson['slot']:
    if row['kind'] not in ('gear-slot','craft'):continue
    cost=row['credits'] if row['kind']=='gear-slot' else tier_cost(session._initial,profile,unit,base,one_slot=True)
   else:cost=tier_cost(session._initial,profile,unit,base)
   if cost is not None and cost<=min(balance(profile,1),limit-spent):choices.append((cost,-first(unit,9),base,req))
  if not choices:
   excluded.add(lesson['id']);results.append(dict(activity=lesson['activity'],status='blocked',reason='No eligible owned gear slot or complete next gear tier fits current items, unit prerequisites and credit limit'));continue
  _,_,_,req=min(choices,key=lambda r:r[:3]);emit('Gear quest: '+lesson['activity']+' · '+req['name'])
  profile,result=upgrades.run(session,dict(legendGoal='QUESTS',creditLimit=max(0,limit-spent)),progress,requirements=[req],max_actions=1,enrich_result=False)
  spent+=result.get('creditsSpent',0);results+=result.get('results',[]);actions+=len(result.get('results',[]));error=result.get('error')
  if error:break
  if not result.get('results'):excluded.add(lesson['id'])
  progress(dict(results=list(results),actions=actions,creditsSpent=spent,running=True))
 return profile,dict(results=results,actions=actions,creditsSpent=spent,running=False,error=error)
