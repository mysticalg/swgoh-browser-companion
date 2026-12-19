"""Owned-resource gear action lessons, bounded by verified native counters."""
import re
import objectives,upgrades,traincraft,job_control
from protocol import decode,first,text,account_snapshot
from farming import balance
from events import UNITS,legacy_entry,eligible_unit
from operation_log import emit

SLOT=re.compile(r'(?:Equip Gear once|Fill \d+ Character Gear slot\(s\))\.?',re.I)
TIER=re.compile(r"Upgrade a character's gear level \d+ times?\.?",re.I)
INVESTMENT=re.compile(r'(?:(?:Get|Power up) \d+ Characters? to Gear (?:tier )?(?:[IVX]+|\d+)|Reach Gear (?:[IVX]+|\d+) with \d+ Characters?)\.?',re.I)

def plans(initial,profile):
 rows=[]
 for index,q in enumerate(objectives.overview(initial,profile['serverTime'],include_daily=True)):
  if index%8==0:job_control.checkpoint()
  if q.get('claimed') or q.get('ready') or q.get('passGated') or q.get('claimBlocked') or q.get('shardRequirements'):continue
  for task in q.get('tasks') or [q]:
   description=task.get('description','')
   investment=bool(INVESTMENT.fullmatch(description))
   if task.get('claimed') or task.get('target',0)<=task.get('current',0) or not (SLOT.fullmatch(description) or TIER.fullmatch(description) or investment):continue
   row=dict(id=task['id'],activity=description,current=task.get('current',0),target=task['target'],slot=bool(SLOT.fullmatch(description)),investment=investment)
   if investment:
    if len(q.get('tasks',[]))>1:continue
    row['requirements']=[r for r in objectives.upgrade_targets(initial,profile,quest_ids={q['id']},include_journeys=False) if r['kind']=='gear']
    tiers={r['target'] for r in row['requirements']}
    if len(tiers)==1:
     tier=next(iter(tiers))
     # Generic roster counts allow any character. Consider all owned choices
     # so missing pieces on the first five do not hide cheaper eligible units.
     row['requirements']=[dict(base=u['definition'],name=objectives.item_name('character',u['definition']),kind='gear',target=tier) for u in profile.get('roster',[]) if UNITS.get(u['definition'],{}).get('type')==1 and u.get('gear',1)<tier]
   rows.append(row)
 return sorted(rows,key=lambda row:(not row['slot'],row['target']-row['current'],row['id']))

