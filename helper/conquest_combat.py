"""Owned-tier Conquest criteria for the existing client-reported battle route.

This does not simulate turns. One eligible cast per admitted owner/ability is
reported, bounded by its native target selection and the actual entered party.
Only saved server feat counters establish progress. No requested feat total is
used to manufacture a cast count, victim lineup, ability or effect tag.
"""
from collections import Counter
from functools import lru_cache
import re,gzip,json
from pathlib import Path
from protocol import decode,first,text,field
import gac_buff_criteria as catalogue
import gac_effect_criteria as graphs
import gac_frozen_abilities as ranks
import conquest_blind as blind
from events import UNITS

# Current native tags are a Conquest-only overlay; owned tier/graph admission
# stays bound to the ability catalogue. Unknown current effects fail closed.
with gzip.open(Path(__file__).with_name('conquest-effect-tags.json.gz'),'rt',encoding='utf8') as stream:CURRENT_TAGS=json.load(stream)
EFFECTS={
 'prepared':('featcounter_prepared_buff',2),"dark master's training":('featcounter_darkmasterstraining_debuff',2),
 'tenacity up':('featcounter_tenacity_buff',2),'accuracy up':('featcounter_accuracy_buff',2),
 'demoralized':('demoralized_debuff',3),'speed down':('featcounter_speed_debuff',3),
 'plague':('featcounter_a_plague',3),'buff immunity':('featcounter_immunity_debuff',3),
 'ability block':('featcounter_stifle_debuff',3),'on the run':('featcounter_ontherun_debuff',3),
 'critical damage up':('featcounter_crit_damage_buff',2),'blind':('featcounter_blind_debuff',3),
 'riposte':('featcounter_riposte_buff',2),'potency up':('featcounter_potency_buff',2),
 'bleed':('featcounter_bleed_debuff',3),'shared fate':('featcounter_sharedfate_debuff',3),
}
VOICE='artifact_boomingvoice_4_cost_legendary'
COOLING='deployablecoolingsystems_tech_overcharged'

def condition(feat):
 description=re.sub(r'\[[^\]]*\]','',feat['description']).strip()
 match=re.fullmatch(r'(?:Gain|Attempt to inflict) (.+?) [\d,]+ times\.?',description,re.I)
 if match and match[1].casefold() in EFFECTS:
  tag,side=EFFECTS[match[1].casefold()]
  return dict(kind='effect-criteria',rules=[],reason=None,tag=tag,side=side)
 if re.match(r'Attempt to call allies to assist with Booming Voice [\d,]+ times',description,re.I):
  return dict(kind='disk-assists',rules=[],reason=None,disk=VOICE)
 if re.match(r'Complete a battle with Deployable Cooling Systems active',description,re.I):
  return dict(kind='consumable-battle',rules=[],reason=None,consumable=COOLING)
 if re.fullmatch(r'Win [\d,]+ battles with at least 1 Light Side and 1 Dark Side character surviving\.?',description,re.I):
  return dict(kind='mixed-survive',rules=[],reason=None)
 return None

def roster(initial):return _roster(first(initial,5,b''))

@lru_cache(maxsize=4)
def _roster(raw_inventory):
 rows=[]
 for raw in decode(raw_inventory).get(1,[]):
  unit=decode(raw);definition=text(unit,2);base=definition.split(':')[0]
  if UNITS.get(base,{}).get('type')!=1:continue
  rows.append(dict(id=text(unit,1),definition=definition,base=base,level=first(unit,9),gear=first(unit,19,1),skills={text(decode(s),1):first(decode(s),2) for s in unit.get(16,[])}))
 return sorted(rows,key=lambda u:(-u['level'],-u['gear'],u['base']))

@lru_cache(maxsize=1)
def skill_index():
 out={}
 for id,skill in catalogue.data()['skill'].items():out.setdefault(skill.get('abilityReference'),[]).append(id)
 return out

@lru_cache(maxsize=4096)
def grants(ability,tier,tag,side):
 result=[]
 for effect,path in graphs.graph(ability,tier):
  tags=CURRENT_TAGS['effects'].get(effect['id'],[])
  if tag not in tags:continue
  if tag==blind.TAG and not blind.safe_grant(effect,path,catalogue.data()):continue
  targets=[t for t in effect.get('target',[]) if t.get('battleSide')==side and t.get('unitSelect') in (1,2,3,4)]
  if targets:result.append(dict(id=effect['id'],type=effect['type'],tags=tags,targets=targets,sourcePath=path))
 return tuple(result)

