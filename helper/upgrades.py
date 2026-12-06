"""Opt-in owned-gear and relic upgrades for the selected Legend's prerequisite units."""
import gzip,json
from pathlib import Path
from protocol import decode,first,text,field,RpcError,ALLOWED_METHODS,account_snapshot,finish_snapshot
import legends
import traincraft
from farming import balance
from operation_log import emit
with gzip.open(Path(__file__).with_name('upgrade-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
ALLOWED_METHODS.update({('UnitRpc',m) for m in ('SlotEquipment','TierUpUnit','PromoteRelic','TrainUnit','PromoteUnit')})

def quotes(initial,profile,goal):
 if goal=='QUESTS':
  from objectives import upgrade_targets
  selected=dict(requirements=upgrade_targets(initial,profile))
 else:selected=next((g for g in legends.GOALS if g['id']==goal),None)
 if not selected:raise ValueError('Choose a Galactic Legend goal before enabling upgrades')
 roster={u['definition']:u for u in profile['roster']};inventory=decode(first(initial,5,b''));raw_units={text(decode(r),2).split(':')[0]:decode(r) for r in inventory.get(1,[])};gear={text(decode(r),1):first(decode(r),2) for r in inventory.get(10,[])};materials={text(decode(r),1):first(decode(r),2) for r in inventory.get(5,[])};rows=[]
 for req in selected['requirements']:
  base=req['base'];u=raw_units.get(base);unit=roster.get(base)
  if not u or not unit:continue
  target_stars=7 if req['kind']=='relic' else req['target'] if req['kind']=='star' else 0
  promotion=traincraft.promotion(u,base,target_stars,materials)
  if promotion:rows.append(dict(**promotion,base=base,name=req['name'],unitId=text(u,1)));continue
  if req['kind']=='relic' and first(u,9)<min(85,profile.get('level',85)):
   training=traincraft.training(u,base,min(85,profile.get('level',85)),materials)
   if training:rows.append(dict(**training,base=base,name=req['name'],unitId=text(u,1)));continue
  if req['kind']!='relic' or unit['relic']>=req['target']:continue
  id=text(u,1);tier=first(u,19,1);slots={first(decode(r),2):text(decode(r),1) for r in u.get(18,[]) if text(decode(r),1)}
  if tier<13:
   equipment=DATA['units'].get(base,{}).get(str(tier),[])
   if not equipment:continue
   if len(slots)==len(equipment)==6:rows.append(dict(base=base,name=req['name'],kind='gear-tier',unitId=id,target=tier+1,credits=0,materials=[],equipment=[]));continue
   for index,item in enumerate(equipment):
    meta=DATA['equipment'].get(item,{})
    if index in slots or gear.get(item,0)<=0 or first(u,9)<meta.get('level',999) or meta.get('rarity',8) not in (0,8) and first(u,8)<meta['rarity']:continue
    rows.append(dict(base=base,name=req['name'],kind='gear-slot',unitId=id,target=tier,slot=index,item=item,credits=0,materials=[],equipment=[dict(id=item,quantity=1)]));break
   else:
    for index,item in enumerate(equipment):
     if index in slots or gear.get(item,0)>0:continue
     crafted=traincraft.craft_step(item,gear,materials,profile.get('level',0))
     if crafted:rows.append(dict(**crafted,base=base,name=req['name'],unitId=id));break
  elif unit['stars']==7 and first(u,9)>=85:
   current=first(decode(first(u,22,b'')),1,1);next_level=max(1,current-1)
   if next_level>req['target']:continue
   costs=DATA['relicRecipes'].get(str(next_level),[]);credits=0;needed=[];valid=bool(costs)
   for c in costs:
    qty=c.get('minQuantity',0)
    if qty<=0 or qty!=c.get('maxQuantity'):valid=False;break
    if c['type']==3 and c['id']=='GRIND':credits+=qty
    elif c['type']==7:
     needed.append(dict(id=c['id'],quantity=qty))
     if materials.get(c['id'],0)<qty:valid=False;break
    else:valid=False;break
   if valid and balance(profile,1)>=credits:rows.append(dict(base=base,name=req['name'],kind='relic',unitId=id,target=next_level,protoTier=next_level+2,credits=credits,materials=needed,equipment=[]))
 return rows

def run(session,payload,progress):
 if set(payload)!={'legendGoal','creditLimit'}:raise ValueError('Choose a Legend goal and upgrade credit limit')
 budget=payload['creditLimit']
 if type(budget)!=int or not 0<=budget<=10**12:raise ValueError('Invalid upgrade credit limit')
 profile=account_snapshot(session);results=[];spent=0;error=None
 for _ in range(500):
  candidates=quotes(session._initial,profile,payload['legendGoal'])
  for candidate in candidates:
   if candidate['kind']=='training' and candidate['credits']>budget-spent:
    qty=min(candidate['materials'][0]['quantity'],(budget-spent)//candidate['costPerItem'])
    if qty>0:
     candidate['materials'][0]['quantity']=qty;candidate['credits']=qty*candidate['costPerItem'];unit=next(decode(r) for r in decode(first(session._initial,5,b'')).get(1,[]) if text(decode(r),1)==candidate['unitId']);candidate['expectedXp']=first(unit,10)+qty*candidate['xpPerItem']
  row=next((r for r in candidates if r['credits']<=budget-spent),None)
  if not row:break
  before=balance(profile,1);before_crystals=balance(profile,2)
  request=field(1,row['unitId'])
  service='UnitRpc';before_inventory=decode(first(session._initial,5,b''));before_materials=traincraft.counts(before_inventory,5);before_gear=traincraft.counts(before_inventory,10)
  if row['kind']=='training':method='TrainUnit';request+=b''.join(field(3,field(1,c['id'])+field(2,c['quantity'])) for c in row['materials'])
  elif row['kind']=='star':method='PromoteUnit'
  elif row['kind']=='craft':service='CraftingRpc';method='Craft';request=field(1,row['recipe'])
  elif row['kind']=='relic':method='PromoteRelic';request+=field(2,row['protoTier'])
  elif row['kind']=='gear-tier':method='TierUpUnit';request+=field(2,row['target'])
  else:method='SlotEquipment';request+=field(2,field(1,row['item'])+field(2,row['slot']))
  try:
   session.rpc(service,method,request);profile=account_snapshot(session);debit=before-balance(profile,1);spent+=max(0,debit)
   raw=next((decode(r) for r in decode(first(session._initial,5,b'')).get(1,[]) if text(decode(r),1)==row['unitId']),{})
   inventory=decode(first(session._initial,5,b''));after_materials=traincraft.counts(inventory,5);after_gear=traincraft.counts(inventory,10)
   verified=first(raw,10)>=row['expectedXp'] if row['kind']=='training' else first(raw,8)>=row['target'] if row['kind']=='star' else after_gear.get(row['item'],0)==before_gear.get(row['item'],0)+1 if row['kind']=='craft' else first(decode(first(raw,22,b'')),1)>=row['protoTier'] if row['kind']=='relic' else first(raw,19)>=row['target'] if row['kind']=='gear-tier' else any(first(decode(r),2)==row['slot'] and text(decode(r),1)==row['item'] for r in raw.get(18,[]))
   materials_match=all(before_materials.get(c['id'],0)-after_materials.get(c['id'],0)==c['quantity'] for c in row['materials'])
   equipment_match=all(before_gear.get(c['id'],0)-after_gear.get(c['id'],0)==c['quantity'] for c in row['equipment'])
   results.append(dict(activity=row['name']+' '+row['kind'],status='upgraded' if verified else 'unverified',credits=max(0,debit),target=row['target']))
   emit(f"{row['name']} {row['kind']}: {'verified' if verified and materials_match and equipment_match and debit==row['credits'] and balance(profile,2)==before_crystals else 'unverified'} · {max(0,debit)} credits")
   if not verified or not materials_match or not equipment_match or debit!=row['credits'] or balance(profile,2)!=before_crystals:error='Upgrade result or cost did not match the preview; stopped without retrying';break
  except RpcError as failure:error=f'Upgrade rejected by the server (code {failure.code}); stopped without retrying';break
  except Exception:error='Upgrade could not be confirmed; stopped without retrying';break
  progress(dict(results=list(results),creditsSpent=spent,creditLimit=budget,running=True))
 return finish_snapshot(session,profile),dict(results=results,creditsSpent=spent,creditLimit=budget,running=False,error=error)
