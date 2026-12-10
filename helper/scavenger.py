"""Convert unequipped, unlocked gear only into needed objective relic materials."""
import gzip,json,math
from pathlib import Path
from protocol import decode,first,text,field,account_snapshot,finish_snapshot,ALLOWED_METHODS
import traincraft
from operation_log import emit
from rewards import item_name
with gzip.open(Path(__file__).with_name('scavenger-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
with gzip.open(Path(__file__).with_name('relic-economics.json.gz'),'rt',encoding='utf8') as f:ECONOMICS=json.load(f)
ALLOWED_METHODS.add(('CraftingRpc','CraftConversionItem'))
def input_preferences(initial,conversion):
 """Fan ranks plus comparable current replacement prices; no invented exchange rates."""
 import shop,time
 preferred=dict(ECONOMICS['preferred'].get(conversion['output']['item']['id'],{}));values={c['id']:c['pointValue'] for c in conversion['consumable'] if c['pointValue']>0};groups={}
 for offer in shop.offers(initial,dict(serverTime=time.time())):
  id=offer.get('iconId')
  if id not in values or offer.get('quantity',0)<=0:continue
  score=offer['price']/offer['quantity']/values[id]
  group=groups.setdefault(offer['currency'],{});group[id]=min(group.get(id,float('inf')),score)
 comparable=[g for g in groups.values() if len(g)>=2]
 if comparable:
  group=max(comparable,key=len)
  for rank,(id,score) in enumerate(sorted(group.items(),key=lambda p:p[1])):
   preferred[id]=dict(rank=rank,points=values[id],name=id,source='Current same-currency replacement cost per conversion point')
 return preferred
def quote(initial,needed):
 inv=decode(first(initial,5,b''));gear=traincraft.counts(inv,10);materials=traincraft.counts(inv,5);locked={r.decode() for r in initial.get(64,[])}
 for conversion in DATA:
  out=conversion['output']['item'];missing=needed.get(out['id'],0)-materials.get(out['id'],0)
  if missing<=0 or out['pointValue']<=0:continue
  remaining=missing*out['pointValue'];inputs=[]
  surplus=conversion.get('surplus') or {};available=materials.get(surplus.get('id',''),0)
  if available and surplus.get('pointValue')==1:
   qty=min(available,remaining);inputs.append(dict(surplus,quantity=qty));remaining-=qty
  preferred=input_preferences(initial,conversion)
  for item in sorted((c for c in conversion['consumable'] if c['id'] in preferred),key=lambda c:(preferred[c['id']]['rank'],-c['pointValue'],c['id'])):
   if item['type'] not in (7,11) or item['id'] in locked or item['pointValue']<=0:continue
   # Reserve gear still needed by the objective before dismantling surplus.
   available=max(0,(gear if item['type']==11 else materials).get(item['id'],0)-needed.get(item['id'],0))
   qty=min(available,math.ceil(remaining/item['pointValue']))
   if qty>0:inputs.append(dict(item,quantity=qty));remaining-=qty*item['pointValue']
   if remaining<=0:break
  points=sum(c['quantity']*c['pointValue'] for c in inputs);quantity=min(missing,points//out['pointValue'])
  if quantity>0:return dict(output=out,quantity=quantity,inputs=inputs,surplus=surplus,change=points-quantity*out['pointValue'])
 return None
def encoded(item,quantity):return field(1,field(1,item['id'])+field(2,item['type'])+field(3,item['pointValue']))+field(2,quantity)
def craft_quote(initial,profile,needed):
 inv=decode(first(initial,5,b''));gear=traincraft.counts(inv,10);materials=traincraft.counts(inv,5);locked={r.decode() for r in initial.get(64,[])}
 for conversion in DATA:
  out=conversion['output']['item']
  if materials.get(out['id'],0)>=needed.get(out['id'],0):continue
  points={c['id']:c['pointValue'] for c in conversion['consumable']}
  for id,evidence in sorted(input_preferences(initial,conversion).items(),key=lambda p:p[1]['rank']):
   if id in locked or evidence['rank']>2 or gear.get(id,0)>needed.get(id,0):continue
   row=traincraft.craft_step(id,gear,materials,profile.get('level',0))
   if not row or row['item']!=id or row['credits']>next((c['quantity'] for c in profile['currencies'] if c['type']==1),0):continue
   if any(c['quantity']>max(0,gear.get(c['id'],0)-needed.get(c['id'],0)) or c['id'] in locked for c in row['equipment']):continue
   if any(c['quantity']>max(0,materials.get(c['id'],0)-needed.get(c['id'],0)) for c in row['materials']):continue
   if points.get(id,0)<=sum(points.get(c['id'],0)*c['quantity'] for c in row['equipment']):continue
   return row
 return None
def run(session,needed,progress,credit_limit=None):
 if credit_limit is not None and (type(credit_limit)!=int or credit_limit<0):raise ValueError('Invalid scavenger credit limit')
 profile=account_snapshot(session);results=[];error=None;spent=0
 budget=credit_limit if credit_limit is not None else next((c['quantity'] for c in profile.get('currencies',[]) if c['type']==1),0)
 for _ in range(100):
  craft=craft_quote(session._initial,profile,needed)
  if craft and craft['credits']>budget-spent:craft=None
  if craft:
   inv=decode(first(session._initial,5,b''));before_gear=traincraft.counts(inv,10);before_mats=traincraft.counts(inv,5);before_currency={c['type']:c['quantity'] for c in profile['currencies']}
   try:
    emit('Craft efficient scavenger input: '+item_name('equipment',craft['item']));session.rpc('CraftingRpc','Craft',field(1,craft['recipe']));profile=account_snapshot(session)
    inv=decode(first(session._initial,5,b''));gear=traincraft.counts(inv,10);mats=traincraft.counts(inv,5);currency={c['type']:c['quantity'] for c in profile['currencies']}
    verified=gear.get(craft['item'],0)==before_gear.get(craft['item'],0)+1 and all(before_gear.get(c['id'],0)-gear.get(c['id'],0)==c['quantity'] for c in craft['equipment']) and all(before_mats.get(c['id'],0)-mats.get(c['id'],0)==c['quantity'] for c in craft['materials']) and all(v-currency.get(k,0)==(craft['credits'] if k==1 else 0) for k,v in before_currency.items())
    if not verified:raise RuntimeError()
    spent+=craft['credits'];results.append(dict(activity=craft['item'],status='efficient input crafted',credits=craft['credits']));continue
   except Exception:error='Scavenger input crafting could not be confirmed; stopped without retrying';break
  row=quote(session._initial,needed)
  if not row:break
  inv=decode(first(session._initial,5,b''));before={5:traincraft.counts(inv,5),10:traincraft.counts(inv,10)};currencies=profile['currencies']
  emit('Scavenger: '+item_name('material',row['output']['id']))
  try:
   session.rpc('CraftingRpc','CraftConversionItem',field(1,encoded(row['output'],row['quantity']))+b''.join(field(2,encoded(c,c['quantity'])) for c in row['inputs']))
   profile=account_snapshot(session);inv=decode(first(session._initial,5,b''));after={5:traincraft.counts(inv,5),10:traincraft.counts(inv,10)}
   surplus_id=row['surplus'].get('id');surplus_used=sum(c['quantity'] for c in row['inputs'] if c['id']==surplus_id)
   inputs_match=all(before[10 if c['type']==11 else 5].get(c['id'],0)-after[10 if c['type']==11 else 5].get(c['id'],0)==c['quantity'] for c in row['inputs'] if c['id']!=surplus_id)
   change_match=not surplus_id or after[5].get(surplus_id,0)-before[5].get(surplus_id,0)==row['change']-surplus_used
   verified=after[5].get(row['output']['id'],0)-before[5].get(row['output']['id'],0)==row['quantity'] and inputs_match and change_match and profile['currencies']==currencies
   results.append(dict(activity=item_name('material',row['output']['id']),status='crafted' if verified else 'unverified',quantity=row['quantity']))
   if not verified:error='Scavenger conversion could not be confirmed; stopped without retrying';break
  except Exception:error='Scavenger conversion could not be confirmed; stopped without retrying';break
  progress(dict(results=list(results),running=True))
 inventory=decode(first(session._initial,5,b''));held=traincraft.counts(inventory,5);convertible={c['output']['item']['id'] for c in DATA}
 for id,quantity in needed.items():
  if not id.startswith(('SCV_','RM_')) or held.get(id,0)>=quantity:continue
  results.append(dict(activity=item_name('material',id),status='blocked',reason='No scavenger conversion exists in this game table; use other sources' if id not in convertible else 'More material is needed; available gear, locks, goal reserves or verified economics prevent further conversion'))
 return finish_snapshot(session,profile),dict(results=results,error=error,running=False,creditsSpent=spent)
