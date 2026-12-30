"""Opt-in owned-gear and relic upgrades for the selected Legend's prerequisite units."""
import gzip,json,hashlib,uuid
import upgrade_batch
import upgrade_receipt_runner
from pathlib import Path
from protocol import decode,first,text,field,RpcError,ALLOWED_METHODS,account_snapshot,finish_snapshot,native_session
import legends
import traincraft
import credit_policy
from farming import balance
from operation_log import emit
with gzip.open(Path(__file__).with_name('upgrade-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
ALLOWED_METHODS.update({('UnitRpc',m) for m in ('SlotEquipment','TierUpUnit','PromoteRelic','TrainUnit','PromoteUnit')})

def gear_requirements(base,start,target):
 return [DATA['equipment'].get(id,{}) for tier in range(start,target) for id in DATA['units'].get(base,{}).get(str(tier),[])]

def gear_stars(base,start,target,current=0):
 return max([current]+[m['rarity'] for m in gear_requirements(base,start,target) if m.get('rarity',8) not in (0,8)])

def native_receipt(response,unit_id,method=None):
 # Native TrainUnitResponse.inventory_delta is field 24; the other UnitRpc
 # upgrade responses use field 1. Never decode an unrelated response field as
 # a receipt. Keep this diagnostic separate from the fresh-state checks.
 materials={};currencies={};equipment={};stars=[]
 tag=24 if method=='TrainUnit' else 1
 for raw in response.get(tag,[]):
  delta=decode(raw);credit=decode(first(delta,1,b''));debit=decode(first(delta,2,b''))
  for r in debit.get(4,[]):
   item=decode(r);id=text(item,1);materials[id]=materials.get(id,0)+first(item,2)
  for r in debit.get(1,[]):
   item=decode(r);id=first(item,1,1);currencies[id]=currencies.get(id,0)+first(item,2)
  for r in debit.get(13,[]):
   item=decode(r);id=text(item,1);equipment[id]=equipment.get(id,0)+first(item,2)
  stars.extend(first(decode(r),8) for r in credit.get(2,[]) if text(decode(r),1)==unit_id)
 return dict(materialDebits=materials,currencyDebits=currencies,equipmentDebits=equipment,unitStars=stars)

def mismatch_details(row,raw,verified,debit,crystals_before,crystals_after,expected_materials,observed_materials,expected_equipment,observed_equipment):
 """Public, value-only diagnostics; never include a request or account token."""
 reasons=[]
 if not verified:
  if row['kind']=='training':
   if first(raw,9)<row['target']:reasons.append(f"level expected at least {row['target']}, observed {first(raw,9)}")
   if first(raw,10)<row['expectedXp']:reasons.append(f"XP expected at least {row['expectedXp']}, observed {first(raw,10)}")
  elif row['kind']=='star':reasons.append(f"stars expected {row['target']}, observed {first(raw,8)}")
  elif row['kind']=='relic':reasons.append(f"relic tier expected at least {row['protoTier']}, observed {first(decode(first(raw,22,b'')),1)}")
  elif row['kind']=='gear-tier':reasons.append(f"gear tier expected at least {row['target']}, observed {first(raw,19)}")
  elif row['kind']=='gear-slot':reasons.append(f"gear {row['item']} not confirmed in slot {row['slot']+1}")
  elif row['kind']=='gear-slots':reasons.append('not all gear pieces were confirmed in their requested slots: '+', '.join(f"{s['id']} in slot {s['slot']+1}" for s in row['slots']))
  else:reasons.append(f"crafted item {row['item']} did not increase by 1")
 if debit!=row['credits']:reasons.append(f"credits expected {row['credits']}, observed {debit}")
 if crystals_before!=crystals_after:reasons.append(f"crystal balance expected {crystals_before}, observed {crystals_after}")
 for label,expected,observed in (('material',expected_materials,observed_materials),('equipment',expected_equipment,observed_equipment)):
  for id,quantity in expected.items():
   if observed.get(id)!=quantity:reasons.append(f"{label} {id}: debit expected {quantity}, observed {observed.get(id,0)}")
 return reasons

def rejected_training_unchanged(rejection,initial,profile):
 """Require fresh unit/material/wallet equality before choosing another unit."""
 if not rejection or rejection.get('serverCode')!=32 or rejection.get('kind')!='training':return False
 inventory=decode(first(initial,5,b''));raw=next((decode(r) for r in inventory.get(1,[]) if hashlib.sha256(text(decode(r),1).encode()).hexdigest()==rejection['unitFingerprint']),None)
 if raw is None or dict(level=first(raw,9),xp=first(raw,10))!=rejection['beforeUnit']:return False
 wallet={str(c['type']):c['quantity'] for c in profile.get('currencies',[])}
 if wallet!=rejection['beforeCurrencies']:return False
 materials=traincraft.counts(inventory,5)
 return all(materials.get(id,0)==quantity for id,quantity in rejection['beforeMaterials'].items())


def aggregate_cost(rows):
 totals={}
 for row in rows:
  totals[row['id']]=totals.get(row['id'],0)+row['quantity']
 return totals

def owned_slot_batch(initial,row):
 """Reserve eligible owned pieces for one unit's repeated Equipment field."""
 if row['kind']!='gear-slot' or row.get('questCounter') or row.get('gearBatchAllowed') is False:return row
 inventory=decode(first(initial,5,b''));unit=next((decode(r) for r in inventory.get(1,[]) if text(decode(r),1)==row['unitId']),None)
 if unit is None:return row
 owned=traincraft.counts(inventory,10);occupied={first(decode(r),2) for r in unit.get(18,[]) if text(decode(r),1)}
 pieces=DATA['units'].get(row['base'],{}).get(str(first(unit,19,1)),[]);slots=[]
 if len(pieces)!=6:return row
 for slot,item in enumerate(pieces):
  meta=DATA['equipment'].get(item,{})
  if slot in occupied or owned.get(item,0)<=0 or first(unit,9)<meta.get('level',999) or meta.get('rarity',8) not in (0,8) and first(unit,8)<meta['rarity']:continue
  slots.append(dict(id=item,slot=slot));owned[item]-=1
 if len(slots)<2:return row
 return dict(row,kind='gear-slots',slots=slots,equipment=[dict(id=s['id'],quantity=1) for s in slots])

def craft_before_slot_batch(initial,profile,row,credit_limit):
 """Prepare one eligible missing piece before equipping this unit's held set.

 Reserve pieces already needed by its current tier, so another recipe cannot
 consume a piece that the ordinary equip-first path would have protected.
 Each returned craft still uses one known recipe and its normal verification.
 """
 if row['kind']!='gear-slot' or not row.get('gearBatchAllowed') or row.get('questCounter'):return row
 inventory=decode(first(initial,5,b''));unit=next((decode(raw) for raw in inventory.get(1,[]) if text(decode(raw),1)==row['unitId']),None)
 if unit is None:return row
 pieces=DATA['units'].get(row['base'],{}).get(str(first(unit,19,1)),[])
 occupied={first(decode(raw),2):text(decode(raw),1) for raw in unit.get(18,[]) if text(decode(raw),1)}
 if len(pieces)!=6 or any(slot not in range(6) or pieces[slot]!=item for slot,item in occupied.items()):return row
 free_gear=traincraft.counts(inventory,10);materials=traincraft.counts(inventory,5);missing=[]
 for slot,item in enumerate(pieces):
  if slot in occupied:continue
  if free_gear.get(item,0)>0:free_gear[item]-=1;continue
  meta=DATA['equipment'].get(item,{})
  if first(unit,9)<meta.get('level',999) or meta.get('rarity',8) not in (0,8) and first(unit,8)<meta['rarity']:continue
  missing.append(item)
 for item in missing:
  crafted=traincraft.craft_step(item,free_gear,materials,profile.get('level',0))
  if crafted and crafted['credits']<=credit_limit:
   return dict(**crafted,base=row['base'],name=row['name'],unitId=row['unitId'],
               gearBatchAllowed=True,authorizedGearTarget=row.get('authorizedGearTarget'))
 return row

def _quote_inputs(initial,profile):
 # These maps are read-only inputs to the quote builders. Keep their existing
 # last-row-wins semantics; shard claim totals deliberately use a different sum.
 roster={u['definition']:u for u in profile['roster']};inventory=decode(first(initial,5,b''))
 raw_units={text(decode(r),2).split(':')[0]:decode(r) for r in inventory.get(1,[])}
 gear={text(decode(r),1):first(decode(r),2) for r in inventory.get(10,[])}
 materials={text(decode(r),1):first(decode(r),2) for r in inventory.get(5,[])}
 return roster,raw_units,gear,materials

def quotes(initial,profile,goal,requirements=None,*,_prepared=None):
 if requirements is not None:selected=dict(requirements=requirements)
 elif goal=='QUESTS':
  from objectives import upgrade_targets
  selected=dict(requirements=upgrade_targets(initial,profile))
 else:selected=next((g for g in legends.GOALS if g['id']==goal),None)
 if not selected:raise ValueError('Choose a Galactic Legend goal before enabling upgrades')
 # Only actions.enrich shares this invocation-local memo. Every quote still
 # simulates its own full resources; no allocation is reserved across goals.
 if _prepared is None:inputs=_quote_inputs(initial,profile)
 else:
  if 'inputs' not in _prepared:_prepared['inputs']=_quote_inputs(initial,profile)
  inputs=_prepared['inputs']
 roster,raw_units,gear,materials=inputs;rows=[]
 from questera import active_era_units
 era_units=active_era_units(initial,profile)
 for req in selected['requirements']:
  base=req['base'];u=raw_units.get(base);unit=roster.get(base)
  if not u or not unit:continue
  target_stars=7 if req['kind']=='relic' else req['target'] if req['kind']=='star' else gear_stars(base,first(u,19,1),req['target'],first(u,8)) if req['kind']=='gear' else 0
  promotion=traincraft.promotion(u,base,target_stars,materials)
  if promotion:
   row=dict(**promotion,base=base,name=req['name'],unitId=text(u,1))
   if req.get('questCounter'):row['questCounter']=req['questCounter']
   rows.append(row);continue
  level_target=min(85,profile.get('level',85)) if req['kind']=='relic' else min(profile.get('level',85),max([first(u,9)]+[m.get('level',0) for m in gear_requirements(base,first(u,19,1),req['target'])])) if req['kind']=='gear' else 0
  if req['kind']=='level':
   from events import UNITS as ENTRY_UNITS
   if ENTRY_UNITS.get(base,{}).get('type')==1:level_target=min(req['target'],profile.get('level',85))
  if req['kind'] in ('relic','gear','level') and first(u,9)<level_target:
   # Current Era units are levelled with SagaRpc.LevelUpEraUnit. Their
   # displayed normal level is not a valid UnitRpc.TrainUnit target.
   if base in era_units:continue
   training=traincraft.training(u,base,level_target,materials)
   if training:rows.append(dict(**training,base=base,name=req['name'],unitId=text(u,1)));continue
  if req['kind'] not in ('relic','gear') or (unit['relic']>=req['target'] if req['kind']=='relic' else first(u,19,1)>=req['target']):continue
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
  elif req['kind']=='relic' and unit['stars']==7 and first(u,9)>=85:
   current=first(decode(first(u,22,b'')),1,1)
   # The native character-details flow automatically promotes locked relics
   # to RELICUNLOCKED before offering paid tiers. Protocol tiers 1/2 both
   # display as R0, but 1 -> 3 skips this required, free unlock operation.
   # The native promotion table has recipes only for R1 and above.
   if current==1:
    rows.append(dict(base=base,name=req['name'],kind='relic',unitId=id,target=0,protoTier=2,beforeProtoTier=1,relicUnlock=True,credits=0,materials=[],equipment=[]));continue
   if type(current) is not int or not 2<=current<=52:continue
   next_level=current-1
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
   if valid and balance(profile,1)>=credits:rows.append(dict(base=base,name=req['name'],kind='relic',unitId=id,target=next_level,protoTier=next_level+2,beforeProtoTier=current,credits=credits,materials=needed,equipment=[]))
 for row in rows:
  if row['kind'] in ('craft','gear-slot'):
   permission=next((r for r in selected['requirements'] if r['base']==row['base'] and r['kind'] in ('gear','relic')),None)
   if permission:row.update(gearBatchAllowed=not permission.get('slotCounter',False),authorizedGearTarget=13 if permission['kind']=='relic' else permission['target'])
  req=next((r for r in selected['requirements'] if r['base']==row['base'] and r.get('questCounter') and (row['kind']=='gear-slot' if r.get('slotCounter') else row['kind']=='gear-tier')),None)
  if req:row['questCounter']=req['questCounter']
 return rows

@upgrade_receipt_runner.managed
def run(session,payload,progress,requirements=None,max_actions=500,enrich_result=True,batch_slots=False,batch_actions=True):
 if set(payload)!={'legendGoal','creditLimit'}:raise ValueError('Choose a Legend goal and upgrade credit limit')
 budget=credit_policy.validate(payload['creditLimit'],1)
 profile=account_snapshot(session);results=[];spent=0;error=None;focus=None;rejection=None
 # One native SlotEquipment request accepts all owned pieces for this tier.
 # Smart can project that one receipt without a group-level account refresh.
 batch_slots=batch_slots or bool(getattr(getattr(session,'_smart_snapshot',None),'end_only',False))
 gear_runner=upgrade_receipt_runner.DeferredGearRunner(session) if batch_actions and not getattr(getattr(session,'_smart_snapshot',None),'end_only',False) else None
 gear_run_id=uuid.uuid4().hex
 if gear_runner:
  try:gear_runner.accept_fresh_baseline(profile)
  except (ValueError,upgrade_batch.UpgradeBatchBlocked):
   if native_session(session):raise
   gear_runner=None
 if requirements is None and payload['legendGoal']=='QUESTS':
  from objectives import upgrade_groups
  allowance=credit_policy.remaining(budget,profile,1)
  requirements=[]
  for label,targets in upgrade_groups(session._initial,profile):
   choices=quotes(session._initial,profile,'QUESTS',requirements=targets)
   affordable=any(r['credits']<=allowance or r['kind']=='training' and any(0<cost<=allowance for cost in r.get('costByMaterial',{}).values()) for r in choices)
   if affordable:
    requirements=targets;focus=label
    emit('Quest upgrade focus: '+label+' · recheck quests and rewards before later upgrade groups')
    break
 for _ in range(max_actions):
  allowance=credit_policy.remaining(budget,profile,1,spent)
  if focus:
   from objectives import upgrade_group
   requirements=upgrade_group(session._initial,profile,focus)
  candidates=quotes(session._initial,profile,payload['legendGoal'],requirements=requirements) if requirements is not None else quotes(session._initial,profile,payload['legendGoal'])
  from daily_training_recovery import rejected_bases
  excluded=rejected_bases(session)
  if excluded:candidates=[row for row in candidates if row['kind']!='training' or row['base'] not in excluded]
  for candidate in candidates:
   if candidate['kind']=='training' and candidate['credits']>allowance:
    available=allowance;selected=[];xp=0;credits=0
    xp_rates=candidate.get('xpByMaterial',{});credit_rates=candidate.get('costByMaterial',{})
    for material in sorted(candidate['materials'],key=lambda m:(credit_rates[m['id']]/xp_rates[m['id']], -xp_rates[m['id']],m['id'])):
     rate=credit_rates[material['id']];xp_rate=xp_rates[material['id']]
     qty=min(material['quantity'],available//rate)
     if qty<=0:continue
     row=dict(material,quantity=qty);selected.append(row);available-=qty*rate;credits+=qty*rate;xp+=qty*xp_rate
    if selected:
     candidate['materials']=selected;candidate['credits']=credits
     unit=next(decode(r) for r in decode(first(session._initial,5,b'')).get(1,[]) if text(decode(r),1)==candidate['unitId'])
     candidate['expectedXp']=first(unit,10)+xp
     table=traincraft.DATA['xpTables'].get(traincraft.DATA['unitXpTables'].get(candidate['base'],''),{})
     if table:candidate['expectedXp']=min(candidate['expectedXp'],max(table.values()))
     candidate['target']=min(candidate['target'],max((int(index)+1 for index,value in table.items() if value<=candidate['expectedXp']),default=first(unit,9)))
  row=next((r for r in candidates if r['credits']<=allowance),None)
  if not row:break
  if gear_runner:
   batch=upgrade_batch.prepare(session._initial,profile,row,equipment_data=DATA,crafting_data=traincraft.DATA,craft_step=traincraft.craft_step,credit_limit=allowance,max_entries=6,request_token=getattr(session,'_request_token',None),min_entries=1)
   if batch:
    try:
     fresh,group=gear_runner.execute(batch,gear_run_id+':'+str(_))
     if group.get('duplicate'):error='Gear group was already handled; stopped without resending';break
     profile=fresh;spent+=group['creditsSpent']
     receipt=dict(group,activity=row['name']+' '+batch.kind,target=row['target'],credits=group['creditsSpent'])
     results.append(receipt);error=group.get('error')
     emit(f"{row['name']} {batch.kind}: {batch.count} actions in one native request · {'response confirmed' if group.get('responseConfirmed') else 'verified' if not error else 'unverified'} · spent {group['creditsSpent']} credits",'warning' if error else 'success')
     progress(dict(results=list(results),creditsSpent=spent,creditLimit=budget,running=True,error=error))
     if error:break
     continue
    except RpcError as failure:
     error=f"{row['name']} {batch.kind}: server code {failure.code}; stopped without retrying"
     results.append(dict(activity=row['name']+' '+batch.kind,status='rejected',serverCode=failure.code,expectedCredits=batch.credits,actionsGrouped=batch.count));break
    except Exception:
     error='Native gear group could not be confirmed; stopped without retrying';break
   if gear_runner.pending:
    try:
     profile,issues=gear_runner.settle()
     if issues:error='Gear burst did not match the final account snapshot; stopped without retrying';break
     emit('Gear burst confirmed · one account snapshot before the next dependent upgrade')
     continue
    except Exception:error='Gear burst confirmation failed; stopped without retrying';break
  if batch_slots:
   # Leave a bounded run's last action available for its owned equip request.
   if max_actions>1 and _<max_actions-1:row=craft_before_slot_batch(session._initial,profile,row,allowance)
   row=owned_slot_batch(session._initial,row)
  before=balance(profile,1);before_crystals=balance(profile,2);before_currencies={c['type']:c['quantity'] for c in profile.get('currencies',[])}
  request=field(1,row['unitId'])
  service='UnitRpc';before_inventory=decode(first(session._initial,5,b''));before_materials=traincraft.counts(before_inventory,5);before_gear=traincraft.counts(before_inventory,10)
  if row['kind']=='training':method='TrainUnit';request+=b''.join(field(3,field(1,c['id'])+field(2,c['quantity'])) for c in row['materials'])
  elif row['kind']=='star':method='PromoteUnit'
  elif row['kind']=='craft':service='CraftingRpc';method='Craft';request=field(1,row['recipe'])
  elif row['kind']=='relic':
   method='PromoteRelic';request+=field(2,row['protoTier'])
   emit(f"{row['name']} relic {'unlock' if row.get('relicUnlock') else 'promotion'} · protocol tier {row.get('beforeProtoTier','unknown')} → {row['protoTier']} · {row['credits']} credits")
  elif row['kind']=='gear-tier':method='TierUpUnit';request+=field(2,row['target'])
  elif row['kind']=='gear-slots':
   method='SlotEquipment';request+=b''.join(field(2,field(1,s['id'])+field(2,s['slot'])) for s in row['slots'])
   emit(f"{row['name']} gear · equip {len(row['slots'])} slots in one request")
  else:method='SlotEquipment';request+=field(2,field(1,row['item'])+field(2,row['slot']))
  try:
   response=session.rpc(service,method,request);profile=account_snapshot(session);debit=before-balance(profile,1);spent+=max(0,debit)
   raw=next((decode(r) for r in decode(first(session._initial,5,b'')).get(1,[]) if text(decode(r),1)==row['unitId']),{})
   inventory=decode(first(session._initial,5,b''));after_materials=traincraft.counts(inventory,5);after_gear=traincraft.counts(inventory,10)
   verified=first(raw,10)>=row['expectedXp'] if row['kind']=='training' else first(raw,8)==row['target'] if row['kind']=='star' else after_gear.get(row['item'],0)==before_gear.get(row['item'],0)+1 if row['kind']=='craft' else first(decode(first(raw,22,b'')),1)>=row['protoTier'] if row['kind']=='relic' else first(raw,19)>=row['target'] if row['kind']=='gear-tier' else any(first(decode(r),2)==row['slot'] and text(decode(r),1)==row['item'] for r in raw.get(18,[]))
   if row['kind']=='gear-slots':verified=all(any(first(decode(r),2)==s['slot'] and text(decode(r),1)==s['id'] for r in raw.get(18,[])) for s in row['slots'])
   expected_material_debits=aggregate_cost(row['materials']);expected_equipment_debits=aggregate_cost(row['equipment'])
   observed_material_debits={id:before_materials.get(id,0)-after_materials.get(id,0) for id in expected_material_debits}
   observed_equipment_debits={id:before_gear.get(id,0)-after_gear.get(id,0) for id in expected_equipment_debits}
   materials_match=observed_material_debits==expected_material_debits
   equipment_match=observed_equipment_debits==expected_equipment_debits
   if row['kind']=='training':verified=verified and first(raw,9)>=row['target']
   counter=row.get('questCounter');counter_after=None;counter_advanced=True
   if counter:
    counter_after=next((decode(r) for r in session._initial.get(21,[]) if text(decode(r),1)==counter['id']),{})
    counter_advanced=bool(counter_after) and (first(counter_after,2)>counter['current'] or bool(first(counter_after,4)))
   other_currency_changes={k:v-balance(profile,k) for k,v in before_currencies.items() if k not in (1,2) and v!=balance(profile,k)}
   confirmed=verified and materials_match and equipment_match and debit==row['credits'] and balance(profile,2)==before_crystals and counter_advanced and not other_currency_changes
   receipt=dict(activity=row['name']+' '+row['kind'],status='upgraded' if confirmed else 'unverified',credits=max(0,debit),target=row['target'])
   if row['kind']=='gear-slots':receipt['slotsEquipped']=len(row['slots'])
   if counter:receipt.update(questId=counter['id'],questBefore=counter['current'],questCurrent=first(counter_after,2),questTarget=counter['target'],questProgressVerified=counter_advanced)
   if not confirmed:
    reasons=mismatch_details(row,raw,verified,debit,before_crystals,balance(profile,2),expected_material_debits,observed_material_debits,expected_equipment_debits,observed_equipment_debits)
    if not counter_advanced:reasons.append(f"quest {counter['id']} expected progress above {counter['current']}, observed {first(counter_after,2)}")
    reasons.extend(f'currency {k}: unexpected debit {amount}; expected 0' for k,amount in other_currency_changes.items())
    receipt.update(mismatches=reasons,observedStars=first(raw,8),observedLevel=first(raw,9),observedXp=first(raw,10),expectedXp=row.get('expectedXp'),expectedCredits=row['credits'],observedCredits=debit,unitResultMatched=verified,crystalsMatched=balance(profile,2)==before_crystals,expectedMaterials=expected_material_debits,observedMaterialDebits=observed_material_debits,expectedEquipment=expected_equipment_debits,observedEquipmentDebits=observed_equipment_debits,materialsMatched=materials_match,equipmentMatched=equipment_match,nativeReceipt=native_receipt(response,row['unitId'],method))
   results.append(receipt)
   emit(f"{row['name']} {row['kind']}: {'verified' if confirmed else 'unverified'} · {max(0,debit)} credits",'success' if confirmed else 'warning')
   if counter:emit(f"Quest progress: {counter['current']} → {first(counter_after,2)}/{counter['target']}"+(' verified' if counter_advanced else ' (no saved progress)'),'success' if counter_advanced else 'warning')
   if not confirmed:
    for reason in reasons:emit(f"Upgrade verification · {row['name']} ({row['kind']}): {reason}",'warning')
    error=f"Upgrade result or cost did not match the preview for {row['name']} ({row['kind']}): "+'; '.join(reasons)+'; stopped without retrying'
    progress(dict(results=list(results),creditsSpent=spent,creditLimit=budget,running=True,error=error))
    break
   if gear_runner:gear_runner.accept_fresh_baseline(profile)
  except RpcError as failure:
   target=f"level {row['target']}" if row['kind']=='training' else str(row['target'])
   meaning='RECORDNOTFOUND' if failure.code==32 else 'request rejected'
   error=f"{row['name']} {row['kind']} to {target}: server code {failure.code} ({meaning}); stopped without retrying"
   rejection=dict(serverCode=failure.code,base=row['base'],name=row['name'],kind=row['kind'],target=row['target'],expectedCredits=row['credits'],materials=aggregate_cost(row['materials']))
   if row['kind']=='training':
    raw=next((decode(r) for r in before_inventory.get(1,[]) if text(decode(r),1)==row['unitId']),{})
    rejection.update(unitFingerprint=hashlib.sha256(row['unitId'].encode()).hexdigest(),beforeUnit=dict(level=first(raw,9),xp=first(raw,10)),beforeCurrencies={str(k):v for k,v in before_currencies.items()},beforeMaterials={id:before_materials.get(id,0) for id in rejection['materials']})
   results.append(dict(activity=row['name']+' '+row['kind'],status='rejected',serverCode=failure.code,target=row['target'],expectedCredits=row['credits'],materials=rejection['materials']))
   emit(error,'warning');break
  except Exception:error='Upgrade could not be confirmed; stopped without retrying';break
  progress(dict(results=list(results),creditsSpent=spent,creditLimit=budget,running=True))
 if gear_runner and gear_runner.pending and not error:
  try:
   profile,issues=gear_runner.settle()
   if issues:error='Gear burst did not match the final account snapshot; stopped without retrying'
  except Exception:error='Gear burst confirmation failed; stopped without retrying'
 uncertain=bool(error and gear_runner and (gear_runner.pending or gear_runner.state.blocked))
 if gear_runner and gear_runner.pending and error:profile=gear_runner.abort()
 return (finish_snapshot(session,profile) if enrich_result and not error else profile),dict(results=results,creditsSpent=spent,creditLimit=budget,running=False,error=error,spendingUncertain=uncertain,focus=focus,rejection=rejection)
