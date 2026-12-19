"""Ship blueprints, owned-resource ship progression and Fleet event readiness."""
from protocol import decode,first,text,field,RpcError,account_snapshot,finish_snapshot
import traincraft,shop,unlocks,events
import credit_policy as credits
from farming import balance
from operation_log import emit
SHIPS={k:v for k,v in events.UNITS.items() if v.get('type')==2}
NAMES={u['base']:u['name'] for u in unlocks.UNITS}

def overview(initial,profile):
 owned={u['definition']:u for u in profile.get('roster',[])}
 rows=[]
 for base,meta in SHIPS.items():
  unit=owned.get(base);missing=[b for b in meta.get('crew',[]) if b not in owned]
  rows.append(dict(base=base,name=NAMES.get(base,base),owned=bool(unit),stars=unit.get('stars',0) if unit else 0,level=unit.get('level',0) if unit else 0,missingCrew=missing))
 return rows

def blueprints(initial,profile):
 owned={u['definition']:u for u in profile.get('roster',[])}
 return [r for r in shop.offers(initial,profile) if r.get('kind')=='shipment' and r.get('iconType')==7 and r.get('iconId','').startswith('unitshard_') and r['iconId'][10:] in SHIPS and owned.get(r['iconId'][10:],{}).get('stars',0)<7]

