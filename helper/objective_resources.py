"""Resource dependencies for the selected objective; never a buy-everything policy."""
from protocol import decode,first,text
import legends,objectives,upgrades,traincraft,unlocks,farming
from rewards import item_name
PREFERRED_NODES={'SCV_001':'C01L:M01:N01:4:Mi03','SCV_002':'C01L:M07:N01:4:Mi02','SCV_005':'C01D:M09:N01:4:Mi03','SCV_006':'C01SP:M03:N01:4:Mi01','SCV_007':'C01L:M09:N01:4:Mi06','SCV_009':'C01SP:M03:N01:4:Mi05'}

def requirements(initial,profile,goal):
 return next(g['requirements'] for g in legends.GOALS if g['id']==goal) if goal else objectives.upgrade_targets(initial,profile)

def needs(initial,profile,goal,include_scrap_inputs=False):
 inventory=decode(first(initial,5,b''));gear=traincraft.counts(inventory,10);materials=traincraft.counts(inventory,5)
 units={text(decode(r),2).split(':')[0]:decode(r) for r in inventory.get(1,[])};needed={}
 def add(id,quantity):
  if quantity>0:needed[id]=needed.get(id,0)+quantity
 def equipment(id,quantity=1,seen=()):
  add(id,quantity)
  missing=max(0,quantity-gear.get(id,0))
  if not missing or id in seen:return
  recipe=traincraft.DATA['recipes'].get(traincraft.DATA['gearRecipes'].get(id,''))
  if not recipe or recipe.get('craftRequirement'):return
  for c in recipe['ingredients']:
   q=c.get('minQuantity',0)*missing
   if c.get('minQuantity')!=c.get('maxQuantity'):continue
   if c['type']==11:equipment(c['id'],q,seen+(id,))
   elif c['type']==7:add(c['id'],q)
 for req in requirements(initial,profile,goal):
  if req['kind'] not in ('star','relic'):continue
  base=req['base'];unit=units.get(base,{});stars=first(unit,8);target=7 if req['kind']=='relic' else req['target']
  if stars<target:
   creation=next((u for u in unlocks.UNITS if u['base']==base),None)
   start=stars or (creation['stars'] if creation else 0)
   quantity=sum(legends.PROMOTION.get(str(i),0) for i in range(start,target))
   if not stars and creation:quantity+=sum(c.get('minQuantity',0) for c in creation['ingredients'] if c['type']==7)
   add('unitshard_'+base,quantity)
  if req['kind']!='relic' or not unit:continue
  tier=first(unit,19,1)
  if tier<13:
   slots={first(decode(r),2) for r in unit.get(18,[])}
   for future_tier in range(tier,13):
    for index,id in enumerate(upgrades.DATA['units'].get(base,{}).get(str(future_tier),[])):
     if future_tier!=tier or index not in slots:equipment(id)
  current=max(0,first(decode(first(unit,22,b'')),1,1)-2)
  if current<req['target']:
   for target_level in range(max(1,current+1),req['target']+1):
    for c in upgrades.DATA['relicRecipes'].get(str(target_level),[]):
     if c['type']==7:add(c['id'],c.get('minQuantity',0))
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

def farm_targets(initial,profile,goal):
 inventory=decode(first(initial,5,b''));owned={**traincraft.counts(inventory,5),**traincraft.counts(inventory,10)}
 missing={id for id,q in needs(initial,profile,goal).items() if owned.get(id,0)<q}
 from scavenger import DATA,ECONOMICS
 for conversion in DATA:
  output=conversion['output']['item']
  if output['id'] not in missing:continue
  preferred=ECONOMICS['preferred'].get(output['id'],{})
  missing.update(id for id,v in preferred.items() if v['rank']<=2)
 names={item_name('material' if id.startswith(('unitshard_','SCV_','RM_')) else 'equipment',id) for id in missing}
 rows=[]
 for n in farming.nodes(initial,profile):
  coverage=names.intersection(farming.DROPS.get(n['id'],[]))
  if n['blocked'] or not coverage:continue
  preferred=any(id in missing and n['id'].startswith(prefix) for id,prefix in PREFERRED_NODES.items())
  rows.append(dict(n,economicPriority=0 if preferred else 1,dependencyDropCoverage=len(coverage)))
 return rows

def farm(session,goal,crystals,progress):
 from protocol import account_snapshot,finish_snapshot
 profile=account_snapshot(session);spent=0;results=[];excluded=set();error=None
 for _ in range(200):
  nodes=farm_targets(session._initial,profile,goal)
  choices=[n for n in nodes if n['id'] not in excluded and (farming.energy(profile,n['energyType'])>=n['cost'] or spent<crystals)]
  if not choices:break
  # Actual drops are checked and dependencies rebuilt after each small batch.
  row=min(choices,key=lambda n:(farming.energy(profile,n['energyType'])<n['cost'],n['economicPriority'],-n['dependencyDropCoverage'],n['cost'],n['id']))
  before=farming.balance(profile,2)
  profile,result=farming.run(session,dict(nodeId=row['id'],crystalLimit=max(0,crystals-spent),maxSims=10),progress,enrich_result=False)
  spent+=max(max(0,before-farming.balance(profile,2)),result.get('spent',0));results.extend(result.get('results',[]))
  if result.get('error'):error=result['error'];break
  if not result.get('sims'):excluded.add(row['id'])
  if spent>crystals:error='Crystal spending exceeded the objective allowance; stopped';break
 return finish_snapshot(session,profile),dict(results=results,crystalsSpent=spent,error=error,running=False)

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
