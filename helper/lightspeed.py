"""Apply owned Lightspeed tokens to useful native-eligible unit upgrades."""
import upgrade_inventory,objectives,job_control,traincraft,unlocks
from protocol import decode,first,text,field,account_snapshot,ALLOWED_METHODS
from events import UNITS
from free_rewards import seconds
from inbox import localize
from operation_log import emit
DATA=upgrade_inventory.DATA
ALLOWED_METHODS.add(('LightspeedTokenRpc','ApplyLightspeedToken'))

def stats(unit):
 return dict(level=first(unit,9),stars=first(unit,8),gear=first(unit,19,1),relicTier=first(decode(first(unit,22,b'')),1,1))

def skill_tiers(unit):
 result={}
 for raw in unit.get(16,[]):
  skill=decode(raw);tier=first(skill,2)&0xffffffff
  result[text(skill,1)]=tier-(1<<32) if tier>=1<<31 else tier
 return result

def shard_cost(base,stars,target,materials):
 """LSTs consume owned shards toward the granted rarity, retaining surplus.

 Resolve the quantity from native activation/promotion recipes. Unknown chains
 are not a license to consume arbitrary materials. No training/gear is charged.
 """
 needed={}
 if stars>=target:return needed
 if not stars:
  activation=next((u for u in unlocks.UNITS if u['base']==base),None)
  if not activation or activation['stars']>target:return None
  for item in activation['ingredients']:
   if item['type']!=7:continue
   qty=item.get('minQuantity',0)
   if qty<=0 or qty!=item.get('maxQuantity'):return None
   needed[item['id']]=needed.get(item['id'],0)+qty
  stars=activation['stars']
 chain=traincraft.DATA.get('promotionChains',{}).get(base,{})
 for rarity in range(stars,target):
  step=chain.get(str(rarity))
  if not step or not step.get('materials'):return None
  for item in step['materials']:
   qty=item.get('quantity',0)
   if type(qty)!=int or qty<=0:return None
   needed[item['id']]=needed.get(item['id'],0)+qty
 return {id:min(qty,materials.get(id,0)) for id,qty in needed.items() if materials.get(id,0)>0}

def quotes(initial,profile,goal=''):
 inventory=decode(first(initial,5,b''));owned={text(decode(r),2).split(':')[0]:decode(r) for r in inventory.get(1,[])};materials=traincraft.counts(inventory,5)
 requirements=objectives.upgrade_targets(initial,profile,include_journeys=False)
 if goal:
  import legends
  selected=next((g for g in legends.GOALS if g['id']==goal),None)
  if not selected:raise ValueError('Choose a supported Legend goal')
  requirements=selected['requirements']+requirements
 priorities={r['base'] for r in requirements};rows=[]
 for raw in inventory.get(14,[]):
  token=decode(raw);definition=DATA['tokens'].get(text(token,3),{});upgrade=definition.get('unitUpgrade') or {};expiry=seconds(first(token,2))
  if not upgrade or expiry and expiry<=profile['serverTime']:continue
  target=dict(level=upgrade.get('level',1),stars=upgrade.get('rarity',1),gear=upgrade.get('tier',1),relicTier=upgrade.get('relicTier',1))
  if not all(type(v)==int for v in target.values()) or not 1<=target['level']<=85 or not 1<=target['stars']<=7 or not 1<=target['gear']<=13 or not 1<=target['relicTier']<=52:continue
  eligible=definition.get('applicableUnitDefs',[])
  for base in eligible:
   meta=UNITS.get(base,{});unit=owned.get(base,{})
   if meta.get('type')!=definition.get('combatType',1):continue
   # Named tokens may activate their named unit. Flexible tokens prefer owned
   # roster units until their unowned-unit selection has separate validation.
   if not unit and len(eligible)!=1:continue
   before=stats(unit);expected={k:max(v,target[k]) for k,v in before.items()}
   gains={k:expected[k]-v for k,v in before.items()}
   if not any(gains.values()):continue # Ability-only uses require further verification.
   debit=shard_cost(base,first(unit,8),expected['stars'],materials)
   if debit is None:continue
   value=gains['level']+20*gains['stars']+30*gains['gear']+70*gains['relicTier']
   rows.append(dict(tokenId=text(token,1),definition=text(token,3),base=base,name=meta.get('name',base),tokenName=localize(definition.get('nameKey','')) or text(token,3),before=before,expected=expected,materialDebits=debit,eligibleCount=len(eligible),expiresAt=expiry,priority=base in priorities,value=value))
 return sorted(rows,key=lambda r:(r['eligibleCount']!=1,r['expiresAt'] or 10**20,r['eligibleCount'],not r['priority'],-r['value'],r['base'],r['tokenId']))

