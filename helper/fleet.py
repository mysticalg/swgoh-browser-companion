"""Ship blueprints, owned-resource ship progression and Fleet event readiness."""
from protocol import decode,first,text,field,RpcError,account_snapshot,finish_snapshot
import traincraft,shop,unlocks,events,job_control,farming
from rewards import RewardTotals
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

def ready(initial,profile):
 return unlocks.unlock_quote(initial,profile,bases=SHIPS)['units']

def run(session,payload,progress,requirements=None,initial_profile=None,*,activations_only=False):
 if set(payload)-{'shipCreditLimit','shopLimits','maxUpgrades'}:raise ValueError('Unknown Fleet option')
 budget=credits.validate(payload.get('shipCreditLimit',credits.FULL),19);limits=credits.shop_limits(payload.get('shopLimits',{}),shop.CURRENCIES.values(),defaults='shopLimits' not in payload)
 maximum=payload.get('maxUpgrades',300)
 if type(maximum)!=int or not 1<=maximum<=300:raise ValueError('Choose 1–300 ship upgrades')
 profile=initial_profile if initial_profile is not None else account_snapshot(session)
 results=[];spent=0;error=None;shop_spent={};unlocked=[];totals=RewardTotals()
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
 keys=[r['key'] for r in blueprints(session._initial,profile)] if targets is None and not activations_only else []
 if keys:
  profile,purchases=shop.buy(session,dict(limits=limits,offerKeys=keys),progress)
  results.extend(purchases['results']);shop_spent=purchases['spent'];error=purchases.get('error')
 for _ in range(maximum):
  if error:break
  job_control.checkpoint()
  available=credits.remaining(budget,profile,19,spent)
  inventory=decode(first(session._initial,5,b''));materials=traincraft.counts(inventory,5);row=None
  for q in ready(session._initial,profile):
   if targets is not None and q['base'] not in targets:continue
   cost=sum(c['quantity'] for c in q['costs'])
   if q['type']==2 and all(c['currency']==19 for c in q['costs']) and cost<=available:
    row=dict(kind='unlock',base=q['base'],recipe=q['recipe'],credits=cost,materials=q['shards']);break
  if not row and activations_only:break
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
    if quote['kind']=='training' and quote['credits']>available:
     remaining=available;xp=training_cost=0;selected=[];rates=quote['costByMaterial'];xps=quote['xpByMaterial']
     for material in sorted(quote['materials'],key=lambda m:(rates[m['id']]/xps[m['id']],-xps[m['id']],m['id'])):
      rate=rates[material['id']];xp_rate=xps[material['id']];qty=min(material['quantity'],remaining//rate)
      if qty<=0:continue
      selected.append(dict(id=material['id'],quantity=qty));remaining-=qty*rate;training_cost+=qty*rate;xp+=qty*xp_rate
     if not selected:continue
     quote['materials']=selected;quote['credits']=training_cost;quote['expectedXp']=first(unit,10)+xp
     table=traincraft.DATA['xpTables'].get(traincraft.DATA['unitXpTables'].get(base,''),{})
     if table:
      quote['expectedXp']=min(quote['expectedXp'],max(table.values()))
      quote['target']=min(quote['target'],max((int(index)+1 for index,value in table.items() if value<=quote['expectedXp']),default=first(unit,9)))
    if quote['credits']<=available:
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
   verified=(bool(unit) and any(u.get('definition')==row['base'] for u in profile.get('roster',[]))) if row['kind']=='unlock' else first(unit,8)==row['target'] if row['kind']=='star' else first(unit,10)>=row['expectedXp']
   if row['kind']=='training':verified=verified and first(unit,9)>=row['target']
   after_materials=traincraft.counts(inv,5)
   costs_match=debit==row['credits'] and all(before_materials.get(m['id'],0)-after_materials.get(m['id'],0)==m['quantity'] for m in row['materials']) and all(balance(profile,k)==before.get(k,0) for k in set(before)|{c['type'] for c in profile['currencies']} if k!=19)
   counters={text(decode(r),1):decode(r) for r in session._initial.get(21,[])}
   changes=[dict(questId=id,before=current,current=first(counters.get(id,{}),2),verified=id in counters and (first(counters[id],2)>current or bool(first(counters[id],4)))) for id,current in row.get('questCounters',{}).items()]
   counter_match=all(c['verified'] for c in changes)
   result=dict(activity=NAMES.get(row['base'],row['base'])+' '+row['kind'],status='upgraded' if verified and costs_match and counter_match else 'unverified',shipCredits=max(0,debit),target=row.get('target'),currentLevel=first(unit,9),currentStars=first(unit,8))
   if row['kind']=='unlock' and verified and costs_match:
    base=row['base'];name=NAMES.get(base,base);unlocked.append(base);totals.add('Ships',base,name,1)
    result.update(activity=name+' activation',status='unlocked',base=base)
    emit('Ship activated · '+name,'success',[dict(category='Ships',id=base,name=name,quantity=1)],'Rewards')
   if changes:result['questProgress']=changes
   results.append(result)
   for change in changes:emit(f"Ship promotion quest: {change['before']} → {change['current']}"+(' verified' if change['verified'] else ' (no saved progress)'),'success' if change['verified'] else 'warning')
   if not verified or not costs_match:error='Ship upgrade or cost did not match the preview; stopped without retrying'
   elif not counter_match:error='Ship promotion quest counter did not advance; stopped without retrying'
  except RpcError as failure:error=f'Ship upgrade rejected (server code {failure.code}); stopped without retrying'
  except Exception:error='Ship upgrade could not be confirmed; stopped without retrying'
  report()
 return finish_snapshot(session,profile),dict(results=results,unlocked=len(unlocked),unlockedShips=unlocked,shipCreditsSpent=spent,spent=shop_spent,running=False,error=error,**totals.snapshot())

# Campaign type C01SP and energy 3 must both match. Event ships do not
# spend fleet energy and are never selected as campaign farming nodes.
def _fleet_nodes(nodes):
 return [r for r in nodes if r['energyType']==3 and farming.MISSIONS.get(r['id'],{}).get('campaign')=='C01SP']

def pending_clears(initial):
 """Saved open Fleet missions below three stars, respecting native parent locks."""
 from campaigns import locked_scopes,scope_lock
 scopes=locked_scopes(initial)
 return any(3<=first(status,2)<7 and mission and mission['campaign']=='C01SP' and not scope_lock(mission,scopes)
            for status in (decode(raw) for raw in initial.get(62,[]))
            for mission in (farming.MISSIONS.get(events.mission_key(decode(first(status,1,b'')))),))

def clear_missions(session,payload,progress):
 """Use the shared three-star runner, restricted to Fleet campaign missions."""
 import campaigns
 ids={key for key,m in farming.MISSIONS.items() if m['campaign']=='C01SP'}
 return campaigns.run(session,payload,progress,included=ids)

def first_clear_target(initial):
 """Select an open campaign battle ahead of independent commander training."""
 from campaigns import locked_scopes,scope_lock
 commanders={'PR01ACKBAR_GND_A':'Admiral Ackbar','PR02TARKIN_GND_A':'Grand Moff Tarkin','PR03WINDU_GND_A':'Mace Windu'}
 training=[];battles=[];scopes=locked_scopes(initial)
 for raw in initial.get(62,[]):
  status=decode(raw);ident=decode(first(status,1,b''));campaign=text(ident,1);progress=first(status,2)
  if campaign not in ('SHIP_EVENTS','C01SP') or not text(ident,5) or not 3<=progress<7:continue
  key=events.mission_key(ident);m=farming.MISSIONS.get(key)
  if not m or scope_lock(m,scopes):continue
  if campaign=='SHIP_EVENTS' and m['map']=='PRELUDE' and progress==3 and m['node'] in commanders:
   training.append((m['node'],m['mission'],commanders[m['node']],key))
  elif campaign=='C01SP':
   costs=m['cost']
   if m['conditionalCost'] or len(costs)!=1:continue
   c=costs[0];price=c.get('minQuantity',0)
   if (events.ENERGY_IDS.get(c.get('id'))!=3 or c.get('type')!=8 or price<=0 or price!=c.get('maxQuantity')):continue
   label=events.localize(m['nameKey']) or m['mission']
   battles.append((m['difficulty'],m['map'],m['mission'],key,label,progress,price,first(status,4)==1))
 if battles:
  difficulty,_,_,key,mission,progress,cost,override=min(battles)
  return dict(key=key,training=False,label=f"{mission} ({'Hard' if difficulty==5 else 'Normal'})",
              stars=progress-4 if progress in (5,6) else 0,cost=cost,simOverride=override)
 if training:
  _,tier,name,key=min(training)
  return dict(key=key,training=True,label=f"{name}, tier {int(tier.removeprefix('TIER_'))}",cost=0)

def _first_clear(initial):
 target=first_clear_target(initial)
 if target:
  if target['training']:return f"Complete Fleet Commander Training for {target['label']} in the game."
  if target.get('simOverride'):return f"Fleet Battles {target['label']} has an account SIM grant. Checking its cost and attempts."
  return f"Fleet Battles {target['label']} needs a three-star clear ({target['cost']} fleet energy). Smart Complete or Campaign three-star clears can unlock it."
 return 'Complete Fleet Commander Training through Endurance, then earn three stars on a Fleet Battles node in the game.'

def readiness(initial,profile,nodes=None):
 rows=_fleet_nodes(farming.nodes(initial,profile) if nodes is None else nodes)
 energy=farming.energy(profile,3);available=[r for r in rows if not r.get('blocked')]
 owned={u['definition'] for u in profile.get('roster',[]) if u['definition'] in SHIPS}
 eligible=ready(initial,profile);reason=None
 if not rows:
  reason='Fleet Battles opens at player level 60.' if profile.get('level',0)<60 else _first_clear(initial)
 elif not available:reason='All cleared fleet nodes are locked or out of attempts.'
 elif not balance(profile,15):reason='No SIM tickets remain.'
 elif energy<min(r['cost'] for r in available):reason='Waiting for fleet energy.'
 return dict(energy=energy,cleared=len(rows),available=len(available),owned=len(owned),
             nextMission=first_clear_target(initial) if profile.get('level',0)>=60 else None,
             capitalShips=sum(bool(SHIPS[b].get('capital')) for b in owned),
             ready=[q['name'] for q in eligible],reason=reason)

def _energy_choice(initial,profile,rows,excluded):
 owned={u['definition']:u for u in profile.get('roster',[])}
 amounts=traincraft.counts(decode(first(initial,5,b'')),5)
 # Closest unlock with crew first, then ships with missing pilots, then
 # non-maxed ships. Once hard attempts run out, use ordinary cleared nodes.
 priorities={}
 for u in unlocks.UNITS:
  base=u['base']
  if base not in SHIPS:continue
  if base in owned:
   if owned[base].get('stars',0)<7:priorities[u['name']]=(2,0)
   continue
  item=next((i for i in u['ingredients'] if i['type']==7 and i['id']=='unitshard_'+base),None)
  if not item:continue
  need=item['minQuantity']-amounts.get(item['id'],0)
  if need>0:priorities[u['name']]=(int(bool(set(SHIPS[base].get('crew',[]))-owned.keys())),need)
 available=farming.energy(profile,3);choices=[]
 for node in rows:
  if node.get('blocked') or node['id'] in excluded or not 0<node['cost']<=available:continue
  mission=farming.MISSIONS[node['id']]
  drops=[(*priorities[name],name) for name in farming.DROPS.get(node['id'],[]) if name in priorities]
  priority,need,name=min(drops,default=(3 if mission['difficulty']==4 else 4,0,''))
  score=(priority,need,available%node['cost'],node['cost'],node['id'])
  choices.append((score,node,name))
 return min(choices,key=lambda item:item[0])[1:] if choices else (None,None)

def spend_energy(session,progress):
 """Use only held fleet energy and tickets on currently SIM-eligible missions."""
 profile=account_snapshot(session);identity=str(profile.get('allyCode') or '')
 totals=RewardTotals();rows=[];sims=spent=energy=0;error=None;excluded=set();reason=None
 def report(running):
  return dict(results=list(rows),sims=sims,energyUsed=energy,energyRemaining=farming.energy(profile,3),
              crystalsSpent=spent,running=running,error=error,reason=reason,**totals.snapshot())
 while sims<1000:
  job_control.checkpoint()
  nodes=_fleet_nodes(farming.nodes(session._initial,profile))
  node,target=_energy_choice(session._initial,profile,nodes,excluded)
  tickets=balance(profile,15)
  if not node or tickets<=0:
   reason=readiness(session._initial,profile,nodes=nodes)['reason'] or 'No more verified fleet attempts are available.'
   break
  mission=farming.MISSIONS[node['id']]
  limited=bool(mission['cap'] or mission['cooldown'])
  before=farming.energy(profile,3);before_crystals=balance(profile,2)
  used=events.attempt_usage(session._initial,mission,profile['serverTime']) if limited else None
  limit=min(1000-sims,tickets,before//node['cost'],1 if limited else 20)
  # No crystal allowance, no refreshes of capped nodes and no reuse of a
  # stale cap count. Farming revalidates the account, node, cost and receipt.
  profile,outcome=farming.run(session,dict(nodeId=node['id'],crystalLimit=0,maxSims=limit),
                             progress,enrich_result=False,expected_account=identity or None)
  receipts=totals.receipts;totals.restore(outcome);totals.receipts+=receipts
  spent+=max(0,before_crystals-balance(profile,2),outcome.get('spent',0))
  count=outcome.get('sims',0);error=outcome.get('error')
  if spent or outcome.get('refills') or outcome.get('pendingVerification') or str(profile.get('allyCode') or '')!=identity:
   error='Fleet SIM account or cost could not be confirmed. Stopped without retrying.'
  if error:
   rows.append(dict(activity='Fleet energy',status='unverified',reason=error));break
  if not count:
   excluded.add(node['id']);continue
  if type(count)!=int or count<0 or count>limit:
   error='Unexpected fleet SIM count. Stopped without retrying.'
   rows.append(dict(activity='Fleet energy',status='unverified',reason=error));break
  sims+=count;energy+=count*node['cost']
  rows.append(dict(activity='Fleet energy',status='completed',nodeId=node['id'],node=node['name'],
                   energyType=3,sims=count,energy=count*node['cost'],blueprint=target))
  if limited:
   current=events.attempt_usage(session._initial,mission,profile['serverTime'])
   if used is None or current is None or current!=used+count:excluded.add(node['id'])
  if farming.energy(profile,3)>=before and balance(profile,15)>=tickets:excluded.add(node['id'])
  progress(report(True))
 if not sims and reason:rows.append(dict(activity='Fleet energy',status='waiting',reason=reason))
 if sims:emit(f"Fleet · {sims} SIMs · {energy} energy used · {farming.energy(profile,3)} left",'success')
 elif reason:emit(f"Fleet · {farming.energy(profile,3)} energy · {reason}")
 return profile,report(False)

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
