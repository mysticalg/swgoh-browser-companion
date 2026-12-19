"""Known quest claim gates. Unknown gates remain locked rather than guessed."""
from protocol import decode,first,text

def collection_totals(inventory):
 totals={};rarity_shards={1:10,2:25,3:50,4:80,5:145,6:230,7:330}
 for raw in inventory.get(5,[]):
  item=decode(raw);id=text(item,1)
  if id.startswith('unitshard_'):
   base=id[len('unitshard_'):];totals[base]=totals.get(base,0)+first(item,2)
 for raw in inventory.get(1,[]):
  unit=decode(raw);base=text(unit,2).split(':')[0]
  totals[base]=totals.get(base,0)+rarity_shards.get(first(unit,8),0)
 return totals

def collected(initial,base,inventory=None,totals=None):
 if totals is not None:return totals.get(base,0)
 inventory=inventory if inventory is not None else decode(first(initial,5,b''))
 return collection_totals(inventory).get(base,0)

def claim_block(initial,meta,inventory=None,totals=None):
 if meta.get('claimDisabled'):return 'Reward claim disabled by the game'
 if meta.get('claimType')==2:return 'Automatically managed reward'
 requirement=meta.get('claimRequirement') or {};items=requirement.get('requirementItem',[])
 if not items:return None
 outcomes=[]
 for item in items:
  kind=item['type'];reason=None
  if kind==115:
   have=collected(initial,item['id'],inventory,totals)
   if have<item['value']:reason=f"Requires {item['value']} {item['id']} shards; {have} collected"
  elif kind in (119,120):reason='Episode Pass gated'
  else:reason='Additional game claim requirement is not verified'
  if item.get('negate'):reason='Additional game claim requirement is not verified'
  outcomes.append(reason)
 # Known requirements use AND (1); do not guess other evaluation semantics.
 if requirement.get('evalType',1)!=1:return 'Additional game claim requirement is not verified'
 return next((r for r in outcomes if r),None)
