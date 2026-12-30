"""Activate obtainable units with existing shards and ordinary credits, on explicit request."""
import gzip,json,credit_policy
from pathlib import Path
from protocol import decode,first,text,field,RpcError
with gzip.open(Path(__file__).with_name('unlock-catalogue.json.gz'),'rt',encoding='utf8') as f:UNITS=json.load(f)
CURRENCY_IDS={'GRIND':1,'SHIPGRIND':19}

def requirements_met(unit,owned,level):
 """Only handle the documented AND-of-pilots and minimum-level ship recipes."""
 gate=unit.get('craftRequirement')
 if unit['type']!=2:return not gate
 from events import UNITS
 meta=UNITS.get(unit['base'],{})
 if gate is None:return set(meta.get('crew',[]))<=owned
 if meta.get('type')!=2 or 'crew' not in meta or not isinstance(gate,dict):return False
 items=gate.get('requirementItem')
 if gate.get('evalType')!=1 or not isinstance(items,list) or not items:return False
 if any(not isinstance(i,dict) or i.get('negate') is not False
        or i.get('rosterUnitType',0)!=0 or i.get('dateParam','0')!='0'
        or type(i.get('value')) is not int or i['value']!=1 for i in items):return False
 crew=set(meta['crew'])
 if not crew:
  return (gate.get('id')=='alwaystrue' and len(items)==1 and items[0].get('type')==20
          and items[0].get('id')=='' and level>=items[0]['value'])
 # Cross-check the recipe against the ship definition. A partial list or
 # any new requirement format must never allow an activation without crew.
 return (len(items)==len(crew) and all(i.get('type')==44 and i.get('id') in crew for i in items)
         and {i['id'] for i in items}==crew and crew<=owned)

def unlock_quote(initial,profile,bases=None):
 inventory=decode(first(initial,5,b''));owned={text(decode(r),2).split(':')[0] for r in inventory.get(1,[])}
 materials={text(decode(r),1):first(decode(r),2) for r in inventory.get(5,[])}
 balances={c['type']:c['quantity'] for c in profile.get('currencies',[])};candidates=[]
 for u in UNITS:
  if (bases is not None and u['base'] not in bases) or u['base'] in owned or u['unlockLevel']>profile.get('level',0) or u['requiredEraLevel']:continue
  if not requirements_met(u,owned,profile.get('level',0)):continue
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

def unlock_available(session,progress=lambda value:None,*,bases=None,credit_limit=credit_policy.FULL,ship_limit=credit_policy.FULL):
 limits={1:credit_policy.validate(credit_limit,1),19:credit_policy.validate(ship_limit,19)};spent={}
 profile=session.account();quote=unlock_quote(session._initial,profile,bases=bases);allowed={u['base'] for u in quote['units']};results=[];error=None
 for _ in range(len(allowed)):
  current=unlock_quote(session._initial,profile);unit=next((u for u in current['units'] if u['base'] in allowed and all(c['quantity']<=credit_policy.remaining(limits[c['currency']],profile,c['currency'],spent.get(c['currency'],0)) for c in u['costs'])),None)
  if not unit:break
  before={c['type']:c['quantity'] for c in profile['currencies']}
  def materials():return {text(decode(r),1):first(decode(r),2) for r in decode(first(session._initial,5,b'')).get(5,[])}
  prior=materials()
  try:
   session.rpc('CraftingRpc','Craft',field(1,unit['recipe']));profile=session.account()
   acquired=any(u['definition']==unit['base'] for u in profile['roster'])
   after={c['type']:c['quantity'] for c in profile['currencies']}
   expected={c['currency']:c['quantity'] for c in unit['costs']};remaining=materials()
   for k in before.keys()|after.keys():
    debit=max(0,before.get(k,0)-after.get(k,0))
    if debit:spent[k]=spent.get(k,0)+debit
   costs_match=(all(before.get(k,0)-after.get(k,0)==expected.get(k,0) for k in before.keys()|after.keys()|expected.keys())
                and all(prior.get(m['id'],0)-remaining.get(m['id'],0)==m['quantity'] for m in unit['shards']))
   results.append(dict(name=unit['name'],base=unit['base'],status='unlocked' if acquired and costs_match else 'unverified'));progress(dict(results=list(results),running=True))
   if not acquired or not costs_match:error='Unlock or credit cost did not match the preview. Stopped without retrying.';break
   allowed.remove(unit['base'])
  except RpcError as failure:error=f'Unit unlock rejected by the server (code {failure.code}).';break
  except Exception:error='An unlock could not be confirmed. Stopped without retrying.';break
 return profile,dict(results=results,unlocked=sum(r['status']=='unlocked' for r in results),spent=spent,creditsSpent=spent.get(1,0),shipCreditsSpent=spent.get(19,0),running=False,error=error)