@lru_cache(maxsize=4096)
def _providers(definition_id,gear,skills,tag,side):
 data=catalogue.data();out=[];unit=dict(definition=definition_id,gear=gear,skills=dict(skills));base=definition_id.split(':')[0]
 definition=data['unit'].get(unit['definition'],{})
 for ref in definition.get('abilityReferences',[]):
  if ref.get('kind') not in ('basic','special','unique','leader'):continue
  ability=ref['id'];owners=[id for id in skill_index().get(ability,[]) if id in unit['skills'] or ref.get('requiredSkillTier',-1)==-1]
  if len(owners)!=1:continue
  provider=dict(unit=base,ability=ability,skill=owners[0],kind=ref['kind'])
  admitted=ranks.admitted(provider,unit)
  if not admitted:continue
  effects=grants(ability,admitted['abilityCatalogueTier'],tag,side)
  if effects:out.append(dict(provider,nativeTier=admitted['nativeRecordedSkillTier'],abilityCatalogueTier=admitted['abilityCatalogueTier'],effects=effects,tag=tag,side=side))
 return out

def providers(initial,strategy):
 if strategy.get('kind')!='effect-criteria':return []
 return [dict(p,owner=u['id']) for u in roster(initial) for p in _providers(u['definition'],u['gear'],tuple(sorted(u['skills'].items())),strategy['tag'],strategy['side'])]

def rule_options(initial,strategy,*,victims=None):
 if strategy['kind']=='effect-criteria':
  seen=set()
  for p in providers(initial,strategy):
   if blind.applies(strategy) and not blind.matches(p,victims):continue
   key=(p['unit'],p['kind']=='leader')
   if key in seen:continue
   seen.add(key);yield [dict(mandatoryRosterUnit=[dict(id=p['unit'],slot=0 if key[1] else -1)])]
 elif strategy['kind']=='mixed-survive':
  owned=roster(initial);light=[u for u in owned if 'alignment_light' in UNITS[u['base']]['categories']];dark=[u for u in owned if 'alignment_dark' in UNITS[u['base']]['categories']]
  for a in light:
   for b in dark:yield [dict(mandatoryRosterUnit=[dict(id=a['base'],slot=-1),dict(id=b['base'],slot=-1)])]
 else:yield strategy.get('rules',[])

def enemies(packet):
 data=decode(packet);definitions={text(decode(r),1):decode(r) for r in data.get(11,[])};out=[]
 for wave_index,raw in enumerate(data.get(4,[])):
  encounter=decode(raw);seen=set()
  for raw in decode(first(encounter,1,b'')).get(1,[]):
   cell=decode(raw);definition=text(cell,2);identity=text(cell,1) or str(first(cell,3,-1))
   if not definition or identity in seen:return []
   seen.add(identity);meta=definitions.get(definition,{});base=text(meta,26) or definition.split(':')[0]
   tags=[v.decode('utf8') for v in meta.get(34,[])] or UNITS.get(base,{}).get('categories',[])
   out.append(dict(base=base,categories=list(tags),wave=wave_index))
 return out if 0<len(out)<=256 else []

def target_matches(target,candidate,owner):
 if target.get('excludeSelf') and candidate.get('id')==owner:return False
 category=target.get('category') or {};tags=set(candidate.get('categories',[]))
 if category.get('categoryId') or category.get('exclude'):return False
 for row in category.get('category',[]):
  if (row['categoryId'] in tags)==bool(row.get('exclude')):return False
 return True

def reported_survivors(initial,squad):
 """Exact owned party for the existing declared three-star outcome, not a simulation.

 BattleState.player_state6/player_squad_state7 are independent of criteria
 statistics. Omitting them cannot establish a named surviving unit.
 """
 owned={u['id']:u for u in roster(initial)};cells=[decode(raw) for raw in decode(squad).get(1,[])]
 if not 1<=len(cells)<=5:raise ValueError('Conquest survivor report requires 1–5 owned characters')
 rows=[];seen=set();slots=set()
 for cell in cells:
  identity=text(cell,1);base=text(cell,2).split(':')[0];unit=owned.get(identity);slot=first(cell,3)
  if not unit or unit['base']!=base or identity in seen or slot in slots or not 0<=slot<5:raise ValueError('Conquest survivor report differs from the exact owned squad')
  seen.add(identity);slots.add(slot)
  # These percentages declare the requested route's surviving party. Exact
  # damage/HP/turn statistics are not inferred from entry data or fabricated.
  rows.append(field(1,identity)+field(5,'100')+field(9,'100')+field(10,'0')+field(12,0)+field(15,1))
 return tuple(rows)


