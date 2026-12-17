from protocol import account_snapshot,finish_snapshot
"""Objective-specific squad planning and quest-counter reconciliation."""
import gzip,json,re
from pathlib import Path
from protocol import Session as ProtocolSession,decode,first,text,field,RpcError
from objectives import overview
from events import event_squad,squad_shortfalls,entry_limit,legacy_entry,UNITS as ROSTER_UNITS
from campaigns import ENTRY
from activities import MISSIONS,mission_key,ENERGY_IDS,ERAS
from farming import energy,balance
from rewards import RewardTotals
from battles import win_payload
from operation_log import emit
import energy_refills
from quest_requirements import collected

QUEST_CRITERIA_REVISION=8 # Additional native effect-owner paths and ability-name punctuation.

TURN_SIM_KINDS={'enemy-defeat','enemy-and-squad','squad-win','squad-minimum','squad-shape','full-squad','ability-use','effect-attempt','buff-gain','damage','kills','critical-hits','critical-streak','out-of-turn','evasion','turn-meter-removal','multi-kill-turn','special-ability-limit'}

def _install_battle_start_capture(session_class=None):
 """Capture BattleStart on existing sessions as well as fresh helper starts."""
 cls=session_class or ProtocolSession
 if getattr(cls,'_quest_battle_capture_installed',False):return
 original=cls.rpc
 def capture(self,service,method,payload=b''):
  result=original(self,service,method,payload)
  if service=='BattleRpc' and method=='BattleStart':self._last_battle_start_data=first(result,1,b'')
  return result
 cls.rpc=capture
 cls._quest_battle_capture_installed=True

