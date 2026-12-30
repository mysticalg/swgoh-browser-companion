"""Resource dependencies for the selected objective; never a buy-everything policy."""
from protocol import decode,first,text
import legends,objectives,upgrades,traincraft,unlocks,farming
from rewards import item_name,CATALOGUE as REWARD_CATALOGUE
import gzip,json,math
import job_control
from operation_log import emit
from pathlib import Path
with gzip.open(Path(__file__).with_name('mod-credit-rewards.json.gz'),'rt',encoding='utf8') as f:MOD_CREDITS=json.load(f)
PREFERRED_NODES={'SCV_001':'C01L:M01:N01:4:Mi03','SCV_002':'C01L:M07:N01:4:Mi02','SCV_005':'C01D:M09:N01:4:Mi03','SCV_006':'C01SP:M03:SHP01:4:Mi01','SCV_007':'C01L:M09:N01:4:Mi06','SCV_009':'C01SP:M03:SHP01:4:Mi05'}

def requirements(initial,profile,goal):
 # Journey guide prerequisites are prepared in their own Smart Complete stage.
 # Expanding them again while calculating ordinary material farming routes is
 # both redundant and, on large rosters, a very expensive graph walk.
 return next(g['requirements'] for g in legends.GOALS if g['id']==goal) if goal else objectives.upgrade_targets(initial,profile,include_journeys=False)

def needs(initial,profile,goal,include_scrap_inputs=False,include_quests=False):
 inventory=decode(first(initial,5,b''));gear=traincraft.counts(inventory,10);materials=traincraft.counts(inventory,5)
 units={text(decode(r),2).split(':')[0]:decode(r) for r in inventory.get(1,[])};needed={}
 def add(id,quantity):
  if quantity>0:needed[id]=needed.get(id,0)+quantity
 def equipment(id,quantity=1,seen=()):
  before=max(0,needed.get(id,0)-gear.get(id,0))
  add(id,quantity)
  missing=max(0,needed.get(id,0)-gear.get(id,0))-before
  if not missing or id in seen:return
  recipe=traincraft.DATA['recipes'].get(traincraft.DATA['gearRecipes'].get(id,''))
  if not recipe or recipe.get('craftRequirement'):return
  for c in recipe['ingredients']:
   q=c.get('minQuantity',0)*missing
   if c.get('minQuantity')!=c.get('maxQuantity'):continue
   if c['type']==11:equipment(c['id'],q,seen+(id,))
   elif c['type']==7:add(c['id'],q)
 for index,req in enumerate(requirements(initial,profile,goal)):
  if index%8==0:job_control.checkpoint()
  if req['kind'] not in ('star','relic','gear'):continue
  base=req['base'];unit=units.get(base,{});stars=first(unit,8);target=7 if req['kind']=='relic' else upgrades.gear_stars(base,first(unit,19,1),req['target'],stars) if req['kind']=='gear' else req['target']
  if req['kind']=='gear' and not unit:target=max(target,next((u['stars'] for u in unlocks.UNITS if u['base']==base),0))
  if stars<target:
   creation=next((u for u in unlocks.UNITS if u['base']==base),None)
   start=stars or (creation['stars'] if creation else 0)
   quantity=sum(legends.PROMOTION.get(str(i),0) for i in range(start,target))
   if not stars and creation:quantity+=sum(c.get('minQuantity',0) for c in creation['ingredients'] if c['type']==7)
   id='unitshard_'+base;needed[id]=max(needed.get(id,0),quantity)
  if req['kind'] not in ('relic','gear'):continue
  tier=first(unit,19,1)
  goal_tier=13 if req['kind']=='relic' else req['target']
  if tier<goal_tier:
   slots={first(decode(r),2) for r in unit.get(18,[])}
   for future_tier in range(tier,goal_tier):
    for index,id in enumerate(upgrades.DATA['units'].get(base,{}).get(str(future_tier),[])):
     if future_tier!=tier or index not in slots:equipment(id)
  if req['kind']!='relic':continue
  current=max(0,first(decode(first(unit,22,b'')),1,1)-2)
  if current<req['target']:
   for target_level in range(max(1,current+1),req['target']+1):
    for c in upgrades.DATA['relicRecipes'].get(str(target_level),[]):
     if c['type']==7:add(c['id'],c.get('minQuantity',0))
 if not goal or include_quests:
  import modquests
  for id,quantity in modquests.needs(initial,profile).items():
   job_control.checkpoint();add(id,quantity)
 if not goal:
  from quest_requirements import collected
  for quest in objectives.overview(initial,profile['serverTime']):
   if quest['claimed'] or quest['target']<=0 or quest['type']!=8:continue
   for gate in quest['shardRequirements']:
    id='unitshard_'+gate['base'];committed=collected(initial,gate['base'])-materials.get(id,0)
    needed[id]=max(needed.get(id,0),max(0,gate['quantity']-committed))
 from relic_deals import deals
 extra={}
 for offer in deals(initial,profile) if include_scrap_inputs else []:
  output=offer['output'];missing=max(0,needed.get(output,0)-materials.get(output,0))
  if missing:
   import math
   extra[offer['iconId']]=max(extra.get(offer['iconId'],0),math.ceil(missing*offer['quantity']/offer['expectedYield']))
 for id,quantity in extra.items():needed[id]=needed.get(id,0)+quantity
 return needed

