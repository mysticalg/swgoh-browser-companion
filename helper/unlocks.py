"""Activate obtainable units with existing shards and ordinary credits, on explicit request."""
import gzip,json
from pathlib import Path
from protocol import decode,first,text,field,RpcError
with gzip.open(Path(__file__).with_name('unlock-catalogue.json.gz'),'rt',encoding='utf8') as f:UNITS=json.load(f)
CURRENCY_IDS={'GRIND':1,'SHIPGRIND':19}

def unlock_quote(initial,profile,bases=None):
 inventory=decode(first(initial,5,b''));owned={text(decode(r),2).split(':')[0] for r in inventory.get(1,[])}
 materials={text(decode(r),1):first(decode(r),2) for r in inventory.get(5,[])}
 balances={c['type']:c['quantity'] for c in profile.get('currencies',[])};candidates=[]
 for u in UNITS:
  if (bases is not None and u['base'] not in bases) or u['base'] in owned or u['unlockLevel']>profile.get('level',0) or u['craftRequirement'] or u['requiredEraLevel']:continue
  costs=[];shards=[];valid=True
  for ingredient in u['ingredients']:
   id=ingredient['id'];kind=ingredient['type'];quantity=ingredient.get('minQuantity',0)
   if quantity<=0 or quantity!=ingredient.get('maxQuantity'):valid=False;break
   if kind==7:
    if materials.get(id,0)<quantity:valid=False;break
    shards.append(dict(id=id,quantity=quantity))
   elif kind==3 and id in CURRENCY_IDS:costs.append(dict(currency=CURRENCY_IDS[id],quantity=quantity))
   else:valid=False;break
  if valid and shards:candidates.append(dict(base=u['base'],name=u['name'],type=u['type'],stars=u['stars'],recipe=u['recipe'],costs=costs,shards=shards))
 selected=[];unaffordable=[];totals={}
 for u in sorted(candidates,key=lambda x:(sum(c['quantity'] for c in x['costs']),x['name'])):
  if any(balances.get(c['currency'],0)<c['quantity'] for c in u['costs']):unaffordable.append(u['name']);continue
  if any(materials.get(c['id'],0)<c['quantity'] for c in u['shards']):continue
  for c in u['costs']:balances[c['currency']]-=c['quantity'];totals[c['currency']]=totals.get(c['currency'],0)+c['quantity']
  for c in u['shards']:materials[c['id']]-=c['quantity']
  selected.append(u)
 return dict(units=selected,count=len(selected),costs=[dict(currency=id,quantity=quantity) for id,quantity in sorted(totals.items())],insufficientCredits=unaffordable)

def unlock_available(session,progress=lambda value:None):
 profile=session.account();quote=unlock_quote(session._initial,profile);allowed={u['base'] for u in quote['units']};results=[];error=None
 for _ in range(len(allowed)):
  current=unlock_quote(session._initial,profile);unit=next((u for u in current['units'] if u['base'] in allowed),None)
  if not unit:break
  before={c['type']:c['quantity'] for c in profile['currencies']}
  try:
   session.rpc('CraftingRpc','Craft',field(1,unit['recipe']));profile=session.account()
   acquired=any(u['definition']==unit['base'] for u in profile['roster'])
   after={c['type']:c['quantity'] for c in profile['currencies']}
   costs_match=all(before.get(c['currency'],0)-after.get(c['currency'],0)==c['quantity'] for c in unit['costs'])
   results.append(dict(name=unit['name'],base=unit['base'],status='unlocked' if acquired else 'unverified'));progress(dict(results=list(results),running=True))
   if not acquired or not costs_match:error='Unlock or credit cost did not match the preview. Stopped without retrying.';break
   allowed.remove(unit['base'])
  except RpcError as failure:error=f'Unit unlock rejected by the server (code {failure.code}).';break
  except Exception:error='An unlock could not be confirmed. Stopped without retrying.';break
 return profile,dict(results=results,unlocked=sum(r['status']=='unlocked' for r in results),running=False,error=error)
