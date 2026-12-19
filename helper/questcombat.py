from protocol import account_snapshot,finish_snapshot
"""Read-only objective planning. Combat reports require actual observed gameplay."""
import gzip,json,re
from pathlib import Path
from protocol import decode,first,text,field,RpcError
from objectives import overview
from events import event_squad,entry_limit
from campaigns import ENTRY
from activities import MISSIONS,mission_key,ENERGY_IDS
from farming import energy
from battles import win_payload
from rewards import RewardTotals
from operation_log import emit
from quest_requirements import collected
with gzip.open(Path(__file__).with_name('quest-combat-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
NAMES={m['name'].lower():base for base,m in DATA['units'].items()}

GROUPS={'rogue one unit':('affiliation_rogue_one',),'rebel admiral':('affiliation_rebeladmiral',),'imperial droid':('affiliation_empire','species_droid'),'rebel fighters':('affiliation_rebelfighter',),'mercenaries':('profession_mercenary',),'kx-series droid':('affiliation_KX_droid',),'xx-series droid':('affiliation_KX_droid',)}
def group_unit(label,owned):
 label=label.lower().strip().rstrip('.');label=re.sub(r'^(?:any |a |an )','',label)
 tags=GROUPS.get(label)
 if label.startswith('rebel trooper'):
  candidates=[b for b in owned if any(x in b for x in ['CASSIAN','BISTAN','CINTA','DROGAN','PAO','VEL','HOTHREBEL','SCARIF'])]
  return next(iter(sorted(candidates)),None),None
 if not tags:return None,None
 def matches(base):
  categories=DATA['units'].get(base,{}).get('categories',[])
  return any(t in categories for t in tags) if label in ('kx-series droid','xx-series droid') else all(t in categories for t in tags)
 return next((b for b in sorted(owned) if matches(b)),None),tags[0] if len(tags)==1 else None

def candidates(initial,profile):
 rows=[]
 for q in overview(initial,profile['serverTime']):
  if q['claimed'] or q['ready']:continue
  tasks=[t for t in q.get('tasks',[]) if t.get('id') and t.get('target',0)>0]
  if tasks:
   rows.extend(dict(q,id=t['id'],parentId=q['id'],description=t['description'],current=t['current'],target=t['target']) for t in tasks if not t['claimed'])
  else:rows.append(q)
 return rows

def conditions(initial,profile):
 owned={u['definition'] for u in profile.get('roster',[])};rows=[]
 for q in candidates(initial,profile):
  if q['claimed'] or q['ready'] or q['target']<=q['current'] or q['target']<=0:continue
  desc=re.sub(r'\[[^\]]*\]','',q['description']).strip();kind=None;base=None;tag=None;reason=None;group_category=None
  match=re.fullmatch(r'Win (?:a battle|\d+ battles) with (.+?) (?:on|in) (?:your )?squad(?: \(.*\))?\.?',desc,re.I)
  ability=re.fullmatch(r'Use (.+?) \d+ times\.?',desc,re.I)
  damage=re.fullmatch(r'Deal [\d,]+ damage with (.+)\.?',desc,re.I)
  kills=re.fullmatch(r'Defeat \d+ enemies with (.+)\.?',desc,re.I)
  effect=re.fullmatch(r'(?:Attempt to inflict|Inflict) (Healing Immunity|Armor Shred|Target Lock) \d+ times\.?',desc,re.I)
  if match:
   kind='squad-win';base=NAMES.get(match[1].lower().rstrip('.'))
   if not base:base,group_category=group_unit(match[1],owned)
  elif ability:
   matches=DATA['abilities'].get(ability[1].lower(),[]);choice=next((a for a in matches if a['unit'] in owned and a['tags']),None)
   if choice:kind='ability-use';base=choice['unit'];tag=choice['ability'] if choice['ability'] in choice['tags'] else choice['tags'][0]
   else:kind='ability-use';reason='Required ability or its owner is not available'
  elif damage:kind='damage';base=NAMES.get(damage[1].lower().rstrip('.'))
  elif kills:
   kind='kills';base=NAMES.get(kills[1].lower().rstrip('.'))
   if not base:base,group_category=group_unit(kills[1],owned)
  elif re.fullmatch(r'Gain Offense Up \d+ times\.?',desc,re.I):kind='effect-gain';reason='Requires observed Offense Up gains in real combat; no combat telemetry is connected'
  elif re.fullmatch(r'Complete \d+ Marquee battles\.?',desc,re.I):kind='marquee';reason='Only repeat eligible cleared tiers while refreshed quest progress or consumed attempts advance; completed non-repeatable tiers do not qualify'
  elif re.fullmatch(r'Complete Tier \d+ of .+ Marquee Event\.?',desc,re.I):kind='marquee-tier';reason='Requires the named event to be active and its exact tier eligible; uncleared tiers require real combat'
  elif re.fullmatch(r'Slice a Rarity 5 Tier D mod to Tier C\.?',desc,re.I):kind='mod-slice';reason='Requires deliberate slicing of a five-dot Tier D mod with materials in the official game; no slicing is authorized or automated'
  elif effect:
   kind='effect-attempt';tag={'healing immunity':'health_recovery_immunity','armor shred':'armorshred_effect','target lock':'target_lock' }[effect[1].lower()]
   choice=next((a for a in DATA.get('effectAbilities',[]) if a['unit'] in owned and a.get('effect')==tag),None)
   if choice:base=choice['unit']
   else:reason='No unlocked character with verified '+effect[1]+' ability metadata'
  else:continue
  missing=[r for r in q['shardRequirements'] if collected(initial,r['base'])<r['quantity']]
  if missing:reason='; '.join(f"Requires {r['quantity']} {DATA['units'].get(r['base'],{}).get('name',r['base'])} shards; {collected(initial,r['base'])} collected" for r in missing)
  if kind not in ('marquee','marquee-tier','mod-slice','effect-gain') and (not base or base not in owned):reason=reason or 'Required character is not unlocked or this category objective is not supported'
  category=next((c for c in DATA['units'].get(base,{}).get('categories',[]) if c.startswith('selftag_')),None)
  if group_category:category=group_category
  if base and not category:reason='Required unit category metadata is unavailable'
  eligible=not reason
  reason=reason or 'Requires real combat and observed results; automatic outcome or effect reports are disabled'
  execution='server-sim-eligibility-check' if kind in ('marquee','marquee-tier') else 'manual-mod-slicing' if kind=='mod-slice' else 'official-game-combat'
  rows.append(dict(executionMode=execution,serverCounterVerification=True,combatSimulationSupported=False,eligible=eligible,id=q['id'],parentId=q.get('parentId',q['id']),description=desc,kind=kind,base=base,tag=tag,category=category,remaining=q['target']-q['current'],current=q['current'],target=q['target'],available=False,reason=reason))
 return rows

def shared_targets(condition,rows):
 """Prefer different compatible units so one battle can advance several squad quests."""
 selected=[condition];bases={condition['base']}
 alignment={c for c in DATA['units'].get(condition['base'],{}).get('categories',[]) if c in ('alignment_light','alignment_dark')}
 for row in rows:
  if len(bases)>=5:break
  if not row['available'] or row['kind']!='squad-win' or row['base'] in bases:continue
  tags=set(DATA['units'].get(row['base'],{}).get('categories',[]))
  if not alignment or not alignment&tags:continue
  selected.append(row);bases.add(row['base'])
 return selected

def battle_plan(session,profile,condition,companions=(),allow_energy_shortage=False):
 options=[]
 for raw in session._initial.get(62,[]):
  state=decode(raw);identifier=first(state,1,b'');key=mission_key(decode(identifier));m=MISSIONS.get(key)
  if first(state,2)!=7 or key not in ENTRY or not m or m['campaign'] not in ('C01L','C01D','C01H') or m['conditionalCost'] or m['cap'] or m['cooldown'] or len(m['cost'])!=1:continue
  entry=ENTRY[key]
  if entry['supplied'] or entry['combat']!=1:continue
  c=m['cost'][0];kind=ENERGY_IDS.get(c.get('id'));cost=c.get('minQuantity',0)
  if c.get('type')!=8 or not kind or cost<=0 or cost!=c.get('maxQuantity') or (not allow_energy_shortage and energy(profile,kind)<cost):continue
  bases=list(dict.fromkeys([condition['base']]+[r['base'] for r in companions]))[:5]
  rules=list(entry['requirements'])+[dict(mandatoryRosterUnit=[dict(id=base,slot=slot) for slot,base in enumerate(bases)])]
  if m['campaign'] in ('C01L','C01D'):rules.append(dict(categoryId=['alignment_light' if m['campaign']=='C01L' else 'alignment_dark'],matchType=2))
  options.append(dict(identifier=identifier,rules=rules,cost=cost,id=key,squadType=2 if m['campaign']=='C01L' else 3 if m['campaign']=='C01D' else 1))
 for option in sorted(options,key=lambda o:(o['cost'],o['id'])):
  squad=event_squad(session._initial,dict(requirements=option['rules'],combat=1),option['squadType'])
  if squad:return dict(option,squad=squad)
 return None

def stats(condition,squad=None):
 raise ValueError('Combat statistics require observed gameplay; synthetic counts are disabled.')

def run(session,payload,progress,enrich_result=True):
 if set(payload)-{'maxBattles','questId'}:raise ValueError('Unknown quest battle option')
 quest_id=payload.get('questId')
 if quest_id is not None and (not isinstance(quest_id,str) or not 1<=len(quest_id)<=300):raise ValueError('Choose a valid quest')
 maximum=payload.get('maxBattles',20)
 if type(maximum)!=int or not 1<=maximum<=100:raise ValueError('Choose 1-100 objective battles')
 profile=account_snapshot(session)
 rows=conditions(session._initial,profile)
 chosen=[r for r in rows if quest_id is None or r['id']==quest_id]
 results=[dict(activity=r['description'],status='blocked',reason=r.get('reason','Requires real combat; no automatic outcome is submitted'),current=r['current'],target=r['target']) for r in chosen]
 return (finish_snapshot(session,profile) if enrich_result else profile),dict(results=results,conditions=rows,running=False,error=None,requiresGameplay=True)
