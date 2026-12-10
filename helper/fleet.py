"""Ship blueprints, owned-resource ship progression and Fleet event readiness."""
from protocol import decode,first,text,field,RpcError,account_snapshot,finish_snapshot
import traincraft,shop,unlocks,events
from farming import balance
from operation_log import emit
SHIPS={k:v for k,v in events.UNITS.items() if v.get('type')==2}
NAMES={u['base']:u['name'] for u in unlocks.UNITS}

def overview(initial,profile):
 owned={u['definition']:u for u in profile.get('roster',[])}
 rows=[]
 for base,meta in SHIPS.items():
  unit=owned.get(base);missing=[b for b in meta.get('crew',[]) if b not in owned]
  rows.append(dict(base=base,name=NAMES.get(base,base),owned=bool(unit),stars=unit.get('stars',0) if unit else 0,level=unit.get('level',0) if unit else 0,missingCrew=missing))
 return rows

def blueprints(initial,profile):
 owned={u['definition']:u for u in profile.get('roster',[])}
 return [r for r in shop.offers(initial,profile) if r.get('kind')=='shipment' and r.get('iconType')==7 and r.get('iconId','').startswith('unitshard_') and r['iconId'][10:] in SHIPS and owned.get(r['iconId'][10:],{}).get('stars',0)<7]

def run(session,payload,progress):
 if set(payload)-{'shipCreditLimit','shopLimits','maxUpgrades'}:raise ValueError('Unknown Fleet option')
 budget=payload.get('shipCreditLimit',0);limits=payload.get('shopLimits',{})
 if type(budget)!=int or not 0<=budget<=10**12 or not isinstance(limits,dict):raise ValueError('Set valid Fleet spending limits')
 maximum=payload.get('maxUpgrades',300)
 if type(maximum)!=int or not 1<=maximum<=300:raise ValueError('Choose 1–300 ship upgrades')
 profile=account_snapshot(session);results=[];spent=0;error=None;shop_spent={}
 def report():progress(dict(current='Ship unlocks and upgrades',results=list(results),shipCreditsSpent=spent,spent=dict(shop_spent),running=True))
 # Reuse the shop's validated prices and per-currency receipt verification.
 keys=[r['key'] for r in blueprints(session._initial,profile)]
 if keys:
  profile,purchases=shop.buy(session,dict(limits=limits,offerKeys=keys),progress)
  results.extend(purchases['results']);shop_spent=purchases['spent'];error=purchases.get('error')
 for _ in range(maximum):
  if error:break
  inventory=decode(first(session._initial,5,b''));materials=traincraft.counts(inventory,5);row=None
  for q in unlocks.unlock_quote(session._initial,profile)['units']:
   cost=sum(c['quantity'] for c in q['costs'])
   if q['type']==2 and all(c['currency']==19 for c in q['costs']) and cost<=budget-spent:
    row=dict(kind='unlock',base=q['base'],recipe=q['recipe'],credits=cost,materials=q['shards']);break
  if not row:
   for raw in inventory.get(1,[]):
    unit=decode(raw);base=text(unit,2).split(':')[0]
    if base not in SHIPS:continue
    quote=traincraft.promotion(unit,base,7,materials) or traincraft.training(unit,base,min(85,profile.get('level',85)),materials)
    if not quote:continue
    if quote['kind']=='training' and quote['credits']>budget-spent:
     available=max(0,budget-spent);xp=credits=0;selected=[];rates=quote['costByMaterial'];xps=quote['xpByMaterial']
     for material in sorted(quote['materials'],key=lambda m:(rates[m['id']]/xps[m['id']],-xps[m['id']],m['id'])):
      rate=rates[material['id']];xp_rate=xps[material['id']];qty=min(material['quantity'],available//rate)
      if qty<=0:continue
      selected.append(dict(id=material['id'],quantity=qty));available-=qty*rate;credits+=qty*rate;xp+=qty*xp_rate
     if not selected:continue
     quote['materials']=selected;quote['credits']=credits;quote['expectedXp']=first(unit,10)+xp
    if quote['credits']<=budget-spent:row=dict(quote,base=base,unitId=text(unit,1));break
  if not row:break
  emit('Fleet: '+NAMES.get(row['base'],row['base'])+' '+row['kind']);report()
  before={c['type']:c['quantity'] for c in profile['currencies']};before_materials=materials
  try:
   if row['kind']=='unlock':service='CraftingRpc';method='Craft';request=field(1,row['recipe'])
   else:
    service='UnitRpc';method='PromoteUnit' if row['kind']=='star' else 'TrainUnit';request=field(1,row['unitId'])
    if row['kind']=='training':request+=b''.join(field(3,field(1,m['id'])+field(2,m['quantity'])) for m in row['materials'])
   session.rpc(service,method,request);profile=account_snapshot(session);debit=before.get(19,0)-balance(profile,19);spent+=max(0,debit)
   inv=decode(first(session._initial,5,b''));unit=next((decode(r) for r in inv.get(1,[]) if text(decode(r),2).split(':')[0]==row['base']),{})
   verified=bool(unit) if row['kind']=='unlock' else first(unit,8)==row['target'] if row['kind']=='star' else first(unit,10)>=row['expectedXp']
   after_materials=traincraft.counts(inv,5)
   costs_match=debit==row['credits'] and all(before_materials.get(m['id'],0)-after_materials.get(m['id'],0)==m['quantity'] for m in row['materials']) and all(balance(profile,k)==v for k,v in before.items() if k!=19)
   results.append(dict(activity=NAMES.get(row['base'],row['base'])+' '+row['kind'],status='upgraded' if verified and costs_match else 'unverified',shipCredits=max(0,debit)))
   if not verified or not costs_match:error='Ship upgrade or cost did not match the preview; stopped without retrying'
  except RpcError as failure:error=f'Ship upgrade rejected (server code {failure.code}); stopped without retrying'
  except Exception:error='Ship upgrade could not be confirmed; stopped without retrying'
  report()
 return finish_snapshot(session,profile),dict(results=results,shipCreditsSpent=spent,spent=shop_spent,running=False,error=error)