def run(session,payload,progress):
 if set(payload)-{'legendGoal','maxTokens'}:raise ValueError('Lightspeed upgrades use owned tokens only')
 maximum=payload.get('maxTokens',100);goal=payload.get('legendGoal','')
 if type(maximum)!=int or not 1<=maximum<=500:raise ValueError('Choose 1–500 Lightspeed token applications')
 profile=account_snapshot(session);results=[];used=0;error=None;crystals=0;credits=0
 for _ in range(maximum):
  job_control.checkpoint();row=next(iter(quotes(session._initial,profile,goal)),None)
  if not row:break
  inventory=decode(first(session._initial,5,b''));currencies={c['type']:c['quantity']+c.get('bonus',0) for c in profile['currencies']};materials={text(decode(r),1):first(decode(r),2) for r in inventory.get(5,[])};before_tokens={text(decode(r),1) for r in inventory.get(14,[])}
  original=next((decode(r) for r in inventory.get(1,[]) if text(decode(r),2).split(':')[0]==row['base']),{})
  skills=skill_tiers(original)
  emit('Apply owned Lightspeed token · '+row['tokenName']+' → '+row['name'])
  try:
   response=session.rpc('LightspeedTokenRpc','ApplyLightspeedToken',field(1,row['tokenId'])+field(2,row['base']));profile=account_snapshot(session)
  except Exception:error='Lightspeed token application could not be confirmed; stopped without retrying';break
  after_inv=decode(first(session._initial,5,b''));after=next((decode(r) for r in after_inv.get(1,[]) if text(decode(r),2).split(':')[0]==row['base']),{})
  remaining={text(decode(r),1) for r in after_inv.get(14,[])};after_m={text(decode(r),1):first(decode(r),2) for r in after_inv.get(5,[])};after_skills=skill_tiers(after)
  consumed=row['tokenId'] not in remaining;used+=int(consumed)
  after_currencies={c['type']:c['quantity']+c.get('bonus',0) for c in profile['currencies']};crystals+=max(0,currencies.get(2,0)-after_currencies.get(2,0));credits+=max(0,currencies.get(1,0)-after_currencies.get(1,0))
  observed=stats(after);ranges=dict(level=85,stars=7,gear=13,relicTier=52)
  valid=consumed and before_tokens-{row['tokenId']}<=remaining and all(row['expected'][k]<=value<=ranges[k] for k,value in observed.items()) and all(after_skills.get(id,-1)>=tier for id,tier in skills.items()) and all(after_currencies.get(kind,0)>=quantity for kind,quantity in currencies.items()) and all(quantity-after_m.get(id,0)==row['materialDebits'].get(id,0) for id,quantity in materials.items())
  material_debits={id:quantity-after_m.get(id,0) for id,quantity in materials.items() if quantity>after_m.get(id,0)}
  currency_debits={kind:quantity-after_currencies.get(kind,0) for kind,quantity in currencies.items() if quantity>after_currencies.get(kind,0)}
  skill_regressions={id:dict(before=tier,after=after_skills.get(id)) for id,tier in skills.items() if after_skills.get(id,-1)<tier}
  native_debits={}
  for delta in response.get(1,[]):
   debit=decode(first(decode(delta),2,b''))
   for item in debit.get(4,[]):
    item=decode(item);id=text(item,1);native_debits[id]=native_debits.get(id,0)+first(item,2)
  results.append(dict(activity=row['name']+' Lightspeed upgrade',token=row['definition'],base=row['base'],before=row['before'],expected=row['expected'],current=stats(after),tokenConsumed=consumed,status='upgraded' if valid else 'unverified',materialDebits=material_debits,currencyDebits=currency_debits,skillRegressions=skill_regressions,nativeMaterialDebits=native_debits,otherTokensMissing=sorted(before_tokens-{row['tokenId']}-remaining)))
  if not valid:
   reasons=[]
   if not consumed:reasons.append('token still present')
   if before_tokens-{row['tokenId']}-remaining:reasons.append('another token disappeared')
   for key,value in observed.items():
    if not row['expected'][key]<=value<=ranges[key]:reasons.append(f"{key}: expected at least {row['expected'][key]}, observed {value}")
   if skill_regressions:reasons.append('ability tiers decreased: '+str(skill_regressions))
   if currency_debits:reasons.append('unexpected currency debit: '+str(currency_debits))
   material_changes={id:quantity-after_m.get(id,0) for id,quantity in materials.items() if quantity-after_m.get(id,0)!=row['materialDebits'].get(id,0)}
   if material_changes:reasons.append(f"shards/materials: expected {row['materialDebits']}, mismatched changes {material_changes}")
   error=row['name']+' Lightspeed upgrade did not match the preview: '+'; '.join(reasons)+'; stopped without retrying';emit(error,'warning');break
  emit(f"{row['name']} Lightspeed upgrade verified · level {stats(after)['level']} · {stats(after)['stars']} stars · gear {stats(after)['gear']} · relic {max(0,stats(after)['relicTier']-2)} · no currency spent",'success')
  progress(dict(results=list(results),tokensUsed=used,running=True))
 remaining=len(decode(first(session._initial,5,b'')).get(14,[]))
 if remaining and not results and not error:results.append(dict(activity='Lightspeed tokens',status='blocked',reason='No known unexpired owned token provides a verified core-stat improvement to an eligible unit; ability-only token uses are not yet automated'))
 return profile,dict(results=results,tokensUsed=used,remainingTokens=remaining,crystalsSpent=crystals,creditsSpent=credits,error=error,running=False)