def criteria(initial,squad,feats,node,battle_data):
 cells=[decode(r) for r in decode(squad).get(1,[])];owned={u['id']:u for u in roster(initial)}
 party=[]
 for c in cells:
  unit=owned.get(text(c,1));base=text(c,2).split(':')[0]
  if not unit or unit['base']!=base:raise ValueError('Conquest criteria require the exact owned attacking party')
  party.append(dict(unit,categories=UNITS[base]['categories'],slot=first(c,3)))
 if not 1<=len(party)<=5:raise ValueError('Conquest criteria require 1–5 owned characters')
 victims=enemies(battle_data);effects=Counter();abilities=Counter();deaths=Counter();proof=[];casts=set()
 for feat in feats:
  strategy=condition(feat)
  if not strategy or strategy['kind']!='effect-criteria':continue
  p=None;counts={}
  for candidate in providers(initial,strategy):
   if not any(u['id']==candidate['owner'] and (candidate['kind']!='leader' or u['slot']==0) for u in party):continue
   candidate_counts={}
   for grant in candidate['effects']:
    for target in grant['targets']:
     pool=party if strategy['side']==2 else victims
     if target.get('unitSelect')==4:pool=[u for u in pool if u.get('id')==candidate['owner']]
     eligible=[u for u in pool if target_matches(target,u,candidate['owner'])]
     count=len(eligible) if target.get('unitSelect')==1 else min(1,len(eligible))
     if count:
      for tag in grant['tags']:candidate_counts[tag]=max(candidate_counts.get(tag,0),count)
   if candidate_counts:p=candidate;counts=candidate_counts;break
  if not counts:continue
  cast=(p['owner'],p['ability'])
  # One reported cast may serve several compatible feat predicates. Reuse its
  # tag counts instead of reporting that cast once per selected feat.
  for tag,count in counts.items():effects[(cast,tag)]=max(effects[(cast,tag)],count)
  if cast not in casts:
   for tag in catalogue.data()['ability'][p['ability']].get('descriptiveTag',[]):
    if not tag.get('exclude'):abilities[tag['tag']]+=1
   casts.add(cast)
  proof.append(dict(feat=feat['id'],unit=p['unit'],ability=p['ability'],nativeTier=p['nativeTier'],abilityCatalogueTier=p['abilityCatalogueTier'],effects=[g['id'] for g in p['effects']],criteria=counts,sourceVersion=catalogue.data()['version'],effectTagVersion=CURRENT_TAGS['version'],qualification='Bounded eligible client-reported cast; not simulated combat'))
 # This is the current route's declared victory over the actual entered cells,
 # not an inferred enemy composition from names/previews or a requested total.
 if node.get('style')==2 and any('golden Challenge Path' in f['description'] for f in feats):
  for victim in victims:
   for tag in set(victim['categories'])|{'all'}:deaths[tag]+=1
  marker='challenge_path_modifier_defeat_featcounter_marker'
  # The current golden-path modifier emits this effect once per enemy death;
  # generic victim deaths alone do not advance its dedicated feat counter.
  if victims and marker in CURRENT_TAGS['effects'].get(marker,[]):
   effects[(('golden-path',marker),marker)]=len(victims)
   proof.append(dict(kind='challenge-path',enteredEnemies=len(victims),criteria={marker:len(victims)},effectTagVersion=CURRENT_TAGS['version'],qualification='Client-reported golden-path death marker bounded by native entered enemy cells'))
 if any((condition(f) or {}).get('kind')=='disk-assists' for f in feats):
  status=decode(first(initial,71,b''))
  if any(text(decode(r),2)==VOICE for r in status.get(9,[])) and len(party)>1:
   n=len(party)-1
   for tag in ('artifact_effect_boomingvoice_feat_marker','boomingvoice_feat_handler'):effects[(('equipped-disk',VOICE),tag)]=n
   proof.append(dict(kind='disk-assists',disk=VOICE,criteria=n,qualification='Client-reported leader cast with equipped native Booming Voice; bounded by other party members'))
 total_effects=Counter()
 for (cast,tag),n in effects.items():total_effects[tag]+=n
 categories=Counter(tag for u in party for tag in set(u['categories']))
 encode=lambda tag,values:b''.join(field(tag,field(1,k)+field(2,v)) for k,v in sorted(values.items()) if v>0)
 result=encode(3,total_effects)+encode(5,abilities)+encode(6,categories)+encode(8,deaths)+field(9,len(party))+field(10,5)
 return result,proof
