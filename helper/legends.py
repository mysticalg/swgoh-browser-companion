"""Galactic Legend goal selection and prerequisite-based shard priorities from game metadata."""
import gzip,json
from pathlib import Path
from protocol import decode,first,text
import farming
from unlocks import UNITS
with gzip.open(Path(__file__).with_name('legend-goals.json.gz'),'rt',encoding='utf8') as f:GOALS=json.load(f)
with open(Path(__file__).with_name('promotion-shard-costs.json'),encoding='utf8') as f:PROMOTION=json.load(f)

def plans(initial,profile,*,nodes=None):
 if nodes is None:nodes=farming.nodes(initial,profile)
 roster={u['definition']:u for u in profile.get('roster',[])};materials={text(decode(r),1):first(decode(r),2) for r in decode(first(initial,5,b'')).get(5,[])};rows=[]
 for goal in GOALS:
  requirements=[]
  for r in goal['requirements']:
   unit=roster.get(r['base']);current=unit.get('relic' if r['kind']=='relic' else 'stars',0) if unit else 0;met=bool(unit) and r['kind']!='unknown' and current>=r['target'];needs_shards=not unit or unit.get('stars',0)<(7 if r['kind']=='relic' else r['target'])
   shard_count=materials.get('unitshard_'+r['base'],0);target_stars=7 if r['kind']=='relic' else r['target'];creation=next((u for u in UNITS if u['base']==r['base']),None)
   starting=unit.get('stars',0) if unit else creation['stars'] if creation else 0
   required=sum(PROMOTION.get(str(i),0) for i in range(starting,target_stars)) if starting else None
   if not unit and creation:required+=sum(i.get('minQuantity',0) for i in creation['ingredients'] if i['type']==7)
   needs_farming=needs_shards and (required is None or shard_count<required)
   matches=[n for n in nodes if not n['blocked'] and r['name'] in farming.DROPS.get(n['id'],[])] if needs_farming and not met else []
   requirements.append(dict(**r,current=current,owned=bool(unit),met=met,shards=materials.get('unitshard_'+r['base'],0),needsShards=needs_shards,nodes=[dict(id=n['id'],cost=n['cost'],energyType=n['energyType'],name=n['name']) for n in sorted(matches,key=lambda n:(n['cost'],n['id']))],next='Complete' if met else 'Unlock prerequisite unit' if not unit else 'Collect shards / promote stars' if needs_shards else 'Gear and relic upgrades required'))
  rows.append(dict(id=goal['id'],name=goal['name'],event=goal['event'],unlocked=goal['id'] in roster,requirements=requirements,met=sum(r['met'] for r in requirements),total=len(requirements),note='Prerequisite goals use Journey Guide tasks. Owned gear and eligible relic upgrades can be enabled below. Training, crafting and shard promotions are supported when their costs are verified and resources are available. Ticket-based journey tiers still need further implementation.'))
 return rows

def priorities(initial,profile,target):
 plan=next((g for g in plans(initial,profile) if g['id']==target),None)
 if not plan:raise ValueError('Choose a Galactic Legend from the goal selector')
 if plan['unlocked']:return plan,[]
 candidates=[]
 for r in plan['requirements']:
  if r['met'] or not r['needsShards']:continue
  for n in r['nodes']:candidates.append(dict(**n,unit=r['name'],base=r['base'],shards=r['shards']))
 return plan,sorted(candidates,key=lambda n:(n['shards'],n['cost'],n['unit']))