def limits(profile,crystals):
 return {str(c['type']):(min(c['quantity'],crystals) if c['type']==2 else c['quantity']) for c in profile.get('currencies',[]) if c['type'] not in (3,13)}

def gear_farm_priority(initial,profile):
 """Yield to an owned-ready upgrade; otherwise source its actual missing inputs."""
 if not initial.get(21):return None
 # High-level accounts can expose hundreds of quest rows. The detailed gear
 # lesson planner expands upgrade targets for each investment quest and is
 # intentionally deferred for those accounts; the bounded material planner
 # below still covers its verified missing drops without monopolising the CPU.
 if len(initial.get(21,()))>120:return None
 import questgear
 lessons=questgear.input_plan(initial,profile)
 if any(c['ready'] for lesson in lessons for c in lesson['candidates']):return []
 for lesson in lessons:
  names=set()
  for candidate in lesson['candidates']:
   for missing in candidate['missing']:
    if missing['kind'] not in ('equipment','material'):continue
    names.add(missing['name']);names.update(item_name('equipment',id) for id in missing['path'])
  rows=[]
  for node in farming.nodes(initial,profile):
   coverage=names.intersection(farming.DROPS.get(node['id'],[]))
   if not node['blocked'] and coverage:rows.append(dict(node,economicPriority=-2,dependencyDropCoverage=len(coverage),questId=lesson['questId'],preparationFor=lesson['activity']))
  if rows:return rows
 return None

def farm_targets(initial,profile,goal,include_quests=False,required=None,priority_rows=None,priority_cached=False):
 if not goal and include_quests:
  priority=priority_rows if priority_cached else gear_farm_priority(initial,profile)
  if priority is not None:return priority
 inventory=decode(first(initial,5,b''));owned={**traincraft.counts(inventory,5),**traincraft.counts(inventory,10)}
 required=required if required is not None else (needs(initial,profile,goal,include_quests=True) if include_quests else needs(initial,profile,goal))
 missing={id for id,q in required.items() if owned.get(id,0)<q}
 from scavenger import DATA,ECONOMICS
 for conversion in DATA:
  output=conversion['output']['item']
  if output['id'] not in missing:continue
  preferred=ECONOMICS['preferred'].get(output['id'],{})
  missing.update(id for id,v in preferred.items() if v['rank']<=2)
 names={item_name('material' if id in REWARD_CATALOGUE['material'] or id.startswith(('unitshard_','SCV_','RM_')) else 'equipment',id) for id in missing}
 rows=[]
 import modquests
 credit_shortfall=max(0,modquests.credit_reserve(initial,profile)-farming.balance(profile,1)) if not goal or include_quests else 0
 for n in farming.nodes(initial,profile):
  credits=MOD_CREDITS.get(n['id'],0)
  if credit_shortfall and credits and not n['blocked']:
   rows.append(dict(n,economicPriority=-1,dependencyDropCoverage=1,creditPerSim=credits,creditShortfall=credit_shortfall));continue
  coverage=names.intersection(farming.DROPS.get(n['id'],[]))
  if n['blocked'] or not coverage:continue
  preferred=any(id in missing and n['id'].startswith(prefix) for id,prefix in PREFERRED_NODES.items())
  rows.append(dict(n,economicPriority=0 if preferred else 1,dependencyDropCoverage=len(coverage)))
 return rows

