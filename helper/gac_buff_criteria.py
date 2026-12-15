"""Exact locked-tier native buff tags; no invented feat aliases or combat.

Only directly referenced, positively friendly/self grants with an eligible
owner are admitted here. Context-dependent graphs remain on their older route;
this does not assert an ability was executed or that server counters advanced.
"""
import gzip,json
from pathlib import Path
from functools import lru_cache

@lru_cache(maxsize=1)
def data():
 with gzip.open(Path(__file__).with_name('ability-catalogue.json.gz'),'rt',encoding='utf8') as stream:return json.load(stream)

def locked_tier(provider,unit):
 tier=unit.get('skills',{}).get(provider.get('skill'))
 skill=data()['skill'].get(provider.get('skill'),{})
 return type(tier) is int and 0<=tier<=len(skill.get('tier',[])) and skill.get('abilityReference')==provider.get('ability')

def _owner_target(target,owner_categories):
 if target.get('battleSide')!=2 or target.get('unitSelect') not in (1,4) or target.get('excludeSelf') or target.get('excludeSelectedTarget'):return False
 if any(target.get(k) for k in ('unitClass','forceAlignment','statValue','activeEffectTagCriteria','requiredActiveEffectTagCriteria','requiredCategory')):return False
 category=target.get('category')
 if not category:return True
 if category.get('exclude') or category.get('categoryId'):return False
 rows=category.get('category',[])
 return bool(rows) and all(not r.get('exclude') and r.get('categoryId') in owner_categories for r in rows)

def proof(provider,unit,wanted,owner_categories):
 if not locked_tier(provider,unit):return None
 tier=unit['skills'][provider['skill']];ability=data()['ability'].get(provider['ability'],{})
 if tier>len(ability.get('tier',[])):return None
 row=ability if tier==0 else ability.get('tier',[])[tier-1]
 effects=[];tags=set()
 for reference in row.get('effectReference',[]):
  effect=data()['effect'].get(reference.get('id'),{});actual={r['tag'] for r in effect.get('descriptiveTag',[]) if not r.get('exclude')}
  if wanted not in actual or 'buff' not in actual:continue
  params=set(effect.get('param',[]))
  if reference.get('contextIndex') or effect.get('contextIndex') or params&{'CONTEXTUAL_EXECUTE','CONTEXTUAL_SKIP','CONTEXTUAL_FILTER','FORCE_DEBUFF'}:continue
  if effect.get('type') not in (8,9,18) or not any(_owner_target(t,owner_categories) for t in effect.get('target',[])):continue
  effects.append(effect['id']);tags.update(actual)
 if not effects:return None
 return dict(unit=provider['unit'],ability=provider['ability'],skill=provider['skill'],nativeTier=tier,tags=sorted(tags),effects=effects,qualifiedFriendlyTargetsAtLeast=1,sourceVersion=data()['version'],criteriaRevision='native-full-effect-tags-v1')
