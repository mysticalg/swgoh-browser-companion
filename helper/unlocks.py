"""Activate obtainable units with existing shards and ordinary credits, on explicit request."""
import gzip,json
from pathlib import Path
from protocol import decode,first,text,field,RpcError,account_snapshot,finish_snapshot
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

def unlock_available(session,progress=lambda value:None,bases=None,credit_limit=None,ship_credit_limit=None):
 for limit in (credit_limit,ship_credit_limit):
  if limit is not None and (type(limit)!=int or limit<0):raise ValueError('Activation limits must be nonnegative integers')
 profile=account_snapshot(session);quote=unlock_quote(session._initial,profile,bases);allowed={u['base'] for u in quote['units']};results=[];error=None;spent={1:0,19:0}
 limits={1:credit_limit,19:ship_credit_limit}
 for _ in range(len(allowed)):
  current=unlock_quote(session._initial,profile,bases);unit=next((u for u in current['units'] if u['base'] in allowed and all(limits[c['currency']] is None or spent[c['currency']]+c['quantity']<=limits[c['currency']] for c in u['costs'])),None)
  if not unit:break
  before={c['type']:c['quantity'] for c in profile['currencies']}
  from traincraft import counts
  before_shards=counts(decode(first(session._initial,5,b'')),5)
  try:
   session.rpc('CraftingRpc','Craft',field(1,unit['recipe']));profile=account_snapshot(session)
   acquired=any(u['definition']==unit['base'] for u in profile['roster'])
   after={c['type']:c['quantity'] for c in profile['currencies']}
   expected={c['currency']:c['quantity'] for c in unit['costs']}
   costs_match=all(value-after.get(kind,0)==expected.get(kind,0) for kind,value in before.items())
   after_shards=counts(decode(first(session._initial,5,b'')),5)
   shards_match=all(before_shards.get(c['id'],0)-after_shards.get(c['id'],0)==c['quantity'] for c in unit['shards'])
   for kind in spent:spent[kind]+=max(0,before.get(kind,0)-after.get(kind,0))
   results.append(dict(name=unit['name'],base=unit['base'],status='unlocked' if acquired else 'unverified'));progress(dict(results=list(results),running=True))
   if not acquired or not costs_match or not shards_match:error='Unlock or resource cost did not match the preview. Stopped without retrying.';break
   from operation_log import emit
   emit('Unit activated · '+unit['name'],'success',[dict(category='Ships' if unit['type']==2 else 'Characters',id=unit['base'],name=unit['name'],quantity=1)],'Rewards')
   allowed.remove(unit['base'])
  except RpcError as failure:error=f'Unit unlock rejected by the server (code {failure.code}).';break
  except Exception:error='An unlock could not be confirmed. Stopped without retrying.';break
 return finish_snapshot(session,profile),dict(results=results,unlocked=sum(r['status']=='unlocked' for r in results),creditsSpent=spent[1],shipCreditsSpent=spent[19],running=False,error=error)