def tier_cost(initial,profile,unit,base,one_slot=False,target=None,allow_training=False,missing=None):
 """Reserve the requested gear path and any admitted owned-droid training."""
 inventory=decode(first(initial,5,b''));gear=traincraft.counts(inventory,10);materials=traincraft.counts(inventory,5);credits=0
 def record(kind,id,quantity,owned,reason,path=()):
  if missing is not None:missing.append(dict(kind=kind,id=id,name=objectives.item_name('equipment' if kind=='equipment' else 'material',id) if kind in ('equipment','material') else id,quantity=quantity,owned=owned,reason=reason,path=list(path)))
 def consume(id,stack=()):
  nonlocal credits
  if gear.get(id,0)>0:gear[id]-=1;return True
  if id in stack:record('equipment',id,1,0,'Cyclic craft recipe',stack);return False
  recipe=traincraft.DATA['recipes'].get(traincraft.DATA['gearRecipes'].get(id,''),{})
  result=recipe.get('result') or {}
  if not recipe or recipe.get('craftRequirement') or recipe.get('requiredEraLevel') or recipe.get('unlockLevel',0)>profile.get('level',0) or result.get('minQuantity')!=1 or result.get('maxQuantity')!=1:
   record('equipment',id,1,0,'Missing owned piece or eligible craft path',stack);return False
  for c in recipe.get('ingredients',[]):
   qty=c.get('minQuantity',0)
   if type(qty)!=int or qty<=0 or qty!=c.get('maxQuantity'):return False
   if c['type']==11:
    if not all(consume(c['id'],stack+(id,)) for _ in range(qty)):return False
   elif c['type']==7:
    if materials.get(c['id'],0)<qty:record('material',c['id'],qty,materials.get(c['id'],0),'Insufficient owned crafting materials',stack+(id,));return False
    materials[c['id']]-=qty
   elif c['type']==3 and c['id']=='GRIND':credits+=qty
   else:return False
  return bool(recipe.get('ingredients'))
 slots={first(decode(r),2):text(decode(r),1) for r in unit.get(18,[]) if text(decode(r),1)}
 current=first(unit,19,1);target=target or current+1;needed_level=first(unit,9)
 for tier in range(current,target):
  equipment=upgrades.DATA['units'].get(base,{}).get(str(tier),[])
  occupied=slots if tier==current else {}
  if len(equipment)!=6 or any(slot not in range(6) or equipment[slot]!=id for slot,id in occupied.items()):record('metadata',base,tier,0,'Gear tier definition or occupied slot does not match');return None
  for slot,id in enumerate(equipment):
   if slot in occupied:continue
   meta=upgrades.DATA['equipment'].get(id,{})
   permitted_level=profile.get('level',0) if allow_training else first(unit,9)
   if not meta:record('metadata',id,1,0,'Unknown equipment definition');return None
   if meta.get('level',999)>permitted_level:record('level',base,meta.get('level',999),permitted_level,'Player/unit level requirement');return None
   if meta.get('rarity',8) not in (0,8) and meta['rarity']>first(unit,8):record('stars',base,meta['rarity'],first(unit,8),'Unit star requirement');return None
   if not consume(id):return None
   needed_level=max(needed_level,meta.get('level',0))
   if one_slot:return credits
 if needed_level>first(unit,9):
  training=traincraft.training(unit,base,needed_level,materials)
  if not training or training['target']<needed_level:record('training',base,needed_level,first(unit,9),'Owned training droids cannot reach the required level');return None
  credits+=training['credits']
 return credits

def input_plan(initial,profile,include_sources=False):
 if not initial.get(21):return []
 import shop,farming
 rows=[];offers=shop.offers(initial,profile) if include_sources else [];nodes=farming.nodes(initial,profile) if include_sources and 'energy' in profile else []
 raw_units={text(decode(raw),2).split(':')[0]:decode(raw) for raw in decode(first(initial,5,b'')).get(1,[])}
 rules=legacy_entry(initial,dict(requirements=[]))['requirements']
 for index,lesson in enumerate(plans(initial,profile)):
  if index%4==0:job_control.checkpoint()
  if not lesson.get('investment'):continue
  candidates=[]
  for req in lesson['requirements']:
   unit=raw_units.get(req['base'])
   if unit is None or not eligible_unit(unit,rules):continue
   missing=[];cost=tier_cost(initial,profile,unit,req['base'],target=req['target'],allow_training=True,missing=missing)
   for item in missing:
    ids={item['id'],*item['path']}
    item['offers']=[dict(key=o['key'],id=o['iconId'],name=o['name'],quantity=o['quantity'],currency=o['currency'],price=o['price']) for o in offers if o.get('iconId') in ids and o.get('iconType') in (7,11) and o['currency']!=2 and o['price']<=balance(profile,o['currency'])]
    names={item['name'],*(objectives.item_name('equipment',id) for id in item['path'])}
    item['farmingRoutes']=[dict(id=n['id'],name=n['name'],energyType=n['energyType'],cost=n['cost'],affordable=farming.energy(profile,n['energyType'])>=n['cost']) for n in sorted(nodes,key=lambda n:(n['cost'],n['id'])) if not n['blocked'] and names.intersection(farming.DROPS.get(n['id'],[]))][:5]
   candidates.append(dict(base=req['base'],name=req['name'],gearTarget=req['target'],credits=cost,ready=cost is not None and cost<=balance(profile,1),missing=missing))
  rows.append(dict(questId=lesson['id'],activity=lesson['activity'],current=lesson['current'],target=lesson['target'],candidates=candidates))
 return rows

def ready_investment(initial,profile,credit_limit):
 allowance=min(balance(profile,1),max(0,credit_limit))
 return any(c['credits'] is not None and c['credits']<=allowance for lesson in input_plan(initial,profile) for c in lesson['candidates'])

