"""Native one-level Datacron upgrades with exact owned-resource costs."""
import upgrade_inventory,traincraft,job_control
from protocol import decode,first,text,field,account_snapshot,ALLOWED_METHODS
from farming import balance
from free_rewards import seconds
from events import UNITS
from inbox import localize
from operation_log import emit
DATA=upgrade_inventory.DATA
ALLOWED_METHODS.add(('DatacronRpc','UpgradeDatacron'))

def quotes(initial,profile):
 inventory=decode(first(initial,5,b''));materials=traincraft.counts(inventory,5);rows=[]
 for raw in initial.get(77,[]):
  d=decode(raw);set_id=str(first(d,2));definition=DATA['sets'].get(set_id,{});template=DATA['templates'].get(text(d,3),{});expiry=seconds(definition.get('expirationTimeMs',0));level=len(d.get(5,[]));target=level+1
  if not definition or not template or str(template.get('setId'))!=set_id or not expiry or expiry<=profile['serverTime'] or d.get(9):continue
  gate=next((t for t in template.get('tier',[]) if t['id']==target),None)
  focused=bool(first(d,11)) or template.get('focused',False)
  set_tier=next((t for t in definition.get('focusedTier' if focused else 'tier',[]) if t['id']==target),{})
  if not gate or not set_tier:continue
  recipe_id=gate.get('overrideUpgradeCostRecipeId') or set_tier.get('upgradeCostRecipeId');recipe=DATA['recipes'].get(recipe_id,{})
  if recipe.get('type')!=11 or not recipe.get('ingredients') or recipe.get('craftRequirement') or recipe.get('requiredEraLevel') or recipe.get('unlockLevel',0)>profile.get('level',0):continue
  cost=0;needed={};valid=True
  for item in recipe['ingredients']:
   qty=item.get('minQuantity',0)
   if type(qty)!=int or qty<=0 or qty!=item.get('maxQuantity'):valid=False;break
   if item['type']==3 and item['id']=='DATACRON_CURRENCY':cost+=qty
   elif item['type']==7:needed[item['id']]=needed.get(item['id'],0)+qty
   else:valid=False;break
  if not valid or cost>balance(profile,40) or any(materials.get(id,0)<qty for id,qty in needed.items()):continue
  tags=set(template.get('fixedTag',[]))|{v.decode('utf8') for v in d.get(4,[])};support=0
  for unit in inventory.get(1,[]):
   u=decode(unit);base=text(u,2).split(':')[0];meta=UNITS.get(base,{})
   if meta.get('type')!=1 or first(u,19,1)<gate.get('requiredUnitTier',0) or first(decode(first(u,22,b'')),1,1)<gate.get('requiredRelicTier',1):continue
   if not tags or tags.intersection(meta.get('categories',[])) or base.lower() in tags:support+=1
  if not support:continue
  rows.append(dict(id=text(d,1),template=text(d,3),setId=set_id,name=localize(definition.get('displayName','')) or 'Datacron set '+set_id,level=level,target=target,cost=cost,materials=needed,expiresAt=expiry,supportedUnits=support,favorite=bool(first(d,6))))
 return sorted(rows,key=lambda r:(not r['favorite'],-r['supportedUnits'],-r['expiresAt'],-r['level'],r['cost'],r['id']))

def run(session,payload,progress):
 if set(payload)-{'maxUpgrades'}:raise ValueError('Datacron upgrades use only owned data-cache currency and materials')
 maximum=payload.get('maxUpgrades',100)
 if type(maximum)!=int or not 1<=maximum<=500:raise ValueError('Choose 1–500 Datacron upgrades')
 profile=account_snapshot(session);results=[];spent=0;crystals=0;error=None
 for _ in range(maximum):
  job_control.checkpoint();row=next(iter(quotes(session._initial,profile)),None)
  if not row:break
  before={c['type']:c['quantity'] for c in profile['currencies']};materials=traincraft.counts(decode(first(session._initial,5,b'')),5)
  old=next(decode(r) for r in session._initial[77] if text(decode(r),1)==row['id'])
  emit(f"Upgrade {row['name']} · level {row['level']} → {row['target']} · {row['cost']:,} datacron currency")
  try:
   session.rpc('DatacronRpc','UpgradeDatacron',field(1,row['id'])+field(2,row['target']));profile=account_snapshot(session)
  except Exception:error='Datacron upgrade could not be confirmed; stopped without retrying';break
  after=next((decode(r) for r in session._initial.get(77,[]) if text(decode(r),1)==row['id']),{});after_materials=traincraft.counts(decode(first(session._initial,5,b'')),5)
  debit=before.get(40,0)-balance(profile,40);spent+=max(0,debit)
  crystals+=max(0,before.get(2,0)-balance(profile,2))
  currencies_match=all(before.get(k,0)-balance(profile,k)==(row['cost'] if k==40 else 0) for k in set(before)|{c['type'] for c in profile['currencies']})
  materials_match=all(materials.get(id,0)-after_materials.get(id,0)==qty for id,qty in row['materials'].items()) and all(materials.get(id,0)-after_materials.get(id,0)<=row['materials'].get(id,0) for id in set(materials)|set(after_materials))
  valid=len(after.get(5,[]))==row['target'] and after.get(5,[])[:row['level']]==old.get(5,[]) and text(after,3)==row['template'] and first(after,2)==int(row['setId']) and currencies_match and materials_match
  results.append(dict(activity=row['name'],datacronId=row['id'],before=row['level'],level=len(after.get(5,[])),currencySpent=max(0,debit),status='upgraded' if valid else 'unverified'))
  if not valid:error='Datacron level, bonus or resource costs did not match the preview; stopped without retrying';break
  emit(f"{row['name']} · level {row['level']} → {row['target']} verified · {debit:,} datacron currency",'success')
  progress(dict(results=list(results),datacronCurrencySpent=spent,running=True))
 if not results and not error:results.append(dict(activity='Datacron upgrades',status='blocked',reason='No owned Datacrons; data-cache currency cannot be used for upgrades until one is earned' if not session._initial.get(77) else 'No active owned Datacron has an affordable known next level, a supported owned unit and no pending reroll choice'))
 return profile,dict(results=results,datacronCurrencySpent=spent,crystalsSpent=crystals,error=error,running=False)
