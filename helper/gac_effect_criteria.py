"""Source-bound GAC effect providers for remaining counter objectives.

This selects a possible native cast from the frozen roster. Counts remain the
authorized client-reported policy; this does not execute or simulate turns.
"""
import gac_buff_criteria as catalogue,gac_frozen_abilities as frozen
from functools import lru_cache

@lru_cache(maxsize=2048)
def graph(ability_id,index):
 data=catalogue.data();ability=data['ability'][ability_id];root=ability if index==0 else ability['tier'][index-1]
 def references(row):
  explicit=[r['id'] if isinstance(r,dict) else r for key in ('effectReference','effectDefinition','summonEffect','infiniteCycleEffect') for r in row.get(key,[])]
  return explicit+[p for p in row.get('param',[]) if isinstance(p,str) and p in data['effect']]
 queue=[(identity,[ability_id,identity]) for identity in references(root)];seen=set();result=[]
 while queue:
  identity,path=queue.pop(0)
  if identity in seen:continue
  seen.add(identity)
  if identity not in data['effect'] or len(seen)>512:return ()
  effect=data['effect'][identity];result.append((effect,path))
  queue.extend((child,path+[child]) for child in references(effect) if child not in seen)
 return tuple(result)

FAMILIES={
 'countable_debuff':dict(side=3,types={3,6,8,9}),
 'paralysis_debuff':dict(side=3,types={3}),
 'daze_debuff':dict(side=3,types={6}),
 'dispel_ally':dict(side=2,types={5}),
 'bonus_move':dict(side=2,types={7}),
 'revive':dict(side=2,types={13},healthState=3),
 'delay':dict(side=3,types={2}),
}

def proof(provider,unit,wanted,categories):
 spec=FAMILIES.get(wanted);admitted=frozen.admitted(provider,unit)
 if not spec or not admitted:return None
 data=catalogue.data();ability=data['ability'][provider['ability']];index=admitted['abilityCatalogueTier']
 grants=[]
 for effect,path in graph(provider['ability'],index):
  tags={t['tag'] for t in effect.get('descriptiveTag',[]) if not t.get('exclude')}
  if wanted not in tags or effect.get('type') not in spec['types']:continue
  if wanted=='delay' and ('SPEED_FILL' not in effect.get('param',[])
      or not (effect.get('multiplierAmountDecimal',0)<0 or int(effect.get('additiveAmountDecimal',0))<0)):continue
  eligible=[]
  for target in effect.get('target',[]):
   if target.get('battleSide')!=spec['side'] or target.get('unitSelect') not in (1,2,3,4):continue
   if 'healthState' in spec and target.get('healthState')!=spec['healthState']:continue
   if any(target.get(k) for k in ('unitClass','forceAlignment','statValue','requiredActiveEffectTagCriteria','requiredCategory')):continue
   category=target.get('category')
   if category:
    rows=category.get('category',[])
    if spec['side']!=2 or target.get('excludeSelf') or category.get('exclude') or category.get('categoryId') or not rows or any(r.get('exclude') or r.get('categoryId') not in categories for r in rows):continue
   # Required positive statuses cannot be assumed. Exclusions describe the
   # permitted client-reported cast context and remain visible in evidence.
   if any(not t.get('exclude') for t in target.get('activeEffectTagCriteria',[])):continue
   eligible.append(target)
  if eligible:grants.append(dict(id=effect['id'],type=effect['type'],tags=sorted(tags),targets=eligible,sourcePath=path,conditions=[dict(id=identity,params=data['effect'][identity].get('param',[]),triggers=data['effect'][identity].get('triggerCondition',[])) for identity in path[1:] if data['effect'][identity].get('param') or data['effect'][identity].get('triggerCondition')]))
 if not grants:return None
 tags=set.intersection(*(set(g['tags']) for g in grants))
 if wanted not in tags:return None
 return dict(unit=provider['unit'],ability=provider['ability'],skill=provider['skill'],nativeTier=admitted['nativeRecordedSkillTier'],abilityCatalogueTier=index,tierSource=admitted['abilityTierSource'],tags=sorted(tags),effects=[g['id'] for g in grants],effectEvidence=grants,sourceVersion=data['version'],criteriaRevision='native-direct-effect-tags-v1',qualification='Client-reported permitted cast context; no simulated execution or saved counter claim')

def choose(pool,selected,wanted,abilities,units):
 owners={}
 for rows in abilities.values():
  for row in rows:
   if row.get('skill'):owners.setdefault((row['unit'],row['ability']),set()).add(row['skill'])
 ordered=sorted(pool,key=lambda u:(u not in selected,-u.get('level',0),-u.get('gear',0),u['id']))
 for unit in ordered:
  definition=catalogue.data()['unit'].get(unit['definition'],{})
  for reference in definition.get('abilityReferences',[]):
   skills=owners.get((unit['base'],reference['id']),set())
   if reference.get('kind') not in ('basic','special') or len(skills)!=1:continue
   provider=dict(unit=unit['base'],ability=reference['id'],kind=reference['kind'],skill=next(iter(skills)))
   result=proof(provider,unit,wanted,units.get(unit['base'],{}).get('categories',[]))
   if result and wanted=='revive':
    # A living caster cannot be its own defeated ally. Keep a distinct
    # eligible target in the actual frozen attacking party, including any
    # native faction restriction on the revive grant.
    ally=next((other for other in ordered if other['id']!=unit['id'] and any(
     all(row.get('categoryId') in units.get(other['base'],{}).get('categories',[])
         for row in (target.get('category') or {}).get('category',[]))
     for grant in result['effectEvidence'] for target in grant['targets'])),None)
    if ally is None:continue
    result=dict(result,reviveTargetUnit=ally['base'])
   if result:return unit,result
 return None,None