def inspect_investments(session,payload,progress):
 if payload:raise ValueError('Gear dependency inspection takes no options')
 profile=account_snapshot(session)
 return profile,dict(results=input_plan(session._initial,profile,include_sources=True),error=None,running=False,readOnly=True)

def run_investments(session,payload,progress):return run(session,payload,progress,investments_only=True)

def run(session,payload,progress,investments_only=False):
 if set(payload)-{'creditLimit','maxActions'}:raise ValueError('Unknown gear quest option')
 limit=payload.get('creditLimit',0);maximum=payload.get('maxActions',100)
 if type(limit)!=int or not 0<=limit<=10**12 or type(maximum)!=int or not 1<=maximum<=500:raise ValueError('Choose valid gear quest limits')
 profile=account_snapshot(session);results=[];spent=0;actions=0;error=None;excluded=set()
 for _ in range(maximum):
  job_control.checkpoint();lesson=next((q for q in plans(session._initial,profile) if q['id'] not in excluded and (not investments_only or q.get('investment'))),None)
  if not lesson:break
  choices=[];standard_rules=legacy_entry(session._initial,dict(requirements=[]))['requirements']
  for raw in decode(first(session._initial,5,b'')).get(1,[]):
   unit=decode(raw);base=text(unit,2).split(':')[0];tier=first(unit,19,1)
   if UNITS.get(base,{}).get('type')!=1 or not 1<=tier<13 or not eligible_unit(unit,standard_rules):continue
   investment=lesson.get('investment',False)
   required=next((r for r in lesson.get('requirements',[]) if r['base']==base and tier<r['target']),None)
   if investment and required is None:continue
   req=dict(base=base,name=(required or {}).get('name',UNITS.get(base,{}).get('name',base)),kind='gear',target=tier+1,slotCounter=lesson['slot'])
   # A roster investment counts units reaching its final tier, rather than
   # each intermediate tier-up. Verify the native counter at that boundary.
   if not investment or tier+1>=required['target']:req['questCounter']=dict(id=lesson['id'],current=lesson['current'],target=lesson['target'])
   rows=upgrades.quotes(session._initial,profile,'QUESTS',requirements=[req]);row=next(iter(rows),None)
   if not row:continue
   if lesson['slot']:
    if row['kind'] not in ('gear-slot','craft'):continue
    cost=row['credits'] if row['kind']=='gear-slot' else tier_cost(session._initial,profile,unit,base,one_slot=True)
   else:cost=tier_cost(session._initial,profile,unit,base,target=required['target'] if investment else None,allow_training=investment)
   if cost is not None and cost<=min(balance(profile,1),limit-spent):choices.append((cost,-first(unit,9),base,req))
  if not choices:
   reason='No complete path to the requested gear tier fits owned pieces, training droids, unit stars/player level and remaining credit limit' if lesson.get('investment') else 'No eligible owned gear slot or complete next gear tier fits current items, unit prerequisites and credit limit'
   excluded.add(lesson['id']);results.append(dict(activity=lesson['activity'],status='blocked',reason=reason));continue
  _,_,_,req=min(choices,key=lambda r:r[:3]);emit('Gear quest: '+lesson['activity']+' · '+req['name'])
  progress(dict(current=lesson['activity']+' · '+req['name'],results=list(results),actions=actions,creditsSpent=spent,running=True))
  def gear_progress(value):progress(dict(value,current=lesson['activity']+' · '+req['name'],creditsSpent=spent+value.get('creditsSpent',0),actions=actions+len(value.get('results',[]))))
  profile,result=upgrades.run(session,dict(legendGoal='QUESTS',creditLimit=max(0,limit-spent)),gear_progress,requirements=[req],max_actions=1,enrich_result=False,batch_slots=not lesson['slot'])
  spent+=result.get('creditsSpent',0);results+=result.get('results',[]);actions+=len(result.get('results',[]));error=result.get('error')
  if error:break
  if not result.get('results'):excluded.add(lesson['id'])
  progress(dict(results=list(results),actions=actions,creditsSpent=spent,running=True))
 return profile,dict(results=results,actions=actions,creditsSpent=spent,running=False,error=error)
