"""Native shard requirements for missing ordinary quest characters.

Pure planning: no purchases, activation, battles, refreshes or desired counters.
"""
from protocol import decode,first,text
from traincraft import counts
from rewards import item_name
import unlocks,farming,job_control

KINDS={'squad-win','squad-minimum','full-squad','enemy-and-squad','kills','damage','ability-use','effect-attempt','buff-gain'}

def plans(initial,profile):
 if not initial.get(21) or type(profile.get('level')) is not int:return []
 from questcombat import conditions
 from activities import ERAS
 era=set(ERAS.get(text(decode(first(initial,84,b'')),1),{}).get('units',[]))
 owned={u['definition'] for u in profile.get('roster',[])}
 held=counts(decode(first(initial,5,b'')),5);recipes={}
 for unit in unlocks.UNITS:
  base=unit['base']
  if type(unit.get('stars')) is not int or not 1<=unit['stars']<=7:continue
  if base in owned or base in era or unit.get('type')!=1 or unit.get('unlockLevel',0)>profile['level'] or unit.get('craftRequirement') or unit.get('requiredEraLevel'):continue
  ingredients=unit.get('ingredients',[]);shards=[c for c in ingredients if c['type']==7]
  if len(shards)!=1 or shards[0]['id']!='unitshard_'+base:continue
  if any(c['type'] not in (3,7) or c['type']==3 and c['id']!='GRIND' or type(c.get('minQuantity')) is not int or c['minQuantity']<=0 or c['minQuantity']!=c.get('maxQuantity') for c in ingredients):continue
  recipes[base]=(unit,shards[0]['minQuantity'])
 nodes=None;routes={};selected={}
 def route_cost(base):
  nonlocal nodes
  if base not in routes:
   if nodes is None:nodes=[n for n in farming.nodes(initial,profile) if not n['blocked']]
   name=item_name('material','unitshard_'+base)
   routes[base]=min((n['cost'] for n in nodes if name in farming.DROPS.get(n['id'],[])),default=0)
  return routes[base]
 def rank(base):
  unit,quantity=recipes[base];missing=max(0,quantity-held.get('unitshard_'+base,0));cost=route_cost(base) if missing else 0
  return (bool(missing and not cost),missing,cost,base)
 for index,row in enumerate(conditions(initial,profile)):
  if index%8==0:job_control.checkpoint()
  if row['kind'] not in KINDS or row.get('passGated'):continue
  alternatives=set(row.get('unlockCandidates') or [])
  if alternatives:
   missing=max(0,row.get('unlockCount',1)-len(alternatives.intersection(selected)))
   bases=sorted((b for b in alternatives-selected.keys() if b in recipes),key=rank)[:missing]
  else:bases=[b for b in row.get('requiredBases',[]) if b in recipes]
  for base in bases:
   unit,_=recipes[base]
   selected[base]=dict(base=base,name=unit['name'],kind='star',target=unit['stars'],questUnlock=True)
 return list(selected.values())