_install_battle_start_capture()
with gzip.open(Path(__file__).with_name('quest-combat-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
with gzip.open(Path(__file__).with_name('questcombat-effect-abilities.json.gz'),'rt',encoding='utf8') as f:EFFECT_ABILITIES=json.load(f)
with open(Path(__file__).with_name('quest-enemy-guides.json'),'r',encoding='utf8') as f:ENEMY_GUIDES=json.load(f)
with gzip.open(Path(__file__).with_name('quest-enemy-preview-routes.json.gz'),'rt',encoding='utf8') as f:ENEMY_PREVIEWS=json.load(f)
ENEMY_GUIDE_ROUTES=ENEMY_GUIDES.get('routes',{})
NAMES={m['name'].lower():base for base,m in DATA['units'].items()}
ABILITY_NAME_KEYS={}
for _name in DATA['abilities']:ABILITY_NAME_KEYS.setdefault(re.sub(r'[\W_]+','',_name.casefold()),[]).append(_name)
ANY_ABILITY_TAGS={tag for rows in DATA['abilities'].values() for ability in rows for tag in ability.get('tags',[]) if tag.startswith('any_active_ability_')}

def named_abilities(label):
 """Match native names with punctuation-only localization differences."""
 exact=DATA['abilities'].get(label.lower())
 if exact:return exact
 key=re.sub(r'[\W_]+','',label.casefold())
 return [row for name in ABILITY_NAME_KEYS.get(key,[]) for row in DATA['abilities'].get(name,[])]

def resolve_unit(label):
 """Resolve abbreviated quest display names to one native unit definition."""
 key=label.lower().strip().rstrip('.')
 if key in NAMES:return NAMES[key]
 normalized=re.sub(r'[^a-z0-9]','',key)
 matches=[]
 for base,meta in DATA['units'].items():
  name=re.sub(r'[^a-z0-9]','',meta.get('name','').lower())
  if name.endswith(normalized) or normalized.endswith(name):matches.append(base)
 return matches[0] if len(matches)==1 else None

# Native feat-counter tags are extracted from the game's shipped ability/effect graph.
OBJECTIVE_EFFECTS={
 'outmaneuver':('featcounter_outmaneuver_buff',('HONDO',)),
 'demoralized':('demoralized_debuff',('MOFFGIDEONS1',)),
 'resilient defense':('resilient_defense_buff_part1',('MACEWINDU','SAVAGEOPRESS')),
 'thermal detonators':('featcounter_bomb_debuff',('ZAMWESELL','GREEDO','DENGAR')),
 'offense up':('featcounter_attack_buff',('ANAKINKNIGHT',)),
 # Native descriptive-tag names differ from several player-facing quest labels.
 'buff immunity':('featcounter_immunity_debuff',()),
 'critical avoidance up':('featcounter_attack_crit_avoidance_buff',()),
 'critical chance down':('featcounter_attack_crit_debuff',()),
 'critical chance up':('featcounter_attack_crit_buff',()),
 'critical damage down':('featcounter_crit_damage_debuff',()),
 'critical damage up':('featcounter_crit_damage_buff',()),
 'damage immunity':('featcounter_invincibility',()),
 'damage over time':('featcounter_dot_debuff',()),
 'defense penetration up':('featcounter_armor_penetration_buff',()),
 'defense up':('featcounter_armor_buff',()),
 'doubt on enemies':('featcounter_doubt_debuff',()),
 'evasion up':('featcounter_dodge_buff',()),
 'offense down':('featcounter_attack_debuff',()),
 'or gain blight':('featcounter_blight_debuff',()),
 'plague':('featcounter_a_plague',()),
 # Protection Up is represented by the game's shield buff counter rather than
 # a featcounter_protection_up_buff tag.
 'protection up':('featcounter_shield_buff',()),
 'heal over time':('featcounter_heal_over_time',()),
 'potency up':('featcounter_potency_buff',()),
 'retribution':('featcounter_retribution',()),
 'taunt':('featcounter_taunt_buff',()),
 # The client labels this effect Ability Block while its native effect and
 # feat counter use the stifle_debuff tag.
 'ability block':('featcounter_stifle_debuff',()),
 'defense down':('featcounter_armor_debuff',()),
 # These labels are player-facing names for counters whose native tags use a
 # different effect family or a legacy name.  Keep the aliases explicit so a
 # quest is only opened when the shipped native counter and an eligible
 # ability-owner are both present.
 'accuracy down':('featcounter_accuracy_debuff',()),
 'accuracy up':('featcounter_accuracy_buff',()),
 'blind':('featcounter_blind_debuff',()),
 'breach':('featcounter_breach_debuff',()),
 'burning':('featcounter_burning_debuff',()),
 'daze':('featcounter_daze_debuff',()),
 'deathmark':('featcounter_deathmark_debuff',()),
 'disarm':('featcounter_disarm_debuff',()),
 'evasion down':('featcounter_dodge_debuff',()),
 'fracture':('featcounter_fracture_debuff',()),
 'marked':('featcounter_marked_debuff',()),
 'off balance':('featcounter_off_balance',()),
 'on the run':('featcounter_ontherun_debuff',()),
 'potency down':('featcounter_potency_debuff',()),
 'purge':('featcounter_purge',()),
 'shock':('featcounter_shock_debuff',()),
 'speed down':('featcounter_speed_debuff',()),
 'stagger':('featcounter_stagger',()),
 'stun':('featcounter_paralysis_debuff',()),
 'target lock':('featcounter_target_lock',()),
 'tenacity down':('featcounter_tenacity_debuff',()),
 'torture':('featcounter_torture_debuff',()),
 'undermine':('featcounter_undermine_debuff',()),
 'vulnerable':('featcounter_vulnerable_debuff',()),
}

def owned_ability_owner(choices,owned,active_era=(),preferred=()):
 # Standard campaigns cannot use the current Era roster. Prefer an owned
 # ordinary actor before falling back to an Era-only ability owner.
 available=[row for row in choices if row['unit'] in owned and ROSTER_UNITS.get(row['unit'],{}).get('type')!=2]
 ordinary=[row for row in available if row['unit'] not in active_era]
 available=ordinary or available
 return next((row for base in preferred for row in available if row['unit']==base),None) or next(iter(available),None)

def effect_counter(label):
 label=label.lower().strip();override=OBJECTIVE_EFFECTS.get(label)
 if override:return override
 normalized=re.sub(r'[^a-z0-9]','',label)
 for tag in EFFECT_ABILITIES:
  suffix=tag.removeprefix('featcounter_');forms={re.sub(r'[^a-z0-9]','',suffix)}
  for ending in ('_debuff','_buff','_effect'):
   if suffix.endswith(ending):forms.add(re.sub(r'[^a-z0-9]','',suffix[:-len(ending)]))
  if normalized in forms:return tag,()
  if label.endswith(' down') and re.sub(r'[^a-z0-9]','',label[:-5]+'debuff') in forms:return tag,()
  if label.endswith(' up') and re.sub(r'[^a-z0-9]','',label[:-3]+'buff') in forms:return tag,()
 return None,None

GROUPS={'rogue one unit':('affiliation_rogue_one',),'rebel admiral':('affiliation_rebeladmiral',),'imperial droid':('affiliation_empire','species_droid'),'rebel fighters':('affiliation_rebelfighter',),'mercenaries':('profession_mercenary',),'kx-series droid':('selftag_k2so','selftag_kxsecuritydroid'),'xx-series droid':('selftag_k2so','selftag_kxsecuritydroid'),'light side droid':('alignment_light','species_droid')}
ENEMY_GROUPS={'imperialstormtrooper':'quest_stormtrooper','stormtrooper':'selftag_stormtrooper'}
UNIT_VERSION_BASES={
 'the mandalorian':('THEMANDALORIAN','THEMANDALORIANBESKARARMOR','GLMANDOGROGU'),
 'leia organa':('BOUSHH','GLLEIA','HOTHLEIA','LEIAJEDITRAINING','PRINCESSLEIA'),
 'boba fett':('BOBAFETT','BOBAFETTSCION'),
 'embo':('EMBO','EMBOANDKEIBU'),
}
UNIT_VERSION_CATEGORIES={'luke skywalker':'affiliation_lukes','obi-wan kenobi':'affiliation_kenobis','zeb':'teamup_zebs'}
for _name,_category in UNIT_VERSION_CATEGORIES.items():
 UNIT_VERSION_BASES[_name]=tuple(base for base,meta in DATA['units'].items() if _category in meta.get('categories',[]) and ROSTER_UNITS.get(base,{}).get('type')!=2)

ENEMY_ALIGNMENTS={'dark side enemies':'alignment_dark','light side enemies':'alignment_light'}
GROUP_PREFIXES=('affiliation_','profession_','species_','role_','quest_','unaligned_force_user')

def campaign_enemy_group(label):
 """Resolve campaign enemy labels without changing PvP/GAC category aliases."""
 wanted=normalized_group(label)
 aliases={
  'imperialstormtrooper':'quest_stormtrooper',
  'stormtrooper':'selftag_stormtrooper',
  'b1battledroid':'selftag_b1battledroid_shared',
 }
 base=NAMES.get(label.lower().strip().rstrip('.'))
 if not base:
  matches=[base for base,meta in DATA['units'].items() if normalized_group(meta.get('name',''))==wanted]
  if len(matches)==1:base=matches[0]
 named=next((tag for tag in DATA['units'].get(base,{}).get('categories',[]) if tag.startswith('selftag_')),None)
 return aliases.get(wanted) or catalogue_group(label) or named

def enemy_category_matches(categories,wanted):
 """Match a quest category to categories on a server-returned enemy unit."""
 if not wanted:return False
 if isinstance(wanted,(tuple,list)):return any(enemy_category_matches(categories,tag) for tag in wanted)
 values=set(categories or ())
 if wanted in values:return True
 equivalent={
  'selftag_b1battledroid_shared':{'selftag_b1battledroidv2'},
 }
 return bool(values & equivalent.get(wanted,set()))

def captured_enemy_routes(profile,wanted):
 """Keep every matching captured route, ordered by enemy yield per energy."""
 catalogue=profile.get('_campaignEnemyCatalogue') or {}
 candidates=[(key,row) for key,row in catalogue.items() if enemy_category_matches(row.get('categories'),wanted)]
 def rank(item):
  key,row=item;count=matching_enemy_count(row,wanted)
  costs=MISSIONS.get(key,{}).get('cost',[])
  cost=costs[0].get('minQuantity',0) if len(costs)==1 else 0
  return (0 if count>0 and cost>0 else 1,cost/count if count>0 and cost>0 else float('inf'),cost,key)
 return sorted(candidates,key=rank)

def cached_enemy_mission(profile,wanted):
 rows=captured_enemy_routes(profile,wanted)
 return rows[0] if rows else (None,None)

def matching_enemy_count(composition,wanted):
 """Count only native encounter units whose returned categories match the quest."""
 return sum(1 for unit in (composition or {}).get('units',[]) if enemy_category_matches(unit.get('categories'),wanted))

def enemy_tags(condition):
 return condition.get('enemyCategories') or [condition.get('enemyCategory')]

def with_enemy_composition(condition,composition):
 if condition['kind'] not in ('enemy-defeat','enemy-and-squad'):return condition
 tags=enemy_tags(condition);counts={tag:0 for tag in tags if tag}
 deaths={}
 for unit in composition.get('units',[]):
  for category in set(unit.get('categories',[])):deaths[category]=deaths.get(category,0)+1
  tag=next((t for t in counts if enemy_category_matches(unit.get('categories'),t)),None)
  if tag:counts[tag]+=1
 return dict(condition,nativeEnemyCount=sum(counts.values()),nativeEnemyCounts=counts,nativeDeathCounts=deaths,nativeEnemyTotal=len(composition.get('units',[])))

def linked_enemy_mission(link):
 """Decode the server-provided Go link into its exact campaign mission key."""
 from urllib.parse import unquote
 match=re.search(r'(?:^|[?&])element_id=([^&]+)',str(link or ''))
 if not match:return None
 parts=unquote(match.group(1)).split(':')
 if len(parts)!=5:return None
 campaign,map_id,difficulty,node,mission=parts
 difficulty={'NORMAL_DIFF':4,'NORMAL':4,'HARD_DIFF':5,'HARD':5,'CHALLENGE_DIFF':6,'CHALLENGE':6}.get(difficulty,difficulty)
 try:difficulty=int(difficulty)
 except (TypeError,ValueError):return None
 key=':'.join((campaign,map_id,node,str(difficulty),mission))
 return key if key in MISSIONS else None

def campaign_allows_required_bases(key,bases):
 """Reject explicit opposite-side actors before expensive squad selection.

 Unknown or dual-alignment catalogue entries still go through native rules.
 Neutral Cantina/Mod routes are not constrained by this shortcut.
 """
 campaign=str(key).split(':',1)[0]
 allowed={'C01L':'alignment_light','C01D':'alignment_dark'}.get(campaign)
 if not allowed:return True
 opposite='alignment_dark' if allowed=='alignment_light' else 'alignment_light'
 return all(not (opposite in DATA['units'].get(base,{}).get('categories',[]) and allowed not in DATA['units'].get(base,{}).get('categories',[])) for base in bases)

def enemy_mission_routes(profile,wanted,link='',required_bases=()):
 """Keep captured matches plus linked/guide fallbacks for locked or unfit nodes."""
 captured=[(key,row) for key,row in captured_enemy_routes(profile,wanted) if campaign_allows_required_bases(key,required_bases)]
 candidates=[key for key,_ in captured]
 linked=linked_enemy_mission(link)
 if linked:candidates.append(linked)
 for tag in wanted if isinstance(wanted,(tuple,list)) else [wanted]:
  candidates.extend(ENEMY_GUIDES.get('preferredRoutes',{}).get(tag,[]))
  candidates.extend(ENEMY_GUIDE_ROUTES.get(tag,[]))
  candidates.extend(ENEMY_PREVIEWS.get('routes',{}).get(tag,[]))
 catalogue=profile.get('_campaignEnemyCatalogue') or {}
 def possible(key):
  known=catalogue.get(key) or {}
  tags=wanted if isinstance(wanted,(tuple,list)) else [wanted]
  if tags and all(key in ENEMY_GUIDES.get('excludedRoutes',{}).get(tag,[]) for tag in tags):return False
  # A stale Go link must not overrule an actual enemy lineup already observed
  # on this account. Previews remain hints, not proof of a matching enemy count.
  return key in MISSIONS and campaign_allows_required_bases(key,required_bases) and (not known.get('units') or matching_enemy_count(known,wanted)>0)
 return list(dict.fromkeys(key for key in candidates if possible(key))),captured[0][1] if captured else None


def enemy_route_rank(option,condition,catalogue):
 if option['id']==linked_enemy_mission(condition.get('link','')):
  return (-1,0,option['cost'],option['missionPriority'],option['id'])
 wanted=condition.get('enemyCampaignCategory') or condition.get('enemyCategory')
 count=matching_enemy_count(catalogue.get(option['id']),wanted)
 if wanted and count>0:
  useful=min(count,max(1,condition.get('remaining',count)))
  return (0,option['cost']/useful,option['cost'],option['missionPriority'],option['id'])
 return (1,option['missionPriority'],option['cost'],0,option['id'])

def normalized_group(label):
 label=re.sub(r'^(?:any |a |an )','',label.lower().strip())
 label=re.sub(r'\b(?:characters?|units?|members?|faction|enemies)\b',' ',label)
 label=re.sub(r'\s+',' ',label).strip()
 value=re.sub(r'[^a-z0-9]','',label)
 if value.endswith('ies') and len(value)>4:value=value[:-3]+'y'
 elif value.endswith('s') and not value.endswith('ss') and len(value)>3:value=value[:-1]
 return value

def catalogue_group(label):
 """Resolve common faction labels through shipped unit-category metadata."""
 wanted=normalized_group(label)
 aliases={
  'isb':'affiliation_imperialsecuritybureau',
  'galacticrepublic':'affiliation_republic',
  'lightsidedroids':'gc_light_droid',
  'lightsidemandalorian':'affiliation_ls_mandalorian',
  'igseries':'affiliation_IG_droid',
  'lightside':'alignment_light',
  'darkside':'alignment_dark',
 }
 if wanted in aliases:return aliases[wanted]
 if not wanted:return None
 matches=[]
 for unit in DATA['units'].values():
  for tag in unit.get('categories',[]):
   prefix=next((p for p in GROUP_PREFIXES if tag.startswith(p)),None)
   if tag=='unaligned_force_user':prefix='unaligned_force_user';suffix=tag
   elif prefix:suffix=tag[len(prefix):]
   else:continue
   if normalized_group(suffix.replace('_',' '))==wanted:matches.append((tag,prefix))
 # Prefer faction/species categories; objective-only quest tags are a fallback.
 priority={'affiliation_':0,'species_':1,'profession_':2,'role_':3,'unaligned_force_user':4,'quest_':5}
 return min(set(matches),key=lambda row:(priority.get(row[1],9),row[0]))[0] if matches else None

def group_units(label,owned=None):
 label=label.lower().strip().rstrip('.');label=re.sub(r'^(?:any |a |an )','',label)
 tags=GROUPS.get(label)
 if not tags and label.startswith('version of '):
  version_category=UNIT_VERSION_CATEGORIES.get(label.removeprefix('version of '))
  if version_category:tags=(version_category,)
 if label.startswith('rebel trooper'):
  candidates=[b for b in (owned if owned is not None else DATA['units']) if ROSTER_UNITS.get(b,{}).get('type')!=2 and any(x in b for x in ['CASSIAN','BISTAN','CINTA','DROGAN','PAO','VEL','HOTHREBEL','SCARIF'])]
  return sorted(candidates),None
 if not tags:
  tag=catalogue_group(label)
  if not tag:return [],None
  tags=(tag,)
 def matches(base):
  if ROSTER_UNITS.get(base,{}).get('type')==2:return False
  categories=DATA['units'].get(base,{}).get('categories',[])
  return any(t in categories for t in tags) if label in ('kx-series droid','xx-series droid') else all(t in categories for t in tags)
 source=owned if owned is not None else DATA['units']
 return [b for b in sorted(source) if matches(b)],tags[0] if len(tags)==1 else None

def group_unit(label,owned):
 bases,category=group_units(label,owned)
 return (bases[0] if bases else None),category

def candidates(initial,profile):
 rows=[]
 for q in overview(initial,profile['serverTime']):
  if q['claimed'] or q['ready'] or q.get('passGated'):continue
  tasks=[t for t in q.get('tasks',[]) if t.get('id') and t.get('target',0)>0]
  if tasks:
   rows.extend(dict(q,id=t['id'],parentId=q['id'],description=t['description'],link=t.get('link',''),current=t['current'],target=t['target']) for t in tasks if not t['claimed'])
  else:rows.append(q)
 return rows

OFFICIAL_BATTLE_ROUTES={
 'ANNIVERSARY_QUEST_4B_1':'Light Side Normal 1-A with Jedi Knight Anakin. Use Overpowering Assault with a full squad.',
 'ANNIVERSARY_QUEST_4F_1':'Light Side Normal 4-L with Cal Kestis. Use rank 4 Overhead Slash on a healthy enemy, and use Bastila Shan’s Rally to call Cal to assist.',
 'ANNIVERSARY_QUEST_5B_1':'Dark Side Normal 1-A with Zam Wesell, Greedo and Dengar. Use their Thermal Detonator abilities before finishing the battle.',
}

def conditions(initial,profile):
 owned={u['definition'] for u in profile.get('roster',[])};rows=[]
 active_era=ERAS.get(text(decode(first(initial,84,b'')),1),{})
 active_era_bases=set(active_era.get('units',[]))
 for q in candidates(initial,profile):
  if q['claimed'] or q['ready'] or q['target']<=q['current'] or q['target']<=0:continue
  desc=re.sub(r'\[[^\]]*\]','',q['description']).strip();kind=None;base=None;tag=None;reason=None;group_category=None;required_bases=[];category=None;enemy_category=None;enemy_campaign_category=None;enemy_mission=None;enemy_mission_candidates=[];enemy_composition_unverified=False;player_category=None;battle_campaign=None;shape_rule=None;exclude_category=None;exclude_categories=[];category_requirements=[];maximum_squad_size=None;minimum_unit_rarity=None;unlock_candidates=[];unlock_count=1
  match=re.fullmatch(r'Win (?:(?:a battle|\d+ battles) )?with (.+?) (?:on|in) your squad(?: \(.*\))?\.?',desc,re.I)
  enemy_categories=[]
  present_match=re.fullmatch(r'Win with (.+?) present\.?',desc,re.I)
  counted_presence=re.fullmatch(r'Win (?:a battle|\d+ battles) with (.+?)\.?',desc,re.I)
  surviving=re.fullmatch(r'Win (?:a battle|\d+ battles) with (?:any version of )?(.+?) surviving\.?',desc,re.I)
  generic_battle=re.fullmatch(r'(?:Complete|Win) the battle\.?',desc,re.I)
  star_match=re.fullmatch(r'Win (?:the battle )?with a (\d+)-star (.+?) on your squad\.?',desc,re.I)
  simple_unit=re.fullmatch(r'Win with (?!at least |only |a full squad|a \d+-star )(.+?)\.?',desc,re.I)
  full_squad=re.fullmatch(r'Win (?:(?:a battle|\d+ battles) )?with a full squad of (.+?)\.?',desc,re.I)
  full_team=re.fullmatch(r'(?:Win|Complete the battle) with a full team of (.+?)\.?',desc,re.I)
  minimum_group=re.fullmatch(r'(?:Complete the battle )?with (?:at least )?(one|two|three|four|five|\d+) (.+?) (?:units?|characters?)(?: in the party)?\.?',desc,re.I)
  no_loss=re.fullmatch(r'(?:Win|Complete the battle) without losing (?:a|any) units?\.?',desc,re.I)
  undersized=re.fullmatch(r'Complete the battle with an undersized squad\.?',desc,re.I)
  # These native shape rules can be repeated across several battles.  The
  # quest text sometimes includes the aggregate count (for example, “Win 15
  # battles with no Attackers in your squad”), so accept that form while
  # keeping the actual squad constraint native to the battle entry.
  no_role=re.fullmatch(r'Win (?:(?:the battle|a battle|\d+ battles) )?with no (Tanks?|Attackers?|Supports?) in your squad\.?',desc,re.I)
  only_alignment=re.fullmatch(r'Win (?:(?:the battle|a battle|\d+ battles) )?with only (Light Side|Dark Side) characters\.?',desc,re.I)
  only_character=re.fullmatch(r'Win with only (.+?)\.?',desc,re.I)
  both_alignment=re.fullmatch(r'Win with at least 1 Light Side and 1 Dark Side character surviving\.?',desc,re.I)
  presence=re.fullmatch(r'Win with at least (\d+) (.+?)(?: in your squad)?\.?',desc,re.I)
  only_using=re.fullmatch(r'Win using only (.+?)\.?',desc,re.I)
  explicit_using=re.fullmatch(r'Win using (.+?)(?: in your squad)?\.?',desc,re.I)
  without_group=re.fullmatch(r'Win without using (?:any )?(.+?) in your squad\.?',desc,re.I)
  critical_hits=re.fullmatch(r'(?:Complete|Win) the battle after scoring at least (\d+) critical hits\.?',desc,re.I)
  critical_streak=re.fullmatch(r'Win after scoring (\d+) critical hits in a row during ally turns\.?',desc,re.I)
  out_of_turn=re.fullmatch(r'Complete the battle after attacking out of turn (\d+) or more times\.?',desc,re.I)
  evade=re.fullmatch(r'Win after evading (\d+) attacks\.?',desc,re.I)
  turn_meter=re.fullmatch(r'Win after removing (\d+)%? Turn Meter from enemies\.?',desc,re.I)
  multi_kill_turn=re.fullmatch(r'Win after defeating (\d+) enemies in the same turn\.?',desc,re.I)
  special_limit=re.fullmatch(r'Complete the battle without using more than (\d+) special abilities\.?',desc,re.I)
  ability=re.fullmatch(r'Use (.+?) \d+ times(?: in battle)?\.?',desc,re.I)
  unit_abilities=re.fullmatch(r"Use (.+?)(?:[’']s|[’']|(?<=s)) abilities \d+ times(?: in battle)?\.?",desc,re.I)
  damage=re.fullmatch(r'Deal [\d,]+ damage with (.+)\.?',desc,re.I)
  kills=re.fullmatch(r'Defeat \d+ enemies with (.+)\.?',desc,re.I)
  # Episode/Journey objectives often wrap an otherwise ordinary effect or
  # buff counter in a battle-completion clause.  Keep the native counter
  # semantics identical to the shorter player-facing wording.
  battle_effect=re.fullmatch(r'Complete the battle after attempting to (?:inflict|apply) (.+?) \d+ times\.?',desc,re.I)
  effect_or_gain=re.fullmatch(r'Attempt to inflict or gain (.+?) \d+ times\.?',desc,re.I)
  battle_buff=re.fullmatch(r'Complete the battle after gaining (.+?) \d+ times\.?',desc,re.I)
  effect=re.fullmatch(r'(?:Attempt to inflict|Inflict) (.+?) \d+ times\.?',desc,re.I)
  buff=re.fullmatch(r'Gain (.+?) \d+ times(?: in battle)?\.?',desc,re.I)
  effect_count_first=re.fullmatch(r'(?:Attempt to inflict|Inflict|Attempt to apply)\s+\d+\s+(.+?)(?:\s+times)?\.?',desc,re.I)
  effect_at_least=re.fullmatch(r'Inflict at least \d+\s+(.+?) effects on enemies with an ability\.?',desc,re.I)
  buff_count_first=re.fullmatch(r'Gain\s+\d+\s+(.+?)(?:\s+times)?\.?',desc,re.I)
  expose=re.fullmatch(r'Attempt to Expose enemies \d+ times\.?',desc,re.I)
  direct_effect=re.fullmatch(r'Attempt to (.+?) enemies \d+ times\.?',desc,re.I)
  enemy_defeat=re.fullmatch(r'Defeat \d+ (.+?)\.?',desc,re.I)
  named_enemy=re.fullmatch(r'Defeat (.+?) in battle\.?',desc,re.I)
  enemy_versions=re.fullmatch(r'Defeat any version of (.+?) \d+ times\.?',desc,re.I)
  # Native quest text uses both “... with X present” and the shorter
  # “... with X” form (for example, “Defeat 10 Stormtroopers with Ewoks”).
  # Treat both as the same combined enemy/squad objective so the enemy must
  # come from a server-proven campaign composition and the squad keeps the
  # required native unit/category rule.
  enemy_and_squad=re.fullmatch(r'Defeat (?:\d+ )?(.+?) with (?:any version of )?(.+?)(?: present| in your squad)?\.?',desc,re.I)
  # Grand Arena achievements use a separate PvP criteria stream.  They must
  # never be sent through the ordinary campaign BattleStart/BattleFinish
  # path: that can consume energy while leaving the achievement unchanged.
  # Keep them visible as an explicit official-battle requirement until the
  # native GAC battle transport and result schema are captured.
  gac_condition=re.fullmatch(r'(?:Inflict \d+ debuffs|Gain \d+ bonus moves or assists|Remove Turn Meter \d+ times|Stun enemies \d+ times|Dispel allies \d+ times|Gain (?:Protection Up|Retribution|Unique buffs) \d+ times) in Grand Arena\.?',desc,re.I)
  # GAC has many rotating feat phrasings, including squad composition,
  # offense, territory and ability variants.  Until the native PvP battle
  # transport/result schema is captured, guard every combat-shaped GAC row so
  # it cannot be sent through the ordinary campaign BattleStart/BattleFinish
  # path or disappear as an unclassified condition.
  gac_combat=re.search(r'\bGrand Arena\b',desc,re.I) and re.search(r'\b(?:attempt|inflict|gain|remove|stun|dispel|win|defeat|attack|play|enter|conquer|revive|clear|use)\b',desc,re.I)
  if gac_condition or gac_combat:
   from grand_arena_quests import requirement
   from gac_quest_requirements import blocked_reason
   kind='manual-gac';gac_requirement=requirement(desc,owned)
   reason=('Grand Arena battle execution: handled by quest attacks; requires a joined attack phase and available locked-roster units' if gac_requirement and gac_requirement.get('supported') else blocked_reason(gac_requirement))
   if gac_requirement and gac_requirement.get('unitDefinition') and not gac_requirement.get('owned'):reason=f"Requires an unlocked {gac_requirement['unitName']} in the attacking squad; Grand Arena battle execution will skip this quest until eligible"
  elif generic_battle:
   # No unit is named by this objective. It can use a native SIM of a
   # previously three-starred node without pretending to simulate ability use.
   kind='battle-win'
  elif only_using or explicit_using:
   text_value=(only_using[1] if only_using else explicit_using[1]).strip()
   names=[re.sub(r'^(?:and|or)\s+','',part.strip(),flags=re.I) for part in re.split(r'\s*,\s*|\s+and\s+',text_value,flags=re.I) if part.strip()]
   kind='squad-shape';shape_rule='exact-squad';required_bases=[];missing=[]
   for name in names:
    resolved=resolve_unit(name)
    if resolved:
     required_bases.append(resolved)
     continue
    # “Using only [faction/category]” is a native category rule, not an
    # unknown character.  Keep the category in the battle requirements so
    # the selector can choose any owned member while preserving the exact
    # shape/max-size constraint for the wording that requested it.
    group_bases,group_category=group_units(name,owned)
    if group_category is None and normalized_group(name) in ('kxseriesdroid','xxseriesdroid'):
     group_category=('selftag_k2so','selftag_kxsecuritydroid')
    if group_category:
     category_requirements.append((group_category,1))
     if not group_bases:reason=reason or f'Requires an unlocked {name} unit'
    else:
     missing.append(name)
   base=next(iter(required_bases),None)
   if missing:reason='Required squad member or category is not present in the unit catalogue: '+', '.join(missing)
   elif any(b not in owned for b in required_bases):
    reason='Required character(s) not unlocked: '+', '.join(DATA['units'].get(b,{}).get('name',b) for b in required_bases if b not in owned)
   if category_requirements:shape_rule='category-minimum'
   maximum_squad_size=1 if only_using else (len(required_bases) if required_bases and not category_requirements else None)
  elif both_alignment:
   kind='squad-shape';shape_rule='mixed-alignment';category_requirements=[('alignment_light',1),('alignment_dark',1)]
   for alignment in ('alignment_light','alignment_dark'):
    member=next((b for b in sorted(owned-active_era_bases) if alignment in DATA['units'].get(b,{}).get('categories',[])),None)
    if member:required_bases.append(member)
   base=next(iter(required_bases),None)
   battle_campaign='C01H'
   if len(required_bases)<2:reason='Requires at least one unlocked non-Era Light Side and Dark Side character'
  elif presence:
   count=int(presence[1]);label=presence[2].strip();resolved=catalogue_group(label)
   if not resolved and label.lower().rstrip('s')=='ig series':resolved='affiliation_IG_droid'
   if resolved:
    kind='squad-shape';shape_rule='category-minimum';category_requirements=[(resolved,count)]
    owned_count=sum(resolved in DATA['units'].get(b,{}).get('categories',[]) for b in owned)
    if owned_count<count:reason=f'Requires at least {count} unlocked {label}; {owned_count} owned'
   else:reason=f'Native unit category metadata is unavailable for {label}'
  elif without_group:
   label=without_group[1].strip();parts=[re.sub(r'^(?:a|an|and|or)\s+','',part.strip(),flags=re.I) for part in re.split(r'\s*,\s*|\s+or\s+',label,flags=re.I) if part.strip()]
   resolved=[]
   for part in parts:
    tag='galactic_legend' if part.lower() in ('galactic legend','galactic legends') else catalogue_group(part)
    if tag:resolved.append(tag)
   if resolved:
    kind='squad-shape';shape_rule='exclude-category';exclude_categories=sorted(set(resolved))
   else:reason=f'Native unit category metadata is unavailable for {label}'
  elif full_squad or full_team:
   group=full_squad[1] if full_squad else full_team[1]
   kind='full-squad';all_bases,group_category=group_units(group);owned_bases,_=group_units(group,owned)
   all_bases=[b for b in all_bases if b not in active_era_bases and ROSTER_UNITS.get(b,{}).get('type')!=2];owned_bases=[b for b in owned_bases if b not in active_era_bases and ROSTER_UNITS.get(b,{}).get('type')!=2]
   unlock_candidates=[b for b in all_bases if b not in owned];unlock_count=max(0,5-len(owned_bases))
   required_bases=(owned_bases[:5]+[b for b in all_bases if b not in owned][:max(0,5-len(owned_bases))])[:5]
   base=next(iter(owned_bases),next(iter(required_bases),None))
   if len(owned_bases)<5:
    extra=required_bases[len(owned_bases):]
    if extra:reason=f"Requires five unlocked {group} units; {len(owned_bases)} owned and {len(extra)} eligible to unlock"
    else:reason=f"Requires five unlocked {group} units; only {len(owned_bases)} exist in the game catalogue"
  elif critical_hits or critical_streak or out_of_turn or evade or turn_meter or multi_kill_turn or special_limit:
   if critical_hits:kind='critical-hits'
   elif critical_streak:kind='critical-streak'
   elif out_of_turn:kind='out-of-turn'
   elif evade:kind='evasion'
   elif turn_meter:kind='turn-meter-removal'
   elif multi_kill_turn:kind='multi-kill-turn'
   else:kind='special-ability-limit'
   base=next(iter(sorted(owned)),None);required_bases=[base] if base else []
  elif no_loss or undersized or no_role or only_alignment:
   # These objectives are expressed directly by the native squad-entry rules.
   # Keep one owned unit mandatory so a valid battle cannot degrade to an empty
   # party while preserving the requested shape constraint.
   kind='squad-shape';base=next(iter(sorted(owned)),None);required_bases=[base] if base else []
   if no_loss:
    shape_rule='no-loss'
   elif undersized:shape_rule='undersized';maximum_squad_size=4
   elif no_role:
    shape_rule='exclude-role';exclude_category={'tank':'role_tank','tanks':'role_tank','attacker':'role_attacker','attackers':'role_attacker','support':'role_support','supports':'role_support'}[no_role[1].lower()]
   else:
    shape_rule='only-alignment';category={'light side':'alignment_light','dark side':'alignment_dark'}[only_alignment[1].lower()];battle_campaign='C01L' if category=='alignment_light' else 'C01D'
   eligible=[b for b in sorted(owned-active_era_bases) if not exclude_category or exclude_category not in DATA['units'].get(b,{}).get('categories',[])]
   if only_alignment:eligible=[b for b in eligible if category in DATA['units'].get(b,{}).get('categories',[])]
   base=next(iter(eligible),None);required_bases=[base] if base else []
   if not base:reason='Requires an unlocked non-Era character matching the squad restriction'
  elif only_character:
   label=only_character[1].strip();base=resolve_unit(label);kind='squad-shape';shape_rule='exact-squad';required_bases=[base] if base else []
   maximum_squad_size=1
   if not base:reason=f'Required character is not present in the unit catalogue: {label}'
   elif base not in owned:reason=f'Required character is not unlocked: {DATA["units"].get(base,{}).get("name",base)}'
  elif minimum_group:
   count={'one':1,'two':2,'three':3,'four':4,'five':5}.get(minimum_group[1].lower())
   count=int(minimum_group[1]) if count is None else count
   group=minimum_group[2];kind='squad-minimum';all_bases,group_category=group_units(group);owned_bases,_=group_units(group,owned)
   all_bases=[b for b in all_bases if b not in active_era_bases and ROSTER_UNITS.get(b,{}).get('type')!=2];owned_bases=[b for b in owned_bases if b not in active_era_bases and ROSTER_UNITS.get(b,{}).get('type')!=2]
   unlock_candidates=[b for b in all_bases if b not in owned];unlock_count=max(0,count-len(owned_bases))
   required_bases=(owned_bases[:count]+[b for b in all_bases if b not in owned][:max(0,count-len(owned_bases))])[:count]
   base=next(iter(owned_bases),next(iter(required_bases),None))
   if len(owned_bases)<count:
    extra=required_bases[len(owned_bases):]
    if extra:reason=f"Requires {count} unlocked {group} units; {len(owned_bases)} owned and {len(extra)} eligible to unlock"
    else:reason=f"Requires {count} unlocked {group} units; only {len(owned_bases)} exist in the game catalogue"
  elif star_match:
   label=star_match[2].strip();kind='squad-shape';shape_rule='minimum-rarity';base=resolve_unit(label);required_bases=[base] if base else [];minimum_unit_rarity=int(star_match[1])
   if not base:reason=f'Required character is not present in the unit catalogue: {label}'
   elif base not in owned:reason=f'Required character is not unlocked: {DATA["units"].get(base,{}).get("name",base)}'
  elif surviving:
   kind='squad-win';shape_rule='unit-survive';label=surviving[1].strip()
   alternatives=UNIT_VERSION_BASES.get(label.lower(),()) or (resolve_unit(label),)
   base=next((b for b in alternatives if b in owned-active_era_bases),None) or next((b for b in alternatives if b in owned),None) or next(iter(alternatives),None)
   if len(alternatives)>1 and not any(b in owned-active_era_bases for b in alternatives):unlock_candidates=list(alternatives)
   required_bases=[base] if base else []
   if not base:reason='Required surviving character is not present in the unit catalogue: '+label
  elif match or present_match or counted_presence:
   kind='squad-win';label=match[1] if match else present_match[1] if present_match else counted_presence[1]
   # Native quest text uses both comma-separated lists and an Oxford “and”
   # for multi-character squads (for example “Embo, Carson Teva, and The
   # Mandalorian”). Preserve every named unit as a mandatory roster rule.
   names=[part.strip() for part in re.split(r'\s*,\s*|\s+and\s+',label,flags=re.I) if part.strip()]
   required_bases=[resolve_unit(name) for name in names]
   if len(names)>1:
    base=required_bases[0] if all(required_bases) else None
    if not all(required_bases):
     missing=[name for name,b in zip(names,required_bases) if not b]
     reason='Required squad member is not present in the unit catalogue: '+', '.join(missing)
   else:
    required_bases=[];base=resolve_unit(label)
    if not base:
     # A number of native quest rows intentionally name a category instead of
     # one fixed character (for example, "any KX-series Droid" or "any Rebel
     # Admiral").  Resolve the category from the shipped roster metadata, then
     # let the native squad selector choose any owned member.  Previously these
     # rows were left with no base and fell through to the generic unsupported
     # message even when the account had a qualifying unit.
     base,group_category=group_unit(label,owned-active_era_bases)
     if group_category is None and normalized_group(label) in ('kxseriesdroid','xxseriesdroid'):
      # The catalogue represents these two labels as an OR over the legacy
      # K2SO and KX-security-droid tags.  Keep both native categories so the
      # selector accepts either member.
      group_category=('selftag_k2so','selftag_kxsecuritydroid')
     if base is None and group_category:
      shape_rule='category-minimum';category_requirements=[(group_category,1)]
      all_bases,_=group_units(label)
      if all_bases:
       unlock_candidates=all_bases
       reason=f'Requires an unlocked {label} unit'
      else:
       reason=f'Native unit category metadata is unavailable for {label}'
     elif base is None:
      all_bases,_=group_units(label);unlock_candidates=all_bases
      reason=f'Requires an unlocked {label} unit' if all_bases else f'Native unit category metadata is unavailable for {label}'
    elif normalized_group(label) in ('kxseriesdroid','xxseriesdroid'):
     group_category=('selftag_k2so','selftag_kxsecuritydroid')
    if group_category:
     # Preserve the category rule even when we also picked one owned member
     # for the mandatory roster seed.  The seed keeps squad selection stable;
     # the category rule is what makes the objective accept any valid member.
     shape_rule='category-minimum';category_requirements=[(group_category,1)]
    elif group_category is None:
     # Exact character names do not need a category constraint; keep the
     # mandatory roster-unit rule used by the existing single-character path.
     group_category=None
  elif simple_unit:
   label=simple_unit[1].strip();kind='squad-win';base=resolve_unit(label);required_bases=[base] if base else []
   if not base:reason=f'Required character is not present in the unit catalogue: {label}'
   elif base not in owned:reason=f'Required character is not unlocked: {DATA["units"].get(base,{}).get("name",base)}'
  elif unit_abilities:
   kind='ability-use';base=resolve_unit(unit_abilities[1].strip())
   if base:
    generic_tag=f"any_active_ability_{base.lower()}"
    if generic_tag in ANY_ABILITY_TAGS:tag=generic_tag
    else:reason=f'No native any-ability counter is mapped for {unit_abilities[1]}'
    if base not in owned:reason=f"Required character is not unlocked: {DATA['units'].get(base,{}).get('name',base)}"
   else:reason=f'Required ability owner is not present in the unit catalogue: {unit_abilities[1]}'
  elif ability:
   matches=named_abilities(ability[1]);choice=owned_ability_owner([a for a in matches if a['tags']],owned,active_era_bases)
   if choice:
    kind='ability-use';base=choice['unit'];tag=choice['ability'] if choice['ability'] in choice['tags'] else choice['tags'][0]
    if base in active_era_bases:unlock_candidates=[a['unit'] for a in matches if a.get('tags')]
   else:
    kind='ability-use';reason='Required ability or its owner is not available'
    unlock_candidates=[a['unit'] for a in matches if a.get('tags')]
  elif damage or kills:
   kind='damage' if damage else 'kills';label=(damage[1] if damage else kills[1]).strip();base=resolve_unit(label)
   if not base:
    base,group_category=group_unit(label,owned-active_era_bases)
    if not base:
     unlock_candidates,group_category=group_units(label)
     reason=f'Requires an unlocked {label} character' if unlock_candidates else f'Native unit category metadata is unavailable for {label}'
  elif battle_effect or effect or effect_count_first or effect_at_least or effect_or_gain or direct_effect:
   label=(battle_effect[1] if battle_effect else effect[1] if effect else effect_count_first[1] if effect_count_first else effect_at_least[1] if effect_at_least else effect_or_gain[1] if effect_or_gain else direct_effect[1]).lower()
   label=re.sub(r'^stacks? of\s+','',label)
   label=re.sub(r'\s+effects? on enemies(?: with an ability)?$','',label)
   label=re.sub(r'\s+stacks?$','',label)
   if label in ('healing immunity','armor shred'):
    kind='effect-attempt';tag='health_recovery_immunity' if label=='healing immunity' else 'armorshred_effect'
    choice=owned_ability_owner([a for a in DATA.get('effectAbilities',[]) if a.get('effect')==tag],owned,active_era_bases)
    if choice:
     base=choice['unit']
     if base in active_era_bases:unlock_candidates=[a['unit'] for a in DATA.get('effectAbilities',[]) if a.get('effect')==tag]
    else:
     reason=f'No unlocked character with a verified {label} ability'
     unlock_candidates=[a['unit'] for a in DATA.get('effectAbilities',[]) if a.get('effect')==tag]
   else:
    tag,preferred=effect_counter(label)
    if tag:
     kind='effect-attempt';choices=EFFECT_ABILITIES.get(tag,[])
     choice=owned_ability_owner(choices,owned,active_era_bases,preferred)
     if choice:
      base=choice['unit']
      if base in active_era_bases:unlock_candidates=[a['unit'] for a in choices]
     else:
      reason=f'No unlocked character with a native {label} effect'
      unlock_candidates=[a['unit'] for a in choices]
    else:kind='unsupported-effect';reason=f'No verified native battle counter is mapped for {label}'
  elif battle_buff or buff or buff_count_first:
   label=battle_buff[1] if battle_buff else buff[1] if buff else buff_count_first[1]
   tag,preferred=effect_counter(label)
   if tag:
    kind='buff-gain';choices=EFFECT_ABILITIES.get(tag,[])
    choice=owned_ability_owner(choices,owned,active_era_bases,preferred)
    if choice:
     base=choice['unit']
     if base in active_era_bases:unlock_candidates=[a['unit'] for a in choices]
    else:
     reason=f'No unlocked character with a native {label} effect'
     unlock_candidates=[a['unit'] for a in choices]
   else:kind='unsupported-effect';reason=f'No verified native buff counter is mapped for {label}'
  elif expose:
   tag,preferred=effect_counter('Expose');kind='effect-attempt'
   choice=owned_ability_owner(EFFECT_ABILITIES.get(tag or '',[]),owned,active_era_bases)
   if choice:
    base=choice['unit']
    if base in active_era_bases:unlock_candidates=[a['unit'] for a in EFFECT_ABILITIES.get(tag or '',[])]
   else:
    reason='No unlocked character with a native Expose effect'
    unlock_candidates=[a['unit'] for a in EFFECT_ABILITIES.get(tag or '',[])]
  elif enemy_and_squad:
   kind='enemy-and-squad';enemy_label=enemy_and_squad[1].lower().strip();member_label=enemy_and_squad[2].lower().strip()
   enemy_category=ENEMY_GROUPS.get(normalized_group(enemy_label)) or campaign_enemy_group(enemy_label)
   campaign_category=campaign_enemy_group(enemy_label) or enemy_category
   version_bases=UNIT_VERSION_BASES.get(member_label);member_category=None
   if 'featuring grogu' in member_label:
    member_category='quest_grogu_characters'
    alternatives=[b for b,u in DATA['units'].items() if member_category in u.get('categories',[])]
   elif version_bases:
    alternatives=[b for b in version_bases if b in DATA['units']]
   else:
    exact=resolve_unit(member_label);alternatives=[exact] if exact else []
    if not alternatives:
     group_bases,member_category=group_units(member_label,owned)
     if not group_bases:group_bases,member_category=group_units(member_label)
     alternatives=group_bases
   if alternatives:
    base=next((b for b in alternatives if b in owned-active_era_bases and ROSTER_UNITS.get(b,{}).get('type')!=2),None)
    if base is None and (len(alternatives)>1 or member_category):unlock_candidates=list(alternatives)
    if base is None:base=max(alternatives,key=lambda b:(collected(initial,b),b))
    required_bases=[base]
    category=member_category or next((c for c in DATA['units'].get(base,{}).get('categories',[]) if c.startswith('selftag_')),None)
    if member_category:
     shape_rule='category-minimum';category_requirements=[(member_category,1)]
    if not enemy_category:reason=f'No native enemy category is mapped for {enemy_label}'
    elif base not in owned:reason=f'Requires one eligible {DATA["units"].get(base,{}).get("name",base)} variant in the squad'
    else:
     enemy_campaign_category=campaign_category
     enemy_mission_candidates,composition=enemy_mission_routes(profile,campaign_category,q.get('link',''),required_bases)
     enemy_mission=enemy_mission_candidates[0] if enemy_mission_candidates else None
     if not enemy_mission_candidates:reason='No matching enemy campaign route supports the required squad; no substitute battle selected'
     if composition:
      battle_campaign=composition.get('campaign')
     else:enemy_composition_unverified=True
   else:reason=f'Required squad member is not present in the unit catalogue: {member_label}'
   if base:tag=enemy_category
  elif enemy_defeat or named_enemy or enemy_versions:
   kind='enemy-defeat';label=(enemy_versions[1] if enemy_versions else named_enemy[1] if named_enemy else enemy_defeat[1]).lower().strip()
   if enemy_versions:
    alternatives=UNIT_VERSION_BASES.get(label) or UNIT_VERSION_BASES.get('the '+label) or ()
    enemy_categories=list(dict.fromkeys(tag for b in alternatives for tag in DATA['units'].get(b,{}).get('categories',[]) if tag.startswith('selftag_')))
    enemy_category=next(iter(enemy_categories),None)
   elif named_enemy:
    victim=resolve_unit(label)
    enemy_category=next((tag for tag in DATA['units'].get(victim,{}).get('categories',[]) if tag.startswith('selftag_')),None)
   else:enemy_category=ENEMY_ALIGNMENTS.get(label) or ENEMY_GROUPS.get(normalized_group(label)) or campaign_enemy_group(label)
   campaign_category=tuple(enemy_categories) if enemy_versions else enemy_category if named_enemy else ENEMY_ALIGNMENTS.get(label) or campaign_enemy_group(label) or enemy_category;enemy_campaign_category=campaign_category
   if enemy_category in ('alignment_dark','alignment_light'):
    # The native campaign side determines the opposing alignment.  Keep this
    # route limited to the two alignment objectives; faction/species defeat
    # counters still need an enemy-composition proof before we can submit them.
    player_category='alignment_light' if enemy_category=='alignment_dark' else 'alignment_dark'
    battle_campaign='C01L' if enemy_category=='alignment_dark' else 'C01D'
    if not any(player_category in DATA['units'].get(base,{}).get('categories',[]) for base in owned):
     reason=f'Requires an unlocked {"Light Side" if player_category=="alignment_light" else "Dark Side"} squad'
   else:
    enemy_mission_candidates,composition=enemy_mission_routes(profile,campaign_category or enemy_category,q.get('link',''))
    enemy_mission=enemy_mission_candidates[0] if enemy_mission_candidates else None
    if (named_enemy or enemy_versions) and not enemy_mission_candidates:reason='The named enemy quest link has no matching campaign mission; no arbitrary substitute battle selected'
    if composition:
     enemy_category=enemy_category or campaign_category
     battle_campaign=composition.get('campaign')
    elif enemy_category:enemy_composition_unverified=True
    else:reason='Native enemy category metadata is unavailable for '+label
  elif re.fullmatch(r'Gain .+? \d+ times\.?',desc,re.I):
   kind='buff-gain';reason='Automatic buff-gain combat objectives are not implemented; no battle progress has been verified for this objective'
  elif re.fullmatch(r'Defeat \d+ .+? with .+? present\.?',desc,re.I):
   kind='enemy-and-squad';reason='Requires both the specified enemy faction and squad member; combined enemy/squad combat objectives are not implemented'
  else:continue
  route=OFFICIAL_BATTLE_ROUTES.get(q.get('parentId',q['id']))
  if route and kind not in ('effect-attempt',):kind='manual-effect';reason='Play '+route+' Refresh your account after the battle.'
  # Shard and other claim requirements gate the reward button only. The server
  # still tracks an active objective's battle counter, so they must not block
  # the battle plan. Pass-gated objectives are filtered earlier in candidates.
  if required_bases:
   missing=[unit for unit in required_bases if unit not in owned]
   if missing:reason=reason or 'Required character(s) not unlocked: '+', '.join(DATA['units'].get(unit,{}).get('name',unit) for unit in missing)
  if base and base not in owned:
   character_name=DATA['units'].get(base,{}).get('name',base)
   reason=reason or f'Required character is not unlocked: {character_name}'
  elif not base and kind not in ('battle-win','enemy-defeat','squad-shape','squad-win','manual-gac'):reason=reason or 'Required character is not unlocked or this category objective is not supported'
  era_required=[unit for unit in (required_bases or ([base] if base else [])) if unit in active_era_bases]
  if era_required and not reason:
   names=', '.join(DATA['units'].get(unit,{}).get('name',unit) for unit in era_required)
   reason=f'Requires an active-Era battle for {names}; handled during eligible free Era Arena attempts'
  category=category or next((c for c in DATA['units'].get(base,{}).get('categories',[]) if c.startswith('selftag_')),None)
  if group_category:category=group_category
  if base and not category:
   if kind=='squad-minimum':category=(GROUPS.get(minimum_group[2].lower().strip()) or (None,))[0]
   if not category:reason='Required unit category metadata is unavailable'
  rows.append(dict(id=q['id'],parentId=q.get('parentId',q['id']),description=desc,kind=kind,gacRequirement=gac_requirement if kind=='manual-gac' else None,base=base,requiredBases=required_bases or ([base] if base else []),unlockCandidates=list(dict.fromkeys(b for b in unlock_candidates if b in DATA['units'] and ROSTER_UNITS.get(b,{}).get('type')!=2 and b not in owned and b not in active_era_bases)),unlockCount=unlock_count,tag=tag,category=category,enemyCategory=enemy_category,enemyCategories=enemy_categories,enemyCampaignCategory=enemy_campaign_category,enemyMission=enemy_mission,enemyMissionCandidates=enemy_mission_candidates,enemyCompositionUnverified=enemy_composition_unverified,playerCategory=player_category,battleCampaign=battle_campaign,shapeRule=shape_rule,excludeCategory=exclude_category,excludeCategories=exclude_categories,categoryRequirements=category_requirements,maximumSquadSize=maximum_squad_size,minimumUnitRarity=minimum_unit_rarity,link=q.get('link',''),remaining=q['target']-q['current'],current=q['current'],target=q['target'],claimBlocked=q.get('claimBlocked'),available=not reason,reason=reason))
 return rows

def public_conditions(rows):
 """Keep large internal route lists out of polled browser account snapshots."""
 fields={'id','parentId','description','kind','base','requiredBases','current','target','remaining','available','reason','claimBlocked','enemyMission','enemyCompositionUnverified','link'}
 return [dict((k,v) for k,v in row.items() if k in fields) | dict(candidateRouteCount=len(row.get('enemyMissionCandidates') or [])) for row in rows]

def shared_targets(condition,rows):
 """Share compatible enemy/presence objectives without exceeding five actors."""
 enemy_kinds=('enemy-defeat','enemy-and-squad')
 enemy=condition['kind'] in enemy_kinds
 if not enemy and not condition.get('base') and not condition.get('requiredBases'):return [condition]
 selected=[condition];bases=set(condition.get('requiredBases') or ([condition['base']] if condition.get('base') else []))
 alignment={c for c in DATA['units'].get(condition.get('base'),{}).get('categories',[]) if c in ('alignment_light','alignment_dark')}
 common_routes=set(condition.get('enemyMissionCandidates') or [])
 for row in rows:
  if row['id'] in {r['id'] for r in selected} or not row['available']:continue
  required=set(row.get('requiredBases') or ([row['base']] if row.get('base') else []))
  if len(bases|required)>5:continue
  if enemy and row['kind'] in enemy_kinds:
   shared=common_routes&set(row.get('enemyMissionCandidates') or [])
   if not shared:continue
   common_routes=shared
  elif row['kind']=='squad-win':
   tags=set(DATA['units'].get(row.get('base'),{}).get('categories',[]))
   if not alignment or not alignment&tags:continue
  else:continue
  selected.append(row);bases|=required
 return selected

def battle_plan(session,profile,condition,companions=(),require_energy=True,refill_budget=None):
 options=[];eligible_nodes=0;energy_shortfalls=0;squad_failures=[]
 bases=list(dict.fromkeys(condition.get('requiredBases') or ([condition['base']] if condition.get('base') else [])))
 extras=[base for r in companions for base in (r.get('requiredBases') or ([r['base']] if r.get('base') else []))]
 bases=list(dict.fromkeys(bases+extras))[:5]
 enemy_missions=condition.get('enemyMissionCandidates') or ([condition['enemyMission']] if condition.get('enemyMission') else [])
 for companion in companions:
  routes=companion.get('enemyMissionCandidates') or []
  if routes and enemy_missions:enemy_missions=[key for key in enemy_missions if key in routes]
 enemy_priority={mission:index for index,mission in enumerate(enemy_missions)}
 probed=getattr(session,'_quest_enemy_probes',set())
 for raw in session._initial.get(62,[]):
  state=decode(raw);identifier=first(state,1,b'');key=mission_key(decode(identifier));m=MISSIONS.get(key)
  if first(state,2)!=7 or key not in ENTRY or not m or m['campaign'] not in ('C01L','C01D','C01H','C01MB') or m['conditionalCost'] or m['cap'] or m['cooldown'] or len(m['cost'])!=1:continue
  # A cleared Mod Battle is an ordinary character battle. It can fund a
  # squad/effect quest when other energy is exhausted. Enemy-specific quests
  # retain their verified campaign routes; never assume mod-node opponents.
  if m['campaign']=='C01MB' and condition.get('kind') in ('enemy-defeat','enemy-and-squad'):continue
  if not campaign_allows_required_bases(key,bases):continue
  if enemy_missions and key not in enemy_priority:continue
  if condition.get('enemyCompositionUnverified') and (condition.get('enemyCampaignCategory') or condition.get('enemyCategory'),key) in probed:continue
  if not enemy_missions and condition.get('battleCampaign') and m['campaign']!=condition['battleCampaign']:continue
  entry=legacy_entry(session._initial,ENTRY[key])
  if entry['supplied'] or entry['combat']!=1:continue
  c=m['cost'][0];kind=ENERGY_IDS.get(c.get('id'));cost=c.get('minQuantity',0)
  if c.get('type')!=8 or not kind or cost<=0 or cost!=c.get('maxQuantity'):continue
  eligible_nodes+=1
  if require_energy and energy(profile,kind)<cost:
   energy_shortfalls+=1;continue
  if not require_energy and refill_budget is not None and energy(profile,kind)<cost:
   from farming import refill_quote,balance
   quote=refill_quote(session._initial,kind,profile['serverTime'])
   if not quote or quote['price']>min(refill_budget,balance(profile,2)):continue
  rules=list(entry['requirements'])+[dict(mandatoryRosterUnit=[dict(id=base,slot=slot) for slot,base in enumerate(bases)])]
  if condition.get('playerCategory'):rules.append(dict(categoryId=[condition['playerCategory']],matchType=2))
  # Faction/species kill and damage objectives count the enemy-facing native
  # category stats for the selected squad.  Keep that category in the battle
  # requirements as well, so the selector does not quietly choose an unrelated
  # squad and leave the server counter unchanged.
  if condition.get('kind') in ('kills','damage') and condition.get('category'):
   categories=list(condition['category']) if isinstance(condition['category'],(tuple,list)) else [condition['category']]
   if not any(set(rule.get('categoryId',[])) & set(categories) for rule in rules):
    rules.append(dict(categoryId=categories,matchType=2))
  if condition.get('shapeRule')=='only-alignment' and condition.get('category'):rules.append(dict(categoryId=[condition['category']],matchType=2))
  if condition.get('excludeCategory'):rules.append(dict(excludeCategoryId=[condition['excludeCategory']]))
  for excluded in condition.get('excludeCategories',[]):rules.append(dict(excludeCategoryId=[excluded]))
  for required_category,minimum in condition.get('categoryRequirements',[]):
   # Mixed alignments are represented by two mandatory actors. Requiring
   # every unit to match both mutually exclusive categories rejects all teams.
   if condition.get('shapeRule')=='mixed-alignment':continue
   categories=list(required_category) if isinstance(required_category,(tuple,list)) else [required_category]
   rules.append(dict(categoryId=categories,matchType=2,minimumRequiredUnitQuantity=minimum))
  if condition.get('maximumSquadSize'):rules.append(dict(maximumAllowedUnitQuantity=condition['maximumSquadSize']))
  if condition.get('minimumUnitRarity'):rules.append(dict(minimumUnitRarity=condition['minimumUnitRarity']))
  if m['campaign'] in ('C01L','C01D'):rules.append(dict(categoryId=['alignment_light' if m['campaign']=='C01L' else 'alignment_dark'],matchType=2))
  options.append(dict(identifier=identifier,rules=rules,cost=cost,energyType=kind,id=key,squadType=31 if m['campaign']=='C01MB' else 2 if m['campaign']=='C01L' else 3 if m['campaign']=='C01D' else 1,missionPriority=enemy_priority.get(key,0)))
 for option in sorted(options,key=lambda o:enemy_route_rank(o,condition,profile.get('_campaignEnemyCatalogue') or {})):
  squad=event_squad(session._initial,dict(requirements=option['rules'],combat=1),option['squadType'])
  if squad:return dict(option,squad=squad)
  squad_failures.extend(squad_shortfalls(session._initial,dict(requirements=option['rules'],combat=1)))
 if condition.get('enemyCompositionUnverified') and condition.get('enemyMissionCandidates') and eligible_nodes==0:
  reason='No quest-route campaign node is currently unlocked and three-starred; unlock and clear the linked node before retrying'
 elif eligible_nodes==0:
  reason='No unlocked three-star standard campaign battle is available for this objective'
 elif require_energy and energy_shortfalls==eligible_nodes:
  reason='Not enough stored energy for any eligible battle; skipping without a refill'
 elif squad_failures:
  reason='No eligible squad for the cleared battle: '+'; '.join(dict.fromkeys(squad_failures))
 else:
  reason='No eligible cleared campaign battle and squad could be assembled'
 session._quest_battle_plan_reason=reason
 return None

def stats(condition,squad=None):
 enemy_kind=condition['kind'] in ('enemy-defeat','enemy-and-squad')
 amount=min(condition['remaining'],max(0,int(condition.get('nativeEnemyCount',10)))) if enemy_kind else min(condition['remaining'],100000 if condition['kind']=='damage' else 10)
 category=condition.get('category');categories={category:1} if category else {};cells=decode(squad or b'').get(1,[])
 if cells:
  categories={}
  for raw in cells:
   cell=decode(raw);base=text(cell,2).split(':')[0]
   for tag in DATA['units'].get(base,{}).get('categories',[]):categories[tag]=categories.get(tag,0)+1
 result=b''.join(field(6,field(1,tag)+field(2,count)) for tag,count in categories.items())+field(9,len(cells) or 1)+field(10,5)
 if condition['kind']=='ability-use':result+=field(5,field(1,condition['tag'])+field(2,amount))
 elif condition['kind'] in ('effect-attempt','buff-gain'):
  # Effect component names differ from the native quest feat-counter tags.
  # Use the extracted counter rather than reporting the component name.
  tag={'armorshred_effect':'featcounter_armorshred_effect','health_recovery_immunity':'featcounter_health_recovery_immunity'}.get(condition['tag'],condition['tag'])
  # Both aliases occur on the same native effect application. Do not add
  # broad countable-buff tags that could credit unrelated quest effects.
  tags={'demoralized_debuff':('demoralized_debuff','demoralized'),'resilient_defense_buff_part1':('resilient_defense_buff_part1','resilient_defense')}.get(tag,(tag,))
  result+=b''.join(field(3,field(1,value)+field(2,amount)) for value in tags)
 elif condition['kind']=='kills':result+=field(7,field(1,category)+field(2,amount))
 elif condition['kind']=='damage':result+=field(2,field(1,category)+field(2,amount))
 # Enemy objectives count defeated victims, which the native schema keeps in
 # BattleCriteriaStats.death_stat (field 8).  Field 7 is kill_stat and is
 # reserved for conditions where the player's squad member is the counted
 # actor (for example faction kills).
 elif enemy_kind and amount>0 and not condition.get('skipEnemyCounter'):
  if condition.get('enemyCategories'):
   remaining=amount
   for tag,count in (condition.get('nativeEnemyCounts') or {}).items():
    count=min(count,remaining)
    if count>0:result+=field(8,field(1,tag)+field(2,count));remaining-=count
  else:result+=field(8,field(1,condition['enemyCategory'])+field(2,amount))
 elif condition['kind']=='critical-hits':
  result+=field(17,field(1,'all')+field(2,amount))
 elif condition['kind']=='critical-streak':result+=field(20,amount)
 elif condition['kind']=='out-of-turn':result+=field(21,amount)
 elif condition['kind']=='evasion':result+=field(19,amount)
 elif condition['kind']=='turn-meter-removal':result+=field(22,amount)
 elif condition['kind']=='multi-kill-turn':result+=field(23,amount)
 elif condition['kind']=='special-ability-limit':
  # This is a maximum, not a required count.  The supported campaign path
  # submits a basic-only battle, so the native scalar is explicitly zero.
  result+=field(18,0)
 return result

def combined_stats(targets,squad):
 """Merge independent quest counters without multiplying shared actor totals."""
 counters={};scalars={}
 for target in targets:
  for number,values in decode(stats(target,squad)).items():
   for value in values:
    if isinstance(value,int):scalars[number]=max(scalars.get(number,0),value)
    else:
     entry=decode(value);tag=text(entry,1);count=first(entry,2)
     counters[number,tag]=max(counters.get((number,tag),0),count)
 native_vectors=[t['nativeDeathCounts'] for t in targets if 'nativeDeathCounts' in t]
 if native_vectors:
  # Native criteria records every category on every defeated victim. A quest's
  # display label need not name the exact category its server criterion uses.
  counters={key:value for key,value in counters.items() if key[0]!=8}
  for vector in native_vectors:
   for tag,count in vector.items():
    if count>0:counters[8,tag]=max(counters.get((8,tag),0),count)
 return b''.join(field(n,field(1,tag)+field(2,count)) for (n,tag),count in sorted(counters.items()))+b''.join(field(n,count) for n,count in sorted(scalars.items()))

def failure_stamp(profile,row):
 units={u['definition']:u for u in profile.get('roster',[])}
 bases=row.get('requiredBases') or ([row['base']] if row.get('base') else [])
 stamp=tuple((base,tuple(units.get(base,{}).get(k,0) for k in ('level','stars','gear','relic','skills','mods'))) for base in bases)
 return (row['current'],row['target'],row.get('tag'),row.get('category'),stamp,QUEST_CRITERIA_REVISION)

def failed_in_current_run(session):
 """A long Smart Complete job must not retry an unchanged failed battle."""
 import job_control
 token=job_control.current()
 if not token:return set()
 key=token['id']
 if getattr(session,'_quest_failed_run_id',None)!=key:
  session._quest_failed_run_id=key;session._quest_failed_run_ids=set()
 return session._quest_failed_run_ids

def unprobed_enemy_routes(session,row,profile=None):
 """Return guide routes not yet checked against a native BattleStart lineup."""
 if not row.get('enemyCompositionUnverified'):return []
 category=row.get('enemyCampaignCategory') or row.get('enemyCategory')
 probed=getattr(session,'_quest_enemy_probes',set())
 cached=(profile or {}).get('_campaignEnemyCatalogue') or {}
 return [key for key in row.get('enemyMissionCandidates',[]) if key in MISSIONS and key not in cached and (category,key) not in probed]

def probe_enemy_route(session,profile,row):
 """Check one cleared quest-route lineup, retreat, and never report a win."""
 routes=[key for key in unprobed_enemy_routes(session,row) if MISSIONS.get(key,{}).get('grind')]
 if not routes:return profile,dict(status='blocked',reason='No unprobed, SIM-eligible quest route remains'),None
 if balance(profile,15)<=0:return profile,dict(status='blocked',reason='No SIM tickets remain; skipping the energy-consuming route probe'),None
 probe_row=dict(row,enemyMissionCandidates=routes)
 plan=battle_plan(session,profile,probe_row,require_energy=True)
 if not plan:return profile,dict(status='blocked',reason=getattr(session,'_quest_battle_plan_reason','No eligible three-starred quest route')),None
 available=energy(profile,plan['energyType'])
 if available<plan['cost']*2:
  return profile,dict(status='blocked',mission=plan['id'],reason='Need enough stored energy for one route check and one possible SIM; no battle was entered'),None
 before_crystals=balance(profile,2);before_quest=row['current'];before_progress=max((first(decode(raw),2) for raw in session._initial.get(62,[]) if first(decode(raw),1)==plan['identifier']),default=0);account=profile.get('allyCode')
 start=field(1,plan['identifier'])+field(4,plan['squad'])+field(7,1)
 emit(f"Enemy-route check · {plan['id']} · one BattleStart followed by retreat; no win will be submitted")
 from campaigns import _capture_enemy_composition
 from battles import retreat_payload
 try:response=session.rpc('BattleRpc','BattleStart',start)
 except Exception as failure:
  try:profile=account_snapshot(session);profile['_campaignEnemyCatalogue']=getattr(session,'_campaign_enemy_catalogue',{})
  except Exception:pass
  status='server-declined' if isinstance(failure,RpcError) else 'unverified'
  detail=f'Quest-route check was rejected (server code {failure.code})' if isinstance(failure,RpcError) else f'Quest-route check could not be confirmed ({type(failure).__name__})'
  return profile,dict(status=status,mission=plan['id'],reason=detail+'; stopped without retrying'),None
 data=first(response,1,b'')
 if not data:
  try:profile=account_snapshot(session);profile['_campaignEnemyCatalogue']=getattr(session,'_campaign_enemy_catalogue',{})
  except Exception:pass
  return profile,dict(status='unverified',mission=plan['id'],reason='BattleStart returned no encounter data; no outcome was submitted, stopped without retrying'),None
 session._last_battle_start_data=data;session._last_battle_start_payload=start
 category=row.get('enemyCampaignCategory') or row.get('enemyCategory')
 probes=getattr(session,'_quest_enemy_probes',set());probes.add((category,plan['id']));session._quest_enemy_probes=probes
 composition=_capture_enemy_composition(session,plan['id'],MISSIONS[plan['id']]['campaign'],plan['squad'])
 # The route catalogue may have been absent when the operation profile was
 # first assembled, so do not assume it shares the Session's mutable dict.
 profile['_campaignEnemyCatalogue']=getattr(session,'_campaign_enemy_catalogue',{})
 try:session.rpc('BattleRpc','BattleFinish',retreat_payload(data,1))
 except Exception as failure:
  try:profile=account_snapshot(session);profile['_campaignEnemyCatalogue']=getattr(session,'_campaign_enemy_catalogue',{})
  except Exception:pass
  detail=f'Battle retreat was rejected (server code {failure.code})' if isinstance(failure,RpcError) else f'Battle retreat could not be confirmed ({type(failure).__name__})'
  return profile,dict(status='unverified',mission=plan['id'],reason=detail+'; stopped without retrying'),None
 matching=[unit.get('name') or unit.get('base') for unit in (composition or {}).get('units',[]) if enemy_category_matches(unit.get('categories'),row.get('enemyCategory'))]
 probe=dict(mission=plan['id'],energyType=plan['energyType'],energyCost=plan['cost'],energyBefore=available,crystalsBefore=before_crystals,questProgressBefore=before_quest,missionProgressBefore=before_progress,enemyUnits=[unit.get('name') or unit.get('base') for unit in (composition or {}).get('units',[])],matchingEnemies=matching)
 if not composition or not matching:
  try:profile=account_snapshot(session);profile['_campaignEnemyCatalogue']=getattr(session,'_campaign_enemy_catalogue',{})
  except Exception:return profile,dict(status='unverified',mission=plan['id'],reason='Route was retreated, but the final account snapshot could not confirm its cost and quest state',**probe),None
  state=next((decode(raw) for raw in session._initial.get(21,[]) if text(decode(raw),1)==row['id']),None);current=first(state,2) if state else before_quest;debit=before_crystals-balance(profile,2);used=available-energy(profile,plan['energyType'])
  if account and profile.get('allyCode')!=account:reason='Account identity changed after the quest-route check'
  elif debit!=0:reason='Quest-route check unexpectedly spent crystals'
  elif used<plan['cost']-1 or used>plan['cost']:reason='Quest-route energy debit did not match the one-battle preview'
  elif current!=before_quest:reason='Retreat unexpectedly changed the quest counter; stopped for review'
  elif max((first(decode(raw),2) for raw in session._initial.get(62,[]) if first(decode(raw),1)==plan['identifier']),default=0)!=before_progress:reason='Retreat unexpectedly changed campaign stars; stopped for review'
  elif not composition:reason='Native enemy lineup could not be decoded; route was marked checked to prevent repeated energy use'
  else:reason='This route does not contain the required native enemy category; no SIM was sent'
  probe.update(energyAfter=energy(profile,plan['energyType']),energySpent=used,questProgressAfter=current,status='route unresolved' if not composition else 'route mismatch',reason=reason)
  emit(f"Quest route checked · {plan['id']} · {len(matching)} matching enemies · {used} energy · no win submitted")
  return profile,probe,None
 import copy
 adjusted=copy.deepcopy(profile)
 for row_energy in adjusted.get('energy',[]):
  if row_energy.get('type')==plan['energyType']:row_energy['current']=max(0,row_energy.get('current',0)-plan['cost'])
 probe['status']='route verified';probe['reason']=None
 return adjusted,probe,dict(mission=plan['id'],energyType=plan['energyType'],energyCost=plan['cost'],energyBefore=available,crystalsBefore=before_crystals,questProgressBefore=before_quest,missionProgressBefore=before_progress)

def battle_batch_size(condition,plan,energy_available,maximum):
 """Bound consecutive identical battles before the next authoritative snapshot."""
 if condition.get('enemyCompositionUnverified'):
  return min(1,maximum,max(0,energy_available//max(1,plan['cost'])))
 per_battle=1 if condition['kind'] in ('battle-win','squad-win','squad-minimum','squad-shape','full-squad') else 100000 if condition['kind']=='damage' else max(1,int(condition.get('nativeEnemiesPerBattle',10))) if condition['kind'] in ('enemy-defeat','enemy-and-squad') else 10
 needed=max(1,(condition['remaining']+per_battle-1)//per_battle)
 affordable=max(0,energy_available//max(1,plan['cost']))
 return min(5,maximum,needed,affordable)

def verified_repeat_count(targets,plan,yields,available,maximum):
 """Only batch a route/team after every shared objective advanced on it."""
 amounts=[yields.get((t['id'],plan['id'],plan['squad']),0) for t in targets]
 if not amounts or any(n<=0 for n in amounts):return 1
 needed=min(max(1,(t['remaining']+n-1)//n) for t,n in zip(targets,amounts))
 return max(1,min(5,maximum,needed,available//max(1,plan['cost'])))

def generic_sim_options(session,profile,condition):
 """Find cleared campaign nodes a server SIM can safely use for this objective.

  SIM cannot choose a squad or report ability/effect counters. It may count
  linked battle-win objectives, but does not advance enemy-defeat counters;
  those require the turn-by-turn battle path.
 """
 if balance(profile,15)<=0:return []
 objective_kind=condition.get('kind')
 if objective_kind!='battle-win':return []
 linked=linked_enemy_mission(condition.get('link'))
 has_mission_link=bool(re.search(r'(?:^|[?&])element_id=',str(condition.get('link') or '')))
 if has_mission_link and not linked:return []
 rows=[]
 for raw in session._initial.get(62,[]):
  status=decode(raw);identifier=first(status,1,b'');key=mission_key(decode(identifier));mission=MISSIONS.get(key)
  if first(status,2)!=7 or not mission or not mission.get('grind') or mission.get('conditionalCost') or mission.get('cap') or mission.get('cooldown'):continue
  if mission.get('campaign') not in ('C01L','C01D','C01H','C01SP','C01MB'):continue
  if linked and key!=linked:continue
  costs=mission.get('cost',[])
  if len(costs)!=1:continue
  cost=costs[0];energy_kind=ENERGY_IDS.get(cost.get('id'));amount=cost.get('minQuantity',0)
  if cost.get('type')!=8 or energy_kind not in (1,3,5,6) or type(amount)!=int or amount<=0 or cost.get('maxQuantity')!=amount:continue
  available=energy(profile,energy_kind)
  if available<amount:continue
  rows.append(dict(id=key,identifier=identifier,energyType=energy_kind,cost=amount,energyAvailable=available))
 return sorted(rows,key=lambda row:(-(row['energyAvailable']//row['cost']),row['cost'],row['id']))

def simulate_generic_battle(session,profile,row,totals,maximum,probe=None):
 """Use native SIMs only when the objective can be verified from server state."""
 options=generic_sim_options(session,profile,row)
 if not options:
  if row.get('kind')=='enemy-defeat':reason='Native SIM does not advance enemy-defeat counters; waiting for the turn-by-turn battle simulator, no battle request was sent'
  elif re.search(r'(?:^|[?&])element_id=',str(row.get('link') or '')):reason='The exact linked quest mission is not available as an already three-starred SIM; no substitute battle was used'
  else:reason='No already three-starred campaign node has energy for a native SIM; no refill or battle request was sent'
  if probe:
   try:profile=account_snapshot(session);profile['_campaignEnemyCatalogue']=getattr(session,'_campaign_enemy_catalogue',{})
   except Exception:return profile,dict(status='unverified',reason='Route was checked, but the final account snapshot could not confirm its energy cost',routeProbe=probe),False
  diagnostics=[]
  if row.get('kind')=='enemy-defeat':
   catalogue=profile.get('_campaignEnemyCatalogue') or {}
   for raw in session._initial.get(62,[]):
    native=decode(raw);identifier=first(native,1,b'');key=mission_key(decode(identifier))
    if key not in set(row.get('enemyMissionCandidates') or []):continue
    mission=MISSIONS.get(key,{});composition=catalogue.get(key) or {};wanted=row.get('enemyCategory')
    matching=[unit.get('name') or unit.get('base') for unit in composition.get('units',[]) if enemy_category_matches(unit.get('categories'),wanted)]
    cost=(mission.get('cost') or [{}])[0]
    diagnostics.append(dict(mission=key,storedProgress=first(native,2),grind=bool(mission.get('grind')),difficulty=mission.get('difficulty'),campaign=mission.get('campaign'),cataloguePresent=bool(composition),matchingEnemies=matching,energyType=ENERGY_IDS.get(cost.get('id')),energyCost=cost.get('minQuantity'),energyAvailable=energy(profile,ENERGY_IDS.get(cost.get('id'),-1)),simTickets=balance(profile,15)))
  return profile,dict(status='blocked',reason=reason,routeDiagnostics=diagnostics,routeProbe=probe),False
 option=next((candidate for candidate in options if probe and candidate['id']==probe['mission']),options[0])
 before_crystals=balance(profile,2);before_tickets=balance(profile,15);before_energy=energy(profile,option['energyType']);account=profile.get('allyCode')
 verified=getattr(session,'_quest_generic_sim_verified',set());key=(str(account or ''),option['id'])
 # Use the same bounded native-SIM batch as supported daily objectives after
 # the first one-battle server check. Quest state is refreshed once per batch.
 count=min(20,before_energy//option['cost'],before_tickets,maximum)
 if row.get('kind')=='battle-win':count=min(count,max(1,row['remaining']))
 if key not in verified:count=min(count,1)
 if count<1:
  if probe:
   try:profile=account_snapshot(session);profile['_campaignEnemyCatalogue']=getattr(session,'_campaign_enemy_catalogue',{})
   except Exception:return profile,dict(status='unverified',mission=option['id'],reason='Route was checked, but the final account snapshot could not confirm its energy cost',routeProbe=probe),False
  return profile,dict(status='blocked',mission=option['id'],reason='No SIM tickets or energy remain; no request was sent',routeProbe=probe),False
 request=field(1,field(1,option['identifier'])+field(2,count))+field(2,1)
 local_snapshot=getattr(session,'_smart_snapshot',None)
 if local_snapshot is not None and local_snapshot.end_only:local_snapshot.quest_expectation={row['id']:count}
 try:
  response=session.rpc('BattleRpc','RedeemGrindTicketsMulti',request)
  totals.receive({1:response.get(2,[])})
  profile=account_snapshot(session);profile['_campaignEnemyCatalogue']=getattr(session,'_campaign_enemy_catalogue',{})
 except RpcError as failure:
  if probe:
   try:profile=account_snapshot(session);profile['_campaignEnemyCatalogue']=getattr(session,'_campaign_enemy_catalogue',{})
   except Exception:return profile,dict(status='unverified',mission=option['id'],reason='SIM was declined after the route check; its energy cost is unverified, stopped without retrying',routeProbe=probe),False
  return profile,dict(status='server-declined',mission=option['id'],reason=f'Native SIM was declined (server code {failure.code}); stopped without retrying',routeProbe=probe),False
 except Exception as failure:
  if probe:
   try:profile=account_snapshot(session);profile['_campaignEnemyCatalogue']=getattr(session,'_campaign_enemy_catalogue',{})
   except Exception:return profile,dict(status='unverified',mission=option['id'],reason='SIM failed after the route check; its energy cost is unverified, stopped without retrying',routeProbe=probe),False
  return profile,dict(status='unverified',mission=option['id'],reason=f'Native SIM result could not be confirmed ({type(failure).__name__}); stopped without retrying',routeProbe=probe),False
 state=next((decode(raw) for raw in session._initial.get(21,[]) if text(decode(raw),1)==row['id']),None)
 current=first(state,2) if state else row['current'];claimed=bool(first(state,4)) if state else False
 advanced=current>row['current'] or claimed
 ticket_debit=before_tickets-balance(profile,15);crystal_debit=before_crystals-balance(profile,2)
 if account and profile.get('allyCode')!=account:reason='Account identity changed after the native SIM; stopped without retrying'
 elif crystal_debit>0:reason='Native SIM unexpectedly spent crystals; stopped without retrying'
 elif ticket_debit!=count:reason=f'Native SIM ticket debit did not match the {count} requested battle(s); stopped without retrying'
 elif before_energy-energy(profile,option['energyType'])<option['cost']*count-1 or before_energy-energy(profile,option['energyType'])>option['cost']*count:reason='Native SIM energy debit did not match the requested battle count; stopped without retrying'
 elif probe and probe['energyBefore']-energy(profile,probe['energyType'])<probe['energyCost']+option['cost']*count-1:reason='Combined route-check and SIM energy debit did not match the native request costs; stopped without retrying'
 elif probe and probe['energyBefore']-energy(profile,probe['energyType'])>probe['energyCost']+option['cost']*count:reason='Combined route-check and SIM energy debit exceeded the native request costs; stopped without retrying'
 elif not advanced:reason='The server SIM produced no saved quest progress; paused without repeating it'
 else:reason=None
 if advanced and not reason:
  verified.add(key);session._quest_generic_sim_verified=verified
 result=dict(status='progress verified' if advanced and not reason else 'unverified' if advanced else 'no quest progress',mission=option['id'],simCount=count,energyType=option['energyType'],energyBefore=probe['energyBefore'] if probe else before_energy,energyAfter=energy(profile,option['energyType']),energySpent=max(0,(probe['energyBefore'] if probe else before_energy)-energy(profile,option['energyType'])),simEnergySpent=max(0,before_energy-energy(profile,option['energyType'])),ticketsSpent=ticket_debit,crystalsSpent=max(0,crystal_debit),before=row['current'],current=current,target=row['target'],method='native RedeemGrindTicketsMulti; server quest state checked after bounded SIM batch',enemyUnits=option.get('enemyUnits',[]),routeProbe=probe,reason=reason)
 if reason:result['status']='unverified' if advanced else 'blocked'
 return profile,result,advanced and not reason

def execution_priority(row):
 """Order native-server SIM work ahead of objectives needing live combat."""
 kind=row.get('kind')
 if kind=='battle-win':return 0
 if kind=='enemy-defeat':return 1 if not row.get('enemyCompositionUnverified') else 2
 if kind=='enemy-and-squad':return 3 if not row.get('enemyCompositionUnverified') else 4
 if kind in ('squad-win','squad-minimum','squad-shape','full-squad'):return 5
 if kind in ('ability-use','effect-attempt','buff-gain','damage','kills'):return 6
 return 7

@energy_refills.configured
def run(session,payload,progress,enrich_result=True):
 if set(payload)-({'maxBattles','questId','crystalLimit'}|energy_refills.KEYS):raise ValueError('Unknown quest battle option')
 quest_id=payload.get('questId')
 if quest_id is not None and (not isinstance(quest_id,str) or not 1<=len(quest_id)<=300):raise ValueError('Choose a valid quest')
 maximum=payload.get('maxBattles',20)
 budget=payload.get('crystalLimit',0)
 if type(budget)!=int or not 0<=budget<=100000:raise ValueError('Choose a valid quest battle crystal limit')
 if type(maximum)!=int or not 1<=maximum<=100:raise ValueError('Choose 1–100 objective battles')
 profile=account_snapshot(session);profile['_campaignEnemyCatalogue']=getattr(session,'_campaign_enemy_catalogue',{});paused=getattr(session,'_quest_paused',{});session._quest_paused=paused;results=[];seen=set();failed_this_run=failed_in_current_run(session);totals=RewardTotals();error=None;spent=0;battles=0;verified_yields={}
 import grand_arena_quests
 if grand_arena_quests.pending(session,profile,quest_id):
  profile,gac_result=grand_arena_quests.run(session,profile,maximum,quest_id,progress);results.extend(gac_result['results']);battles+=gac_result['battles'];error=gac_result.get('error');totals.restore(gac_result)
 while battles<maximum and not error:
  import live_controls
  profile=live_controls.boundary(session,profile)
  profile['_campaignEnemyCatalogue']=getattr(session,'_campaign_enemy_catalogue',{})
  rows=conditions(session._initial,profile);eligible=[q for q in rows if q['available'] and q['id'] not in seen and q['id'] not in failed_this_run and (quest_id is None or q['id']==quest_id) and (quest_id is not None or paused.get(q['id'])!=(failure_stamp(profile,q),int(profile['serverTime']//900)))];row=min(eligible,key=lambda q:(execution_priority(q),q['remaining'])) if eligible else None
  if not row:break
  seen.add(row['id']);targets=shared_targets(row,eligible) if quest_id is None else [row]
  if row['kind']=='battle-win':
   emit('Generic battle quest · using verified native server SIMs on an already three-starred node')
   profile,result,advanced=simulate_generic_battle(session,profile,row,totals,maximum-battles)
   results.append(dict(activity=row['description'],questId=row['id'],**result))
   if result.get('simCount'):battles+=result['simCount']
   if not advanced:
    if result.get('simCount'):failed_this_run.add(row['id'])
    paused[row['id']]=(failure_stamp(profile,row),int(profile['serverTime']//900))
    emit(row['description']+': '+(result.get('reason') or 'progress was not confirmed')+'; no repeat sent','warning')
    continue
   paused.pop(row['id'],None)
   try:
    import quest_history
    quest_history.note_battle(session,row,dict(id=result.get('mission'),method='native SIM'))
   except Exception:pass
   emit(f"{row['description']}: {result['before']} → {result['current']} verified via native SIM",'success')
   if result['current']<result['target']:seen.discard(row['id'])
   progress(dict(current=row['description'],results=list(results),running=True,**totals.snapshot()))
   continue
  plan=battle_plan(session,profile,row,targets[1:])
  while not plan and len(targets)>1:
   targets.pop();plan=battle_plan(session,profile,row,targets[1:])
  if not plan and energy_refills.enabled():
   candidate=battle_plan(session,profile,row,targets[1:],require_energy=False,refill_budget=max(0,budget-spent))
   if candidate:
    profile,funding=energy_refills.refill(session,profile,candidate['energyType'],candidate['cost'],max(0,budget-spent));spent+=funding['spent']
    if funding['error']:error=funding['error'];break
    if funding['reason']:results.append(dict(activity=row['description'],status='blocked',reason=funding['reason']));continue
    plan=battle_plan(session,profile,row,targets[1:])
  if not plan:results.append(dict(activity=row['description'],status='blocked',reason='No affordable cleared campaign and eligible squad'));continue
  phase='battle entry'
  emit('Quest battle: '+row['description']+(f' · sharing squad with {len(targets)-1} other objectives' if len(targets)>1 else ''))
  progress(dict(current=row['description'],results=list(results),running=True,**totals.snapshot()))
  batch_completed=0;local_snapshot=getattr(session,'_smart_snapshot',None)
  try:
   batch_count=verified_repeat_count(targets,plan,verified_yields,energy(profile,plan.get('energyType',0)),maximum-battles)
   if local_snapshot is not None:local_snapshot.expect_quest_progress(targets,plan,verified_yields)
   submitted_defeats={}
   if batch_count>1:emit(f'Quest repeat batch · {batch_count} battles on {plan["id"]} · one verification refresh')
   for batch_index in range(batch_count):
    phase='battle entry'
    response=session.rpc('BattleRpc','BattleStart',field(1,plan['identifier'])+field(4,plan['squad'])+field(7,1));data=first(response,1,b'')
    if not data:raise RuntimeError('Objective battle entry returned no data')
    battles+=1
    # Use the actual entry packet to count matching enemy categories when
    # present. Preserve the established criteria path when metadata is absent.
    if any(t['kind'] in ('enemy-defeat','enemy-and-squad') for t in targets):
     from campaigns import _capture_enemy_composition
     composition=_capture_enemy_composition(session,plan['id'],MISSIONS.get(plan['id'],{}).get('campaign','unknown'),plan['squad'])
     if composition:
      targets=[with_enemy_composition(t,composition) for t in targets]
    phase='battle criteria submission'
    criteria=combined_stats(targets,plan['squad'])
    per_battle_defeats={text(decode(value),1):first(decode(value),2) for value in decode(criteria).get(8,[])}
    for tag,count in per_battle_defeats.items():submitted_defeats[tag]=submitted_defeats.get(tag,0)+count
    for target in targets:
     if target['kind'] in ('enemy-defeat','enemy-and-squad'):
      if 'nativeEnemyTotal' in target:emit(f"{target['description']}: reporting {target['nativeEnemyTotal']} defeated enemies with their native categories on {plan['id']}")
      else:emit(f"{target['description']}: submitting {sum(per_battle_defeats.get(tag,0) for tag in enemy_tags(target))} enemy defeats on {plan['id']}")
    stars=3 if any(t.get('shapeRule') in ('no-loss','mixed-alignment','unit-survive') for t in targets) else 1
    survivor_squad=plan['squad'] if any(t.get('shapeRule') in ('no-loss','mixed-alignment','unit-survive') for t in targets) else None
    response=session.rpc('BattleRpc','BattleFinish',win_payload(data,stars=stars,surviving_squad=survivor_squad)+field(10,criteria));totals.receive(response)
    batch_completed+=1
   profile=account_snapshot(session);profile['_campaignEnemyCatalogue']=getattr(session,'_campaign_enemy_catalogue',{})
   states={text(decode(r),1):decode(r) for r in session._initial.get(21,[])}
   for target in targets:
    state=states.get(target['id'],{});after=dict(current=first(state,2),target=first(state,3),claimed=bool(first(state,4)));advanced=bool(state) and (after['current']>target['current'] or after['claimed'])
    projected=bool(profile.get('pendingReconciliation'))
    results.append(dict(activity=target['description'],questId=target['id'],status=('progress projected' if projected else 'progress verified') if advanced else 'no quest progress',current=after['current'],before=target['current'],method='client-reported battle criteria',mission=plan['id'],submittedEnemyDefeats=sum(submitted_defeats.get(tag,0) for tag in enemy_tags(target)),sharedBattle=len(targets)>1,batchBattles=batch_completed))
    emit(target['description']+f": {target['current']} → {after['current']}"+((' locally updated; final account check pending' if projected else ' verified') if advanced else ' (no progress); paused for the rest of this run'),'success' if advanced else 'warning')
    if advanced:
     key=(target['id'],plan['id'],plan['squad']);delta=after['current']-target['current']
     expected=min(target['remaining'],verified_yields.get(key,delta)*batch_completed)
     if batch_completed>1 and delta<expected:verified_yields.pop(key,None)
     else:verified_yields[key]=max(1,delta//batch_completed)
     paused.pop(target['id'],None)
     try:
      import quest_history
      quest_history.note_battle(session,target,plan)
     except Exception:pass
     if after['current']<after['target']:seen.discard(target['id'])
    elif not advanced:
     seen.add(target['id']);failed_this_run.add(target['id']);paused[target['id']]=(failure_stamp(profile,target),int(profile['serverTime']//900))
  except RpcError as failure:
   failed_this_run.update(t['id'] for t in targets)
   paused[row['id']]=(failure_stamp(profile,row),int(profile['serverTime']//900))
   results.append(dict(activity=row['description'],status='server-declined',reason=f'{phase}: server code {failure.code}',mission=plan['id']))
   if phase!='battle entry' or batch_completed:
    profile=account_snapshot(session)
    error='Objective battle batch could not be confirmed; stopped without retrying';break
  except Exception as failure:
   failed_this_run.update(t['id'] for t in targets)
   if batch_completed:
    try:profile=account_snapshot(session)
    except Exception:pass
   error=f'Quest battle could not be confirmed; stopped without retrying ({type(failure).__name__})'
   from rpc_diagnostics import failure_context
   results.append(dict(activity=row['description'],questId=row['id'],status='battle-unconfirmed',reason=f'{phase}: {type(failure).__name__}; no retry was sent',mission=plan['id'],failurePhase=phase,exceptionType=type(failure).__name__,before=row['current'],**failure_context(failure)))
   emit(f"{row['description']}: stopped after an unconfirmed {phase} ({type(failure).__name__}); no retry sent",'warning')
   break
  finally:
   if local_snapshot is not None:local_snapshot.quest_expectation={}
  progress(dict(results=list(results),running=True,**totals.snapshot()))
 remaining=conditions(session._initial,profile)
 for row in remaining:
  if not row['available'] and (quest_id is None or quest_id==row['id']):
   status='handled by Era Arena' if str(row.get('reason') or '').startswith('Requires an active-Era battle') else 'handled by Grand Arena' if row['kind']=='manual-gac' and (row.get('gacRequirement') or {}).get('supported') else 'official battle required' if row['kind'] in ('manual-effect','manual-gac') else 'blocked'
   results.append(dict(activity=row['description'],questId=row['id'],status=status,reason=row['reason'],before=row['current'],current=row['current']))
   emit(row['description']+': '+status+' — '+row['reason'],'info' if status in ('official battle required','handled by Era Arena','handled by Grand Arena') else 'warning')
 return (finish_snapshot(session,profile) if enrich_result else profile),dict(results=results,conditions=public_conditions(remaining),battles=battles,crystalsSpent=spent,crystalLimit=budget,running=False,error=error,**totals.snapshot())
