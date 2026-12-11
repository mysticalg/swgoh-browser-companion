"""Known quest claim gates. Unknown gates remain locked rather than guessed."""
from protocol import decode,first,text

def collected(initial,base,inventory=None):
 inventory=inventory if inventory is not None else decode(first(initial,5,b''))
 shards=sum(first(decode(r),2) for r in inventory.get(5,[]) if text(decode(r),1)=='unitshard_'+base)
 unit=next((decode(r) for r in inventory.get(1,[]) if text(decode(r),2).split(':')[0]==base),{})
 return shards+{1:10,2:25,3:50,4:80,5:145,6:230,7:330}.get(first(unit,8),0)

def claim_block(initial,meta,inventory=None):
 if meta.get('claimDisabled'):return 'Reward claim disabled by the game'
 if meta.get('claimType')==2:return 'Automatically managed reward'
 requirement=meta.get('claimRequirement') or {};items=requirement.get('requirementItem',[])
 if not items:return None
 outcomes=[]
 for item in items:
  kind=item['type'];reason=None
  if kind==115:
   have=collected(initial,item['id'],inventory)
   if have<item['value']:reason=f"Requires {item['value']} {item['id']} shards; {have} collected"
  elif kind in (119,120):reason='Episode Pass gated'
  else:reason='Additional game claim requirement is not verified'
  if item.get('negate'):reason='Additional game claim requirement is not verified'
  outcomes.append(reason)
 # Known requirements use AND (1); do not guess other evaluation semantics.
 if requirement.get('evalType',1)!=1:return 'Additional game claim requirement is not verified'
 return next((r for r in outcomes if r),None)