@farming.receipt_state.defer_resource_verification
def farm(session,goal,crystals,progress,include_quests=False):
 from protocol import account_snapshot,finish_snapshot
 from rewards import RewardTotals
 totals=RewardTotals();profile=account_snapshot(session);spent=0;sims=0;results=[];excluded=set();error=None;reason=None
 def report_farming(value):
  if not isinstance(value,dict):progress(value);return
  used=value.get('spent',0);count=value.get('sims',0)
  progress(dict(value,spent=spent+(max(0,used) if type(used) is int else 0),crystalsSpent=spent+(max(0,used) if type(used) is int else 0),sims=sims+(max(0,count) if type(count) is int else 0)))
 # Quest/mod dependency planning is invariant while this stage farms: no
 # roster or quest state changes occur inside it. Recomputing the complete
 # graph for every node batch was CPU-heavy and could starve the live output.
 required=needs(session._initial,profile,goal,include_quests=True) if include_quests else needs(session._initial,profile,goal)
 priority_cached=not goal and include_quests
 priority_rows=gear_farm_priority(session._initial,profile) if priority_cached else None
 emit('Material route plan ready · '+str(len(required))+' required item types')
 progress(dict(current='Required materials farming · route plan ready',running=True,results=list(results),sims=sims,crystalsSpent=spent))
 for iteration in range(200):
  job_control.checkpoint()
  if iteration and iteration%5==0:
   emit(f'Material farming · {sims} SIMs completed · {spent} crystals spent · route check {iteration}', 'info')
   progress(dict(current=f'Required materials farming · {sims} SIMs · {spent} crystals spent · route check {iteration}',running=True,results=list(results),sims=sims,crystalsSpent=spent))
  nodes=farm_targets(session._initial,profile,goal,include_quests=include_quests,required=required,priority_rows=priority_rows,priority_cached=priority_cached)
  candidates=[n for n in nodes if n['id'] not in excluded and not n.get('blocked')]
  allowance=min(max(0,crystals-spent),farming.balance(profile,2));quotes={}
  def eligible(row):
   if farming.energy(profile,row['energyType'])>=row['cost']:return True
   if allowance<=0:return False
   kind=row['energyType']
   # Cached gear-priority rows can outlive a cheap refill tier. Reprice from
   # held native caps once per energy kind; this never requests the account.
   if kind not in quotes:quotes[kind]=farming.refill_quote(session._initial,kind,profile['serverTime'])
   quote=quotes[kind]
   return bool(quote and type(quote.get('price')) is int and 0<quote['price']<=allowance)
  choices=[n for n in candidates if eligible(n)]
  if not choices:
   if candidates:reason='No useful route has enough current energy or an affordable allowed refill'
   elif nodes:reason='All useful routes are blocked or were already checked without progress'
   else:reason='No outstanding material farming route remains'
   status='blocked' if nodes else 'complete'
   results.append(dict(activity='Required materials farming',status=status,reason=reason))
   emit(f'Material farming {status} · {sims} SIMs completed · {spent} crystals spent · '+reason)
   progress(dict(current='Required materials farming · '+reason,running=True,results=list(results),sims=sims,crystalsSpent=spent))
   break
  # Actual drops are checked after each small batch; the dependency plan stays
  # fixed for this stage because no roster or quest state changes here.
  row=min(choices,key=lambda n:(farming.energy(profile,n['energyType'])<n['cost'],n['economicPriority'],-n.get('creditPerSim',0)/n['cost'],-n['dependencyDropCoverage'],n['cost'],n['id']))
  before=farming.balance(profile,2)
  before_credits=farming.balance(profile,1)
  maximum=min(10,math.ceil(row['creditShortfall']/row['creditPerSim'])) if row.get('creditPerSim') else 10
  profile,result=farming.run(session,dict(nodeId=row['id'],crystalLimit=max(0,crystals-spent),maxSims=maximum),report_farming,enrich_result=False)
  spent+=max(max(0,before-farming.balance(profile,2)),result.get('spent',0));sims+=max(0,result.get('sims',0));results.extend(result.get('results',[]))
  previous=totals.receipts;totals.restore(result);totals.receipts+=previous
  if row.get('creditPerSim') and farming.balance(profile,1)-before_credits<result.get('sims',0)*row['creditPerSim']:error='Mod-node credit reward did not match the game preview; stopped without retrying';break
  if result.get('error'):
   if result['error'].startswith('Farming rejected by the server'):
    excluded.add(row['id']);results.append(dict(activity=row['name'],nodeId=row['id'],energyType=row['energyType'],status='server-declined',reason=result['error']));continue
   error=result['error'];break
  if not result.get('sims'):excluded.add(row['id'])
  if spent>crystals:error='Crystal spending exceeded the objective allowance; stopped';break
  progress(dict(current=f'Required materials farming · {sims} SIMs completed · {spent} crystals spent',running=True,results=list(results),sims=sims,crystalsSpent=spent))
 plan=energy_plan(session._initial,profile,goal,include_quests=True) if include_quests else energy_plan(session._initial,profile,goal)
 results.extend(dict(activity=r['name']+' energy',status='available' if r['usefulNodes'] else 'no useful route',reason=f"{r['energy']} energy · {r['reason']}") for r in plan)
 return profile,dict(results=results,sims=sims,crystalsSpent=spent,error=error,reason=reason,running=False,energyPlan=plan,**totals.snapshot())

