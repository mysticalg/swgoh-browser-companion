"""Owned-resource ability-rank lessons; native costs and server quest progress."""
import gzip,json,re
from pathlib import Path
import objectives,traincraft,job_control
from protocol import decode,first,text,field,account_snapshot,ALLOWED_METHODS
from farming import balance
from inbox import localize
from events import UNITS
from operation_log import emit

with gzip.open(Path(__file__).with_name('skill-upgrade-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
ALLOWED_METHODS.add(('UnitRpc','CraftSkill'))
LESSON=re.compile(r'Upgrade (\d+) Abilities to level ([234])\.?',re.I)
MATERIAL_LESSON=re.compile(r'Use (\d+) (Mk I|Mk II|Mk III|Omega|Zeta|Omicron) ability materials\.?',re.I)
ABILITY_MATERIAL_IDS={'mk i':'ability_mat_A','mk ii':'ability_mat_B','mk iii':'ability_mat_C','omega':'ability_mat_D','zeta':'ability_mat_E','omicron':'ability_mat_F'}

def plans(initial,profile):
 rows=[]
 for parent in objectives.overview(initial,profile['serverTime']):
  if parent.get('claimed') or parent.get('ready') or parent.get('passGated') or parent.get('claimBlocked') or parent.get('shardRequirements'):continue
  for task in parent.get('tasks') or [parent]:
   match=LESSON.fullmatch(task.get('description',''))
   material=MATERIAL_LESSON.fullmatch(task.get('description',''))
   if task.get('claimed') or task.get('target',0)<=task.get('current',0):continue
   if match:
    rows.append(dict(parentId=parent['id'],id=task['id'],activity=task['description'],current=task.get('current',0),target=task['target'],rank=int(match[2]),kind='rank'))
   elif material:
    material_id=ABILITY_MATERIAL_IDS.get(material[2].lower())
    if material_id:
     rows.append(dict(parentId=parent['id'],id=task['id'],activity=task['description'],current=task.get('current',0),target=task['target'],kind='material',materialId=material_id,materialLabel=material[2],requested=int(material[1])))
 return sorted(rows,key=lambda r:(0 if r.get('kind')=='material' else 1,r.get('rank',0),r['target']-r['current'],r['id']))

def material_quote(initial,profile,material_id,credit_limit):
 """Quote one native ability-rank step that consumes the requested material.

 Material-use quests are server counters tied to the exact material debit, so
 this path never substitutes a different tier or sends a synthetic counter.
 """
 inventory=decode(first(initial,5,b''));materials=traincraft.counts(inventory,5);choices=[]
 if materials.get(material_id,0)<=0:return None
 for raw in inventory.get(1,[]):
  unit=decode(raw);definition=text(unit,2);base=definition.split(':')[0];meta=DATA['units'].get(definition,{})
  if meta.get('type')!=1 or 'release_era_00_legacy' not in meta.get('categories',[]):continue
  tiers=skill_tiers(unit)
  if tiers is None:continue
  relic=first(decode(first(unit,22,b'')),1,1)
  for reference in meta.get('abilities',[]):
   if reference.get('requiredSkillTier')!=-1 or reference.get('unlockRecipeId') or reference.get('inheritMappingId'):continue
   if reference.get('requiredTier',1)>first(unit,19,1) or (reference.get('requiredRarity',8) not in (8,0) and reference['requiredRarity']>first(unit,8)):continue
   if reference.get('requiredRelicTier',1)>relic:continue
   matches=[s for s in meta.get('skills',[]) if s['skillId'] in DATA['skills'] and DATA['skills'][s['skillId']]['abilityReference']==reference['abilityId']]
   if len(matches)!=1:continue
   skill_ref=matches[0]
   if skill_ref.get('requiredTier',1)>first(unit,19,1) or (skill_ref.get('requiredRarity',8) not in (8,0) and skill_ref['requiredRarity']>first(unit,8)) or skill_ref.get('requiredRelicTier',1)>relic:continue
   skill=DATA['skills'][skill_ref['skillId']];current=tiers.get(skill['id'],-1)
   chain_credits=0;chain_materials={}
   for tier in range(current+1,len(skill.get('tier',[]))):
    gate=skill['tier'][tier];recipe=DATA['recipes'].get(gate.get('recipeId'),{})
    if gate.get('isZetaTier') or gate.get('isOmicronTier') or gate.get('requiredUnitLevel',1)>first(unit,9) or gate.get('requiredUnitTier',1)>first(unit,19,1) or gate.get('requiredUnitRarity',1)>first(unit,8) or gate.get('requiredUnitRelicTier',1)>relic:break
    if recipe.get('type')!=6 or recipe.get('craftRequirement') or recipe.get('unlockLevel',0)>profile.get('level',0) or not recipe.get('ingredients'):break
    cost=0;debits={};valid=True
    for item in recipe['ingredients']:
     qty=item.get('minQuantity',0)
     if type(qty)!=int or qty<=0 or qty!=item.get('maxQuantity'):valid=False;break
     if item['type']==3 and item['id']=='GRIND':cost+=qty
     elif item['type']==7:debits[item['id']]=debits.get(item['id'],0)+qty
     else:valid=False;break
    if not valid:break
    chain_credits+=cost
    for id,qty in debits.items():chain_materials[id]=chain_materials.get(id,0)+qty
    if chain_credits>min(credit_limit,balance(profile,1)) or any(materials.get(id,0)<qty for id,qty in chain_materials.items()):break
    if material_id not in debits:continue
    ability=DATA['abilities'].get(reference['abilityId'],{})
    choices.append(dict(unitId=text(unit,1),base=base,name=UNITS.get(base,{}).get('name',base),skillId=skill['id'],ability=localize(ability.get('nameKey','')) or skill['id'],beforeRank=current+2,rank=tier+2,credits=chain_credits,steps=[dict(tier=tier,credits=chain_credits,materials=dict(chain_materials))],level=first(unit,9),materialQuantity=chain_materials[material_id],materialId=material_id))
    break
 return min(choices,key=lambda r:(r['materialQuantity'],r['credits'],-r['level'],r['base'],r['skillId']),default=None)

def skill_tiers(unit):
 rows=[decode(r) for r in unit.get(16,[])]
 result={text(r,1):first(r,2) for r in rows}
 if len(result)!=len(rows):return None
 return result

def quote(initial,profile,rank,credit_limit,*,base_filter=None,skill_filter=None,requirements_only=False):
 """Plan the entire remaining rank chain before starting its first step.

 Legacy basic/special references with requiredSkillTier=-1 display tier+2;
 absent skill=-1 is rank1. PopulateSkillDefinitions uses the raw tier list;
 UnitDO.Factory copies protocol Skill.tier unchanged into its dictionary.
 """
 if type(rank)!=int or rank not in (2,3,4):return None
 inventory=decode(first(initial,5,b''));materials=traincraft.counts(inventory,5);choices=[]
 for raw in inventory.get(1,[]):
  unit=decode(raw);definition=text(unit,2);base=definition.split(':')[0];meta=DATA['units'].get(definition,{})
  if base_filter is not None and base!=base_filter:continue
  if meta.get('type')!=1 or 'release_era_00_legacy' not in meta.get('categories',[]):continue
  tiers=skill_tiers(unit)
  if tiers is None:continue
  for reference in meta.get('abilities',[]):
   if reference.get('requiredSkillTier')!=-1 or reference.get('unlockRecipeId') or reference.get('inheritMappingId'):continue
   if reference.get('requiredTier',1)>first(unit,19,1) or reference.get('requiredRarity',8) not in (8,0) and reference['requiredRarity']>first(unit,8):continue
   relic=first(decode(first(unit,22,b'')),1,1)
   if reference.get('requiredRelicTier',1)>relic:continue
   matches=[s for s in meta.get('skills',[]) if s['skillId'] in DATA['skills'] and DATA['skills'][s['skillId']]['abilityReference']==reference['abilityId']]
   if len(matches)!=1:continue
   skill_ref=matches[0]
   if skill_ref.get('requiredTier',1)>first(unit,19,1) or skill_ref.get('requiredRarity',8) not in (8,0) and skill_ref['requiredRarity']>first(unit,8) or skill_ref.get('requiredRelicTier',1)>relic:continue
   skill=DATA['skills'][skill_ref['skillId']];current=tiers.get(skill['id'],-1);target=rank-2
   if skill_filter is not None and skill['id']!=skill_filter:continue
   if type(current)!=int or current < -1 or current>=target:continue
   steps=[];credits=0;needed={};valid=True
   for tier in range(current+1,target+1):
    if tier>=len(skill.get('tier',[])):valid=False;break
    gate=skill['tier'][tier];recipe=DATA['recipes'].get(gate.get('recipeId'),{})
    if gate.get('isZetaTier') or gate.get('isOmicronTier') or gate.get('requiredUnitLevel',1)>first(unit,9) or gate.get('requiredUnitTier',1)>first(unit,19,1) or gate.get('requiredUnitRarity',1)>first(unit,8) or gate.get('requiredUnitRelicTier',1)>relic:valid=False;break
    # RequiredEraLevel is not consulted by native CanUpgradeAbilityOnUnit
    # for these legacy units. Era units remain outside this handler.
    if recipe.get('type')!=6 or recipe.get('craftRequirement') or recipe.get('unlockLevel',0)>profile.get('level',0) or not recipe.get('ingredients'):valid=False;break
    cost=0;debits={}
    for item in recipe['ingredients']:
     qty=item.get('minQuantity',0)
     if type(qty)!=int or qty<=0 or qty!=item.get('maxQuantity'):valid=False;break
     if item['type']==3 and item['id']=='GRIND':cost+=qty
     elif item['type']==7:debits[item['id']]=debits.get(item['id'],0)+qty
     else:valid=False;break
    if not valid:break
    credits+=cost
    for id,qty in debits.items():needed[id]=needed.get(id,0)+qty
    steps.append(dict(tier=tier,credits=cost,materials=debits))
   if not valid or not steps:continue
   shortfall=max(0,credits-min(credit_limit,balance(profile,1)));missing={id:qty-materials.get(id,0) for id,qty in needed.items() if materials.get(id,0)<qty}
   if not requirements_only and (shortfall or missing):continue
   ability=DATA['abilities'].get(reference['abilityId'],{})
   row=dict(unitId=text(unit,1),base=base,name=UNITS.get(base,{}).get('name',base),skillId=skill['id'],ability=localize(ability.get('nameKey','')) or skill['id'],beforeRank=current+2,rank=rank,credits=credits,steps=steps,level=first(unit,9))
   if requirements_only:row.update(affordable=not shortfall and not missing,creditsShortfall=shortfall,missingMaterials=missing)
   choices.append(row)
 return min(choices,key=lambda r:(len(r['steps']),r['credits'],-r['level'],r['base'],r['skillId']),default=None)

def craft_quote(session,profile,row):
 """Apply one exact owned-resource rank chain; verify each native debit."""
 fresh=quote(session._initial,profile,row['rank'],row['credits'],base_filter=row['base'],skill_filter=row['skillId'])
 if fresh is None or fresh!={k:v for k,v in row.items() if k not in ('featId','nodeId')}:
  return profile,dict(error='The owned ability quote changed; no upgrade sent',creditsSpent=0)
 spent=0;crystals=0;error=None
 for step in row['steps']:
  job_control.checkpoint();before={c['type']:c['quantity'] for c in profile['currencies']};materials=traincraft.counts(decode(first(session._initial,5,b'')),5)
  try:
   session.rpc('UnitRpc','CraftSkill',field(1,row['unitId'])+field(2,row['skillId'])+field(3,step['tier']));profile=account_snapshot(session)
  except Exception:
   error='Ability preparation could not be confirmed; stopped without retrying';break
  debit=before.get(1,0)-balance(profile,1);spent+=max(0,debit);crystals+=max(0,before.get(2,0)-balance(profile,2))
  inv=decode(first(session._initial,5,b''));after=traincraft.counts(inv,5)
  units=[decode(raw) for raw in inv.get(1,[]) if text(decode(raw),1)==row['unitId']]
  ranks=skill_tiers(units[0]) if len(units)==1 else None
  currencies_match=all(before.get(k,0)-balance(profile,k)==(step['credits'] if k==1 else 0) for k in set(before)|{c['type'] for c in profile['currencies']})
  materials_match=all(materials.get(k,0)-after.get(k,0)==step['materials'].get(k,0) for k in set(materials)|set(after))
  if ranks is None or ranks.get(row['skillId'])!=step['tier'] or not currencies_match or not materials_match:
   error='Ability preparation rank or cost did not match the native quote; stopped without retrying';break
  emit(f"{row['name']} · {row['ability']} rank {step['tier']+2} verified · {debit:,} credits",'success')
 result=dict(activity='Conquest Blind ability preparation',base=row['base'],ability=row['ability'],skillId=row['skillId'],rank=row['rank'],
  status='unverified' if error else 'upgraded',creditsSpent=spent,error=error,crystalsSpent=crystals)
 if error:result.update(reconciliationNeeded=True,spendingUncertain=True)
 return profile,result

def run(session,payload,progress):
 if set(payload)-{'creditLimit','maxAbilities'}:raise ValueError('Unknown ability quest option')
 limit=payload.get('creditLimit',0);maximum=payload.get('maxAbilities',20)
 if type(limit)!=int or not 0<=limit<=10**12 or type(maximum)!=int or not 1<=maximum<=100:raise ValueError('Choose valid ability upgrade limits')
 profile=account_snapshot(session);results=[];spent=0;crystals=0;upgraded=0;error=None;excluded=set()
 paused=getattr(session,'_quest_skills_paused',set());session._quest_skills_paused=paused
 for _ in range(maximum):
  job_control.checkpoint()
  lesson=next((r for r in plans(session._initial,profile) if r['id'] not in excluded and (r['id'],r['current']) not in paused),None)
  if not lesson:break
  row=(material_quote(session._initial,profile,lesson['materialId'],max(0,limit-spent)) if lesson.get('kind')=='material' else quote(session._initial,profile,lesson['rank'],max(0,limit-spent)))
  if not row:
   excluded.add(lesson['id']);reason=('No eligible ability-rank recipe consumes the requested material with owned materials and the remaining credit limit' if lesson.get('kind')=='material' else 'No eligible legacy basic/special ability can reach this rank with owned materials and the remaining credit limit');results.append(dict(activity=lesson['activity'],questId=lesson['id'],status='blocked',reason=reason));continue
  emit(f"Ability quest: {lesson['activity']} · {row['name']} · {row['ability']} rank {row['beforeRank']} → {row['rank']}")
  for step in row['steps']:
   job_control.checkpoint();before={c['type']:c['quantity'] for c in profile['currencies']};materials=traincraft.counts(decode(first(session._initial,5,b'')),5)
   try:
    session.rpc('UnitRpc','CraftSkill',field(1,row['unitId'])+field(2,row['skillId'])+field(3,step['tier']));profile=account_snapshot(session)
   except Exception:error='Ability upgrade could not be confirmed; stopped without retrying';break
   debit=before.get(1,0)-balance(profile,1);spent+=max(0,debit);crystals+=max(0,before.get(2,0)-balance(profile,2))
   inventory=decode(first(session._initial,5,b''));after=traincraft.counts(inventory,5)
   unit=next((decode(r) for r in inventory.get(1,[]) if text(decode(r),1)==row['unitId']),{})
   observed=skill_tiers(unit)
   currencies_match=all(before.get(kind,0)-balance(profile,kind)==(step['credits'] if kind==1 else 0) for kind in set(before)|{c['type'] for c in profile['currencies']})
   materials_match=all(materials.get(id,0)-after.get(id,0)==qty for id,qty in step['materials'].items()) and all(materials.get(id,0)-after.get(id,0)<=step['materials'].get(id,0) for id in set(materials)|set(after))
   if observed is None or observed.get(row['skillId'])!=step['tier'] or not currencies_match or not materials_match or spent>limit:
    error=f"Ability upgrade result or cost did not match the preview for {row['name']} · {row['ability']}; stopped without retrying";break
   emit(f"{row['name']} · {row['ability']} rank {step['tier']+2} verified · {debit:,} credits",'success')
  if error:results.append(dict(activity=lesson['activity'],questId=lesson['id'],status='unverified',reason=error));break
  upgraded+=1
  parent=next((r for r in objectives.overview(session._initial,profile['serverTime']) if r['id']==lesson['parentId']),{})
  task=next((r for r in parent.get('tasks',[]) if r['id']==lesson['id']),{}) if parent.get('tasks') else parent
  advanced=task.get('current',0)>lesson['current'] or parent.get('claimed',False)
  reason=None if advanced else 'Ability rank verified but the quest counter did not increase; no further upgrades attempted for this quest state'
  results.append(dict(activity=lesson['activity'],questId=lesson['id'],base=row['base'],ability=row['ability'],rank=row['rank'],status='progress verified' if advanced else 'blocked',before=lesson['current'],current=task.get('current'),target=lesson['target'],reason=reason))
  emit(f"{lesson['activity']}: {lesson['current']} → {task.get('current',0)}/{lesson['target']}"+(' verified' if advanced else ' (no saved progress)'),'success' if advanced else 'warning')
  if not advanced:paused.add((lesson['id'],lesson['current']));excluded.add(lesson['id'])
  progress(dict(results=list(results),abilitiesUpgraded=upgraded,creditsSpent=spent,crystalsSpent=crystals,running=True))
 return profile,dict(results=results,abilitiesUpgraded=upgraded,creditsSpent=spent,crystalsSpent=crystals,running=False,error=error)