def run(session,payload,progress,requirements=None,initial_profile=None):
 if set(payload)-{'shipCreditLimit','shopLimits','maxUpgrades'}:raise ValueError('Unknown Fleet option')
 budget=credits.validate(payload.get('shipCreditLimit',credits.FULL),19);limits=credits.shop_limits(payload.get('shopLimits',{}),shop.CURRENCIES.values())
 maximum=payload.get('maxUpgrades',300)
 if type(maximum)!=int or not 1<=maximum<=300:raise ValueError('Choose 1–300 ship upgrades')
 profile=initial_profile if initial_profile is not None else account_snapshot(session)
 results=[];spent=0;error=None;shop_spent={}
 targets=None
 if requirements is not None:
  targets={}
  for req in requirements:
   if req['base'] not in SHIPS or req['kind'] not in ('level','star'):continue
   unit=targets.setdefault(req['base'],{})
   unit[req['kind']]=max(unit.get(req['kind'],0),req['target'])
   if req['kind']=='star':
    if req.get('questCounter'):unit.setdefault('counterIds',set()).add(req['questCounter']['id'])
    else:unit['specificStar']=True
 def report():progress(dict(current='Ship unlocks and upgrades',results=list(results),shipCreditsSpent=spent,spent=dict(shop_spent),running=True))
 # Reuse the shop's validated prices and per-currency receipt verification.
 keys=[r['key'] for r in blueprints(session._initial,profile)] if targets is None else []
 if keys:
  profile,purchases=shop.buy(session,dict(limits=limits,offerKeys=keys),progress)
  results.extend(purchases['results']);shop_spent=purchases['spent'];error=purchases.get('error')
 for _ in range(maximum):
  if error:break
  available=credits.remaining(budget,profile,19,spent)
  inventory=decode(first(session._initial,5,b''));materials=traincraft.counts(inventory,5);row=None
  for q in unlocks.unlock_quote(session._initial,profile)['units']:
   if targets is not None and q['base'] not in targets:continue
   cost=sum(c['quantity'] for c in q['costs'])
   if q['type']==2 and all(c['currency']==19 for c in q['costs']) and cost<=available:
    row=dict(kind='unlock',base=q['base'],recipe=q['recipe'],credits=cost,materials=q['shards']);break
  if not row:
   for raw in inventory.get(1,[]):
    unit=decode(raw);base=text(unit,2).split(':')[0]
    if base not in SHIPS:continue
    if targets is not None and base not in targets:continue
    target=targets.get(base,{}) if targets is not None else dict(star=7,level=85)
    level_target=min(target.get('level',first(unit,9)),profile.get('level',85),85)
    counters={text(decode(r),1):decode(r) for r in session._initial.get(21,[])}
    pending_counters={id:first(counters[id],2) for id in target.get('counterIds',()) if id in counters and not first(counters[id],4) and first(counters[id],3)>first(counters[id],2)}
    star_target=target.get('star',first(unit,8))
    if target.get('counterIds') and not pending_counters and not target.get('specificStar'):star_target=first(unit,8)
    quote=traincraft.promotion(unit,base,star_target,materials) or traincraft.training(unit,base,level_target,materials)
    if not quote:continue
    if quote['kind']=='training' and quote['credits']>budget-spent:
     available=max(0,budget-spent);xp=credits=0;selected=[];rates=quote['costByMaterial'];xps=quote['xpByMaterial']
     for material in sorted(quote['materials'],key=lambda m:(rates[m['id']]/xps[m['id']],-xps[m['id']],m['id'])):
      rate=rates[material['id']];xp_rate=xps[material['id']];qty=min(material['quantity'],available//rate)
      if qty<=0:continue
      selected.append(dict(id=material['id'],quantity=qty));available-=qty*rate;credits+=qty*rate;xp+=qty*xp_rate
     if not selected:continue
     quote['materials']=selected;quote['credits']=credits;quote['expectedXp']=first(unit,10)+xp
     table=traincraft.DATA['xpTables'].get(traincraft.DATA['unitXpTables'].get(base,''),{})
     if table:
      quote['expectedXp']=min(quote['expectedXp'],max(table.values()))
      quote['target']=min(quote['target'],max((int(index)+1 for index,value in table.items() if value<=quote['expectedXp']),default=first(unit,9)))
    if quote['credits']<=budget-spent:
     row=dict(quote,base=base,unitId=text(unit,1))
     if quote['kind']=='star' and pending_counters:row['questCounters']=pending_counters
     break
  if not row:break
  emit('Fleet: '+NAMES.get(row['base'],row['base'])+' '+row['kind']);report()
  before={c['type']:c['quantity'] for c in profile['currencies']};before_materials=materials
  try:
   if row['kind']=='unlock':service='CraftingRpc';method='Craft';request=field(1,row['recipe'])
   else:
    service='UnitRpc';method='PromoteUnit' if row['kind']=='star' else 'TrainUnit';request=field(1,row['unitId'])
    if row['kind']=='training':request+=b''.join(field(3,field(1,m['id'])+field(2,m['quantity'])) for m in row['materials'])
   session.rpc(service,method,request);profile=account_snapshot(session);debit=before.get(19,0)-balance(profile,19);spent+=max(0,debit)
   inv=decode(first(session._initial,5,b''));unit=next((decode(r) for r in inv.get(1,[]) if text(decode(r),2).split(':')[0]==row['base']),{})
   verified=bool(unit) if row['kind']=='unlock' else first(unit,8)==row['target'] if row['kind']=='star' else first(unit,10)>=row['expectedXp']
   if row['kind']=='training':verified=verified and first(unit,9)>=row['target']
   after_materials=traincraft.counts(inv,5)
   costs_match=debit==row['credits'] and all(before_materials.get(m['id'],0)-after_materials.get(m['id'],0)==m['quantity'] for m in row['materials']) and all(balance(profile,k)==v for k,v in before.items() if k!=19)
   counters={text(decode(r),1):decode(r) for r in session._initial.get(21,[])}
   changes=[dict(questId=id,before=current,current=first(counters.get(id,{}),2),verified=id in counters and (first(counters[id],2)>current or bool(first(counters[id],4)))) for id,current in row.get('questCounters',{}).items()]
   counter_match=all(c['verified'] for c in changes)
   result=dict(activity=NAMES.get(row['base'],row['base'])+' '+row['kind'],status='upgraded' if verified and costs_match and counter_match else 'unverified',shipCredits=max(0,debit),target=row.get('target'),currentLevel=first(unit,9),currentStars=first(unit,8))
   if changes:result['questProgress']=changes
   results.append(result)
   for change in changes:emit(f"Ship promotion quest: {change['before']} → {change['current']}"+(' verified' if change['verified'] else ' (no saved progress)'),'success' if change['verified'] else 'warning')
   if not verified or not costs_match:error='Ship upgrade or cost did not match the preview; stopped without retrying'
   elif not counter_match:error='Ship promotion quest counter did not advance; stopped without retrying'
  except RpcError as failure:error=f'Ship upgrade rejected (server code {failure.code}); stopped without retrying'
  except Exception:error='Ship upgrade could not be confirmed; stopped without retrying'
  report()
 return finish_snapshot(session,profile),dict(results=results,shipCreditsSpent=spent,spent=shop_spent,running=False,error=error)

def quest_upgrades(session,payload,progress):
 """Use owned resources for actual ship quest dependencies, without shipments."""
 if set(payload)-{'shipCreditLimit'}:raise ValueError('Unknown ship quest option')
 from objectives import upgrade_targets,overview
 profile=account_snapshot(session)
 before_crystals=balance(profile,2)
 requirements=[r for r in upgrade_targets(session._initial,profile) if r['base'] in SHIPS and r['kind'] in ('level','star')]
 if not requirements:return finish_snapshot(session,profile),dict(results=[],shipCreditsSpent=0,crystalsSpent=0,running=False,error=None)
 before={q['id']:q for q in overview(session._initial,profile['serverTime'])}
 # No mutation occurs during requirement planning. Reuse this same account
 # snapshot instead of refreshing it again when entering the Fleet runner.
 profile,result=run(session,dict(shipCreditLimit=payload.get('shipCreditLimit',balance(profile,19)),maxUpgrades=100),progress,requirements=requirements,initial_profile=profile)
 after={q['id']:q for q in overview(session._initial,profile['serverTime'])}
 changes=[]
 for id,q in before.items():
  old={t['id']:t.get('current',0) for t in q.get('tasks',[])}
  for task in after.get(id,{}).get('tasks',[]):
   if task.get('current',0)>old.get(task['id'],0):changes.append(dict(questId=id,taskId=task['id'],before=old.get(task['id'],0),current=task['current']))
  if after.get(id,{}).get('current',0)>q['current']:changes.append(dict(questId=id,before=q['current'],current=after[id]['current']))
 result['questProgress']=changes
 result['crystalsSpent']=max(0,before_crystals-balance(profile,2))
 pending=[];roster={u['definition']:u for u in profile.get('roster',[])}
 for req in requirements:
  current=roster.get(req['base'],{}).get('level' if req['kind']=='level' else 'stars',0)
  if current>=req['target']:continue
  reason='Player level cap' if req['kind']=='level' and profile.get('level',85)<req['target'] else 'Needs owned ship training droids or ship building materials within the allowance' if req['kind']=='level' else 'Needs additional ship blueprints or unlock requirements'
  pending.append(dict(activity=req['name']+' '+req['kind'],status='blocked',current=current,target=req['target'],reason=reason))
 result['results'].extend(pending)
 return profile,result