def energy_plan(initial,profile,goal,include_quests=False):
 all_nodes=farming.nodes(initial,profile);useful=farm_targets(initial,profile,goal,include_quests=True) if include_quests else farm_targets(initial,profile,goal);rows=[]
 for kind,name in ((1,'Regular'),(3,'Fleet'),(5,'Cantina'),(6,'Mod')):
  eligible=[n for n in useful if n['energyType']==kind];cleared=[n for n in all_nodes if n['energyType']==kind];available=farming.energy(profile,kind)
  reason='Useful objective farming routes available' if eligible else 'No cleared simulation node has a matching outstanding objective drop' if cleared else 'No eligible three-star simulation nodes found'
  if eligible and not any(n['cost']<=available for n in eligible):reason='Insufficient current energy; refill requires remaining crystal allowance'
  rows.append(dict(energyType=kind,name=name,energy=available,clearedNodes=len(cleared),usefulNodes=len(eligible),reason=reason,targets=[dict(id=n['id'],name=n['name'],cost=n['cost']) for n in eligible[:5]]))
 return rows

def preview(session,payload,progress):
 if payload:raise ValueError('Energy planning takes no options')
 from protocol import account_snapshot,finish_snapshot
 profile=account_snapshot(session)
 import modquests
 scopes=[dict(scope=text(decode(r),1),used=first(decode(r),2),purchases=first(decode(r),3)) for r in session._initial.get(33,[]) if 'PVE' in text(decode(r),1)]
 return finish_snapshot(session,profile),dict(energyPlan=energy_plan(session._initial,profile,None),modQuests=modquests.plans(session._initial,profile),missionLimits=scopes,results=[],running=False)

def farm_available(session,payload,progress):
 if payload:raise ValueError('Available-energy farming never buys refills')
 return farm(session,None,0,progress)

def convert_one(session,payload,progress):
 """Bounded objective conversion, also useful for validating newly available inputs."""
 from protocol import account_snapshot,finish_snapshot
 import scavenger
 if set(payload)-{'goal','material'}:raise ValueError('Unknown objective conversion option')
 goal=payload.get('goal','');material=payload.get('material','SCV_001')
 if goal and goal not in {g['id'] for g in legends.GOALS}:raise ValueError('Choose a supported goal')
 if material not in {c['output']['item']['id'] for c in scavenger.DATA}:raise ValueError('No game conversion exists for that material')
 profile=account_snapshot(session);required=needs(session._initial,profile,goal);held=traincraft.counts(decode(first(session._initial,5,b'')),5)
 if required.get(material,0)<=held.get(material,0):return finish_snapshot(session,profile),dict(results=[dict(activity=item_name('material',material),status='not needed')],running=False)
 # Retain all gear and lower signal-data reservations, but produce only one target output.
 trial={k:v for k,v in required.items() if not k.startswith('SCV_') and k!='RM_004'};trial[material]=held.get(material,0)+1
 return scavenger.run(session,trial,progress)


def galactic_war_needs(initial,profile):
 """Remaining shards to seven stars for known GW characters and ships only."""
 return shipment_shard_needs(initial,profile,{14})


def shipment_shard_needs(initial,profile,currencies):
 """Only known characters/ships below seven stars, sold for selected tokens."""
 import shop
 inventory=decode(first(initial,5,b''))
 units={text(decode(r),2).split(':')[0]:decode(r) for r in inventory.get(1,[])}
 catalogue={u['base']:u for u in unlocks.UNITS};needed={}
 for offer in shop.offers(initial,profile):
  id=offer.get('iconId','')
  if offer['currency'] not in currencies or offer.get('iconType')!=7 or not id.startswith('unitshard_'):continue
  base=id.removeprefix('unitshard_');creation=catalogue.get(base)
  if not creation or creation['type'] not in (1,2):continue
  stars=first(units.get(base,{}),8)
  if stars>=7:continue
  start=stars or creation['stars']
  quantity=sum(legends.PROMOTION.get(str(i),0) for i in range(start,7))
  if not stars:quantity+=sum(c.get('minQuantity',0) for c in creation['ingredients'] if c['type']==7 and c['id']==id and c.get('minQuantity')==c.get('maxQuantity'))
  if quantity>0:needed[id]=quantity
 return needed


def combat_unlock_targets(initial,profile,character_base=None):
 """Named actors for active character-quest combat, including shard-gated rewards."""
 import questcombat
 owned={u['definition'] for u in profile.get('roster',[])};wanted=set()
 for row in questcombat.conditions(initial,profile):
  if not row.get('characterQuest') or row.get('remaining',0)<=0 or character_base is not None and row['characterQuest'].get('base')!=character_base:continue
  wanted.update(row.get('requiredBases') or ([row['base']] if row.get('base') else []))
  hint=row.get('unlockHint') or {}
  if hint.get('base'):wanted.add(hint['base'])
 return wanted-owned
