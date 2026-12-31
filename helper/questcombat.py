from protocol import account_snapshot,finish_snapshot
"""Read-only objective planning. Combat reports require actual observed gameplay."""
import gzip,json,re
from pathlib import Path
from protocol import decode,first,text,field,RpcError
from objectives import overview
from events import event_squad,entry_limit,legacy_entry
from campaigns import ENTRY
from activities import MISSIONS,mission_key,ENERGY_IDS
from farming import energy
from battles import win_payload,retreat_payload
from rewards import RewardTotals
from operation_log import emit
from quest_requirements import collected,collection_totals
import quest_blocker_cache,campaign_enemies,character_quest_battles,combat_checkpoints,energy_refills
import quest_counter_evidence,bounty_contracts
from functools import lru_cache
with gzip.open(Path(__file__).with_name('quest-combat-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
with gzip.open(Path(__file__).with_name('questcombat-effect-abilities.json.gz'),'rt',encoding='utf8') as f:EFFECT_ABILITIES=json.load(f)
NAMES={m['name'].lower():base for base,m in DATA['units'].items()}
ANY_ABILITY_TAGS={tag for rows in DATA['abilities'].values() for ability in rows for tag in ability.get('tags',[]) if tag.startswith('any_active_ability_')}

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

GROUPS={'rogue one unit':('affiliation_rogue_one',),'rebel admiral':('affiliation_rebeladmiral',),'imperial droid':('affiliation_empire','species_droid'),'rebel fighters':('affiliation_rebelfighter',),'mercenaries':('profession_mercenary',),'kx-series droid':('selftag_k2so','selftag_kxsecuritydroid'),'xx-series droid':('selftag_k2so','selftag_kxsecuritydroid'),'light side droid':('alignment_light','species_droid'),'version of leia':('affiliation_leias',)}
ENEMY_GROUPS={'imperialstormtrooper':'gac_impstormtroopers'}
UNIT_VERSION_BASES={
 'the mandalorian':('THEMANDALORIAN','THEMANDALORIANBESKARARMOR','GLMANDOGROGU'),
 'leia organa':('BOUSHH','GLLEIA','HOTHLEIA','LEIAJEDITRAINING','PRINCESSLEIA'),
 'boba fett':('BOBAFETT','BOBAFETTSCION'),
}
ENEMY_ALIGNMENTS={'dark side enemies':'alignment_dark','light side enemies':'alignment_light'}
GROUP_PREFIXES=('affiliation_','profession_','species_','quest_','unaligned_force_user')

def enemy_label_text(label):
 return re.sub(r'\s+(?:enemy|enemies)\.?$','',label.strip(),flags=re.I)

def campaign_enemy_group(label):
 """Resolve campaign enemy labels without changing PvP/GAC category aliases."""
 label=enemy_label_text(label)
 wanted=normalized_group(label)
 aliases={
  'imperialstormtrooper':'gac_impstormtroopers',
  'b1battledroid':'selftag_b1battledroid_shared',
 }
 return aliases.get(wanted) or catalogue_group(label)

def enemy_category_matches(categories,wanted):
 """Match a quest category to categories on a server-returned enemy unit."""
 if not wanted:return False
 values=set(categories or ())
 if wanted in values:return True
 equivalent={
  'gac_impstormtroopers':{'quest_stormtrooper'},
  'selftag_b1battledroid_shared':{'selftag_b1battledroidv2'},
 }
 return bool(values & equivalent.get(wanted,set()))

def enemy_missions(catalogue,wanted):
 return sorted(key for key,entry in catalogue.items() if enemy_category_matches(entry.get('categories'),wanted))

def cached_enemy_mission(profile,wanted):
 catalogue=profile.get('_campaignEnemyCatalogue') or {}
 keys=enemy_missions(catalogue,wanted)
 return (keys[0],catalogue[keys[0]]) if keys else (None,None)

@lru_cache(maxsize=1)
def shard_requirements():
 from unlocks import UNITS
 return {unit['base']:item['minQuantity'] for unit in UNITS for item in unit['ingredients']
         if item.get('id')=='unitshard_'+unit['base'] and item.get('type')==7
         and item.get('minQuantity')==item.get('maxQuantity') and item.get('minQuantity',0)>0}

def closest_unlock(bases,collection_count):
 needs=shard_requirements()
 options=[]
 for base in sorted(set(bases)):
  if base not in needs:continue
  have=collection_count(base);needed=needs[base]
  options.append((max(0,needed-have),-have,base))
 if not options:return None
 missing,negative,base=min(options)
 return dict(base=base,name=DATA['units'].get(base,{}).get('name',base),shards=-negative,required=needs[base],missing=missing)


def normalized_group(label):
 label=re.sub(r'^(?:any |a |an )','',label.lower().strip())
 label=re.sub(r'\b(?:characters?|units?|members?|faction)\b',' ',label)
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
  'kxseriesdroid':'affiliation_KX_droid',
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
 priority={'affiliation_':0,'species_':1,'profession_':2,'unaligned_force_user':3,'quest_':4}
 return min(set(matches),key=lambda row:(priority.get(row[1],9),row[0]))[0] if matches else None

def group_units(label,owned=None):
 label=label.lower().strip().rstrip('.');label=re.sub(r'^(?:any |a |an )','',label)
 # The live catalogue has used both self-tags and the KX affiliation for this
 # family. Keep the native two-member alias stable so an owned K2SO is never
 # lost merely because one metadata revision omitted a category tag.
 if normalized_group(label) in ('kxseriesdroid','xxseriesdroid'):
  source=owned if owned is not None else DATA['units']
  return [base for base in ('K2SO','KXSECURITYDROID') if base in source and base in DATA['units']],None
 tags=GROUPS.get(label)
 if label.startswith('rebel trooper'):
  from events import UNITS
  tag='affiliation_rebeltrooper'
  candidates=[b for b in (owned if owned is not None else DATA['units']) if UNITS.get(b,{}).get('type')==1 and tag in UNITS[b].get('categories',[])]
  return sorted(candidates),tag
 if not tags:
  tag=catalogue_group(label)
  if not tag:return [],None
  tags=(tag,)
 def matches(base):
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

def conditions(initial,profile,*,observed=None):
 owned={u['definition'] for u in profile.get('roster',[])};rows=[]
 catalogue=campaign_enemies.catalogue(initial,profile) if observed is None else observed
 # Partial catalogue queries omit account/mission state. A full account preview
 # must distinguish meeting the roster requirement from having a cleared node.
 has_campaign=None
 if 'liveBattles' in profile or 62 in initial:
  has_campaign=False
  for raw in initial.get(62,[]):
   state=decode(raw)
   if first(state,2)!=7:continue
   key=mission_key(decode(first(state,1,b'')))
   if key in ENTRY and MISSIONS.get(key,{}).get('campaign') in campaign_enemies.CAMPAIGNS:
    has_campaign=True;break
 totals=None
 def collection_count(base):
  nonlocal totals
  if totals is None:totals=collection_totals(decode(first(initial,5,b'')))
  return collected(initial,base,totals=totals)
 for q in candidates(initial,profile):
  if q['claimed'] or q['ready'] or q['target']<=q['current'] or q['target']<=0:continue
  enemy_nodes=[];enemy_hint=None;unlock_bases=[];eligibility=None;needs_enemy_observation=False
  desc=re.sub(r'\[[^\]]*\]','',q['description']).strip();kind=None;base=None;tag=None;reason=None;group_category=None;required_bases=[];category=None;enemy_category=None;enemy_mission=None;player_category=None;battle_campaign=None;shape_rule=None;exclude_category=None;exclude_categories=[];category_requirements=[];maximum_squad_size=None;minimum_unit_rarity=None;contract_proof=None
  # Character objectives are emitted with both “Win ... with” and
  # “Complete the battle with” wording.  Keep both forms on the same native
  # squad-selection path so the named unit/category remains mandatory.
  match=re.fullmatch(r'(?:Win|Complete) (?:(?:(?:a|the) battle|\d+ battles) )?with (.+?) (?:on|in) (?:your |the )?squad(?: \(.*\))?\.?',desc,re.I)
  present_match=re.fullmatch(r'Win with (.+?) present\.?',desc,re.I)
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
  unit_abilities=re.fullmatch(r"Use (.+?)[’']s abilities \d+ times(?: in battle)?\.?",desc,re.I)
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
  # Native quest text uses both “... with X present” and the shorter
  # “... with X” form (for example, “Defeat 10 Stormtroopers with Ewoks”).
  # Treat both as the same combined enemy/squad objective so the enemy must
  # come from a server-proven campaign composition and the squad keeps the
  # required native unit/category rule.
  enemy_and_squad=re.fullmatch(r'Defeat \d+ (.+?) with (?:any version of )?(.+?)(?: present| in your squad)?\.?',desc,re.I)
  # Grand Arena achievements use a separate PvP criteria stream.  They must
  # never be sent through the ordinary campaign BattleStart/BattleFinish
  # path: that can consume energy while leaving the achievement unchanged.
  # The scalar criteria listed here are admitted by the native GAC route;
  # other combat-shaped GAC rows remain explicit official-only blockers.
  # Keep them visible as an explicit official-battle requirement until the
  # native GAC battle transport and result schema are captured.
  gac_condition=re.fullmatch(r'(?:Inflict \d+ debuffs|Gain \d+ bonus moves or assists|Remove Turn Meter \d+ times|(?:Complete|Win) the battle after scoring at least \d+ critical hits|Win after scoring \d+ critical hits in a row during ally turns|Complete the battle after attacking out of turn \d+ or more times|Win after evading \d+ attacks|Win after defeating \d+ enemies in the same turn|(?:Stun|Daze) enemies \d+ times|Dispel allies \d+ times|Gain (?:Protection Up|Retribution|Unique buffs) \d+ times) in Grand Arena\.?',desc,re.I)
  # GAC has many rotating feat phrasings, including squad composition,
  # offense, territory and ability variants.  Until the native PvP battle
  # transport/result schema is captured, guard every combat-shaped GAC row so
  # it cannot be sent through the ordinary campaign BattleStart/BattleFinish
  # path or disappear as an unclassified condition.
  gac_combat=re.search(r'\bGrand Arena\b',desc,re.I) and re.search(r'\b(?:attempt|inflict|gain|remove|stun|daze|dispel|win|defeat|attack|play|enter|conquer|revive|clear|use)\b',desc,re.I)
  if gac_condition or gac_combat:
   from grand_arena_quests import requirement
   from gac_quest_requirements import blocked_reason
   kind='manual-gac';gac_requirement=requirement(desc,owned)
   reason=('Grand Arena battle execution: handled by quest attacks; requires a joined attack phase and available locked-roster units' if gac_requirement and gac_requirement.get('supported') else blocked_reason(gac_requirement))
   if gac_requirement and gac_requirement.get('unitDefinition') and not gac_requirement.get('owned'):reason=f"Requires an unlocked {gac_requirement['unitName']} in the attacking squad; Grand Arena battle execution will skip this quest until eligible"
  elif re.fullmatch(r'Complete Tier \d+ of (?:the )?.+? Marquee Event\.?',desc,re.I):
   kind='marquee-tier';reason='Check the named Marquee tier under Events. A cleared, SIM-eligible tier is required for a replay.'
  elif re.fullmatch(r'Complete \d+ Marquee battles\.?',desc,re.I):
   kind='marquee';reason='Handled by Events while an eligible Marquee is open. Repeats require saved quest progress.'
  elif re.fullmatch(r'Slice (?:a |\d+ )?Rarity \d+ Tier [A-Z] mods? to Tier [A-Z]\.?',desc,re.I):
   kind='mod-slice';reason='Check the mod slicing task and the required mod tier and materials.'
  elif re.fullmatch(r'Complete \d+ Bounty Hunter Contracts?\.?',desc,re.I):
   # Only the native Boba contract/payout graph is admitted. Other leaders'
   # team-wide payout markers do not prove a count of completed contracts.
   kind='bounty-contract';base='BOBAFETT';required_bases=[base]
   tag='contract_complete';player_category='profession_bountyhunter'
   contract_proof=bounty_contracts.plan(initial)
   if not contract_proof.get('eligible'):reason=contract_proof['reason']
  elif generic_battle:
   kind='battle-win';base=next(iter(sorted(owned)),None);required_bases=[base] if base else []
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
   reason='Survival of both alignments is not yet verified by the native battle result'
   if not any('alignment_light' in DATA['units'].get(b,{}).get('categories',[]) for b in owned) or not any('alignment_dark' in DATA['units'].get(b,{}).get('categories',[]) for b in owned):reason='Requires at least one unlocked Light Side and Dark Side character'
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
    shape_rule='no-loss';reason='No-loss survival is not yet verified by the native battle result'
   elif undersized:shape_rule='undersized';maximum_squad_size=4
   elif no_role:
    shape_rule='exclude-role';exclude_category={'tank':'role_tank','tanks':'role_tank','attacker':'role_attacker','attackers':'role_attacker','support':'role_support','supports':'role_support'}[no_role[1].lower()]
   else:
    shape_rule='only-alignment';category={'light side':'alignment_light','dark side':'alignment_dark'}[only_alignment[1].lower()];battle_campaign='C01L' if category=='alignment_light' else 'C01D'
    eligible=[candidate for candidate in sorted(owned) if category in DATA['units'].get(candidate,{}).get('categories',[])]
    base=eligible[0] if eligible else None;required_bases=[base] if base else []
    if not base:reason=f'Requires an unlocked {only_alignment[1]} character'
  elif only_character:
   label=only_character[1].strip();base=resolve_unit(label);kind='squad-shape';shape_rule='exact-squad';required_bases=[base] if base else []
   maximum_squad_size=1
   if not base:reason=f'Required character is not present in the unit catalogue: {label}'
   elif base not in owned:reason=f'Required character is not unlocked: {DATA["units"].get(base,{}).get("name",base)}'
  elif minimum_group:
   count={'one':1,'two':2,'three':3,'four':4,'five':5}.get(minimum_group[1].lower())
   count=int(minimum_group[1]) if count is None else count
   group=minimum_group[2];kind='squad-minimum';all_bases,group_category=group_units(group);owned_bases,_=group_units(group,owned)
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
  elif match or present_match:
   kind='squad-win';label=match[1] if match else present_match[1]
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
     base,group_category=group_unit(label,owned)
     if group_category is None and normalized_group(label) in ('kxseriesdroid','xxseriesdroid'):
      # The catalogue represents these two labels as an OR over the legacy
      # K2SO and KX-security-droid tags.  Keep both native categories so the
      # selector accepts either member.
      group_category=('selftag_k2so','selftag_kxsecuritydroid')
     if base is None and group_category:
      shape_rule='category-minimum';category_requirements=[(group_category,1)]
      all_bases,_=group_units(label)
      unlock_bases=all_bases
      if all_bases:
       if normalized_group(label) in ('kxseriesdroid','xxseriesdroid'):
        reason='Requires an unlocked K-2SO or KX Security Droid';unlock_bases=all_bases
       else:reason='Requires an unlocked member of '+re.sub(r'^(?:any |an? )','',label,flags=re.I)
      else:
       reason=f'Native unit category metadata is unavailable for {label}'
    if base is None and not reason:
     all_bases,_=group_units(label)
     unlock_bases=all_bases
     reason=('Requires an unlocked '+re.sub(r'^(?:any |an? )','',label,flags=re.I)+' character'
             if all_bases else 'Required squad group is not supported: '+label)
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
   name=ability[1].lower()
   if q.get('characterQuest',{}).get('base')=='GENERALMERRICK' and name=='twenty four and counting':
    name='twenty-four and counting'
   matches=DATA['abilities'].get(name,[])
   if q.get('characterQuest'):matches=[a for a in matches if a['unit']==q['characterQuest']['base']]
   choice=next((a for a in matches if a['unit'] in owned and a['tags']),None)
   if choice:kind='ability-use';base=choice['unit'];tag=choice['ability'] if choice['ability'] in choice['tags'] else choice['tags'][0]
   else:kind='ability-use';reason='Required ability or its owner is not available'
  elif damage:kind='damage';base=resolve_unit(damage[1].strip())
  elif kills:
   kind='kills';base=resolve_unit(kills[1].strip())
   if not base:base,group_category=group_unit(kills[1],owned)
  elif battle_effect or effect or effect_count_first or effect_at_least or effect_or_gain or direct_effect:
   label=(battle_effect[1] if battle_effect else effect[1] if effect else effect_count_first[1] if effect_count_first else effect_at_least[1] if effect_at_least else effect_or_gain[1] if effect_or_gain else direct_effect[1]).lower()
   label=re.sub(r'^stacks? of\s+','',label)
   label=re.sub(r'\s+effects? on enemies(?: with an ability)?$','',label)
   label=re.sub(r'\s+stacks?$','',label)
   if label in ('healing immunity','armor shred'):
    kind='effect-attempt';tag='health_recovery_immunity' if label=='healing immunity' else 'armorshred_effect'
    choice=next((a for a in DATA.get('effectAbilities',[]) if a['unit'] in owned and a.get('effect')==tag),None)
    if choice:base=choice['unit']
    else:reason=f'No unlocked character with a verified {label} ability'
   else:
    tag,preferred=effect_counter(label)
    if tag:
     kind='effect-attempt';choices=EFFECT_ABILITIES.get(tag,[])
     choice=next((a for preferred_base in preferred for a in choices if a['unit']==preferred_base and a['unit'] in owned),None)
     choice=choice or next((a for a in choices if a['unit'] in owned),None)
     if choice:base=choice['unit']
     else:
      reason=f'No unlocked character with a native {label} effect'
      unlock_bases=[a['unit'] for a in choices]
    else:kind='unsupported-effect';reason=f'No verified native battle counter is mapped for {label}'
  elif battle_buff or buff or buff_count_first:
   label=battle_buff[1] if battle_buff else buff[1] if buff else buff_count_first[1]
   tag,preferred=effect_counter(label)
   if tag:
    kind='buff-gain';choices=EFFECT_ABILITIES.get(tag,[])
    choice=next((a for preferred_base in preferred for a in choices if a['unit']==preferred_base and a['unit'] in owned),None)
    choice=choice or next((a for a in choices if a['unit'] in owned),None)
    if choice:base=choice['unit']
    else:reason=f'No unlocked character with a native {label} effect'
   else:kind='unsupported-effect';reason=f'No verified native buff counter is mapped for {label}'
  elif expose:
   tag,preferred=effect_counter('Expose');kind='effect-attempt'
   choice=next((a for a in EFFECT_ABILITIES.get(tag or '',[]) if a['unit'] in owned),None)
   if choice:base=choice['unit']
   else:reason='No unlocked character with a native Expose effect'
  elif enemy_and_squad:
   kind='enemy-and-squad';enemy_label=enemy_and_squad[1].lower().strip();member_label=enemy_and_squad[2].lower().strip()
   enemy_category=ENEMY_GROUPS.get(normalized_group(enemy_label_text(enemy_label))) or catalogue_group(enemy_label_text(enemy_label)) or campaign_enemy_group(enemy_label)
   campaign_category=campaign_enemy_group(enemy_label) or enemy_category
   version_bases=UNIT_VERSION_BASES.get(member_label);member_category=None
   if version_bases:
    alternatives=[b for b in version_bases if b in DATA['units']]
   else:
    exact=resolve_unit(member_label);alternatives=[exact] if exact else []
    if not alternatives:
     group_bases,member_category=group_units(member_label,owned)
     if not group_bases:group_bases,member_category=group_units(member_label)
     alternatives=group_bases
   if alternatives:
    base=next((b for b in alternatives if b in owned),None)
    if base is None:base=max(alternatives,key=lambda b:(collection_count(b),b))
    required_bases=[base]
    category=member_category or next((c for c in DATA['units'].get(base,{}).get('categories',[]) if c.startswith('selftag_')),None)
    if member_category:
     shape_rule='category-minimum';category_requirements=[(member_category,1)]
    if not enemy_category:reason=f'No native enemy category is mapped for {enemy_label}'
    elif base not in owned:
     unlock_bases=alternatives
     reason=f'Requires one eligible {DATA["units"].get(base,{}).get("name",base)} variant in the squad' if len(alternatives)>1 else f'Requires {DATA["units"].get(base,{}).get("name",base)} in the squad'
    else:
     enemy_nodes=enemy_missions(catalogue,campaign_category)
     eligibility=True
     if enemy_nodes:
      enemy_mission=enemy_nodes[0];battle_campaign=catalogue[enemy_mission].get('campaign')
     else:reason=f'No verified cleared mission composition is available for {enemy_label}'
   else:reason=f'Required squad member is not present in the unit catalogue: {member_label}'
   if base:tag=enemy_category
  elif enemy_defeat:
   kind='enemy-defeat';label=enemy_defeat[1].lower().strip();enemy_category=ENEMY_ALIGNMENTS.get(label) or campaign_enemy_group(label);campaign_category=ENEMY_ALIGNMENTS.get(label) or campaign_enemy_group(label)
   if enemy_category in ('alignment_dark','alignment_light'):
    # The native campaign side determines the opposing alignment.  Keep this
    # route limited to the two alignment objectives; faction/species defeat
    # counters still need an enemy-composition proof before we can submit them.
    player_category='alignment_light' if enemy_category=='alignment_dark' else 'alignment_dark'
    battle_campaign='C01L' if enemy_category=='alignment_dark' else 'C01D'
    if not any(player_category in DATA['units'].get(base,{}).get('categories',[]) for base in owned):
     reason=f'Requires an unlocked {"Light Side" if player_category=="alignment_light" else "Dark Side"} squad'
   else:
    enemy_nodes=enemy_missions(catalogue,campaign_category or enemy_category)
    eligibility=bool(enemy_category)
    if enemy_nodes:
     enemy_mission=enemy_nodes[0];battle_campaign=catalogue[enemy_mission].get('campaign')
    else:reason=f'No verified cleared mission composition is available for {label}' if enemy_category else 'Native enemy category metadata is unavailable for '+label
  elif re.fullmatch(r'Gain .+? \d+ times\.?',desc,re.I):
   kind='buff-gain';reason='Automatic buff-gain combat objectives are not implemented; no battle progress has been verified for this objective'
  elif re.fullmatch(r'Defeat \d+ .+? with .+? present\.?',desc,re.I):
   kind='enemy-and-squad';reason='Requires both the specified enemy faction and squad member; combined enemy/squad combat objectives are not implemented'
  else:continue
  route=OFFICIAL_BATTLE_ROUTES.get(q.get('parentId',q['id']))
  if route and kind not in ('effect-attempt',):kind='manual-effect';reason='Play '+route+' Refresh your account after the battle.'
  if required_bases:
   missing=[unit for unit in required_bases if unit not in owned]
   if missing:reason=reason or 'Required character(s) not unlocked: '+', '.join(DATA['units'].get(unit,{}).get('name',unit) for unit in missing)
  if base and base not in owned:
   character_name=DATA['units'].get(base,{}).get('name',base)
   reason=reason or f'Required character is not unlocked: {character_name}'
  elif not base and kind not in ('enemy-defeat','squad-shape','squad-win','manual-gac'):reason=reason or 'Required character is not unlocked or this category objective is not supported'
  category=category or next((c for c in DATA['units'].get(base,{}).get('categories',[]) if c.startswith('selftag_')),None)
  if group_category:category=group_category
  if base and not category:
   if kind=='squad-minimum':category=(GROUPS.get(minimum_group[2].lower().strip()) or (None,))[0]
   if not category:reason='Required unit category metadata is unavailable'
  if category==('selftag_k2so','selftag_kxsecuritydroid'):category='affiliation_KX_droid'
  if kind in ('enemy-and-squad','enemy-defeat'):
   enemy_hint=campaign_enemies.hint(q.get('link'),initial)
   # A native suggestion can be inspected once through an already-cleared
   # battle entry. Its returned enemies must match before any defeat report.
   if (enemy_hint and enemy_hint.get('threeStar') is True and enemy_category
       and reason and reason.startswith('No verified cleared mission composition')):
    enemy_mission=enemy_hint['id'];enemy_nodes=[enemy_mission]
    battle_campaign=MISSIONS[enemy_mission]['campaign'];needs_enemy_observation=True;reason=None
   if enemy_hint and enemy_category and reason and not enemy_mission:
    reason+=f". The game suggests {enemy_hint['name']}. Enemy lineup unconfirmed."
  unlock_hint=closest_unlock(unlock_bases,collection_count) if unlock_bases and initial.get(5) else None
  if unlock_hint and reason:
   reason=reason.rstrip('.')+f". {unlock_hint['name']} has {unlock_hint['shards']}/{unlock_hint['required']} unlock shards."
  if not reason and (has_campaign is False or q.get('characterQuest') and has_campaign is None) and not (q.get('characterQuest') and character_quest_battles.active_era_actor(initial,base)):
   eligibility=True
   reason='A three-star campaign mission is required before checking the squad and energy.'
  # These objectives use an actual battle entry and the existing client-result
  # interface. They are never fulfilled by a SIM or an assumed local counter.
  combat_reason=reason
  missing=[r for r in q['shardRequirements'] if collection_count(r['base'])<r['quantity']]
  claim_reason=None
  if missing:
   if kind=='manual-effect':kind='unsupported-effect'
   claim_reason='Reward claim: '+'; '.join(f"Requires {r['quantity']} {DATA['units'].get(r['base'],{}).get('name',r['base'])} shards; {collection_count(r['base'])} collected" for r in missing)
  elif q.get('claimBlocked'):claim_reason='Reward claim: '+q['claimBlocked']
  reason='; '.join(r for r in (combat_reason,claim_reason) if r) or None
  mode='server-sim-eligibility-check' if kind in ('marquee','marquee-tier') else 'manual-mod-slicing' if kind=='mod-slice' else 'official-game-combat'
  rows.append(dict(id=q['id'],parentId=q.get('parentId',q['id']),description=desc,kind=kind,eligible=not combat_reason if eligibility is None else eligibility,executionMode=mode,hasClearedCampaign=has_campaign,serverCounterVerification=True,combatSimulationSupported=False,enemyMissions=enemy_nodes,suggestedMission=enemy_hint,needsEnemyObservation=needs_enemy_observation,unlockHint=unlock_hint,gacRequirement=gac_requirement if kind=='manual-gac' else None,base=base,requiredBases=required_bases or ([base] if base else []),tag=tag,category=category,enemyCategory=enemy_category,enemyMission=enemy_mission,playerCategory=player_category,battleCampaign=battle_campaign,shapeRule=shape_rule,excludeCategory=exclude_category,excludeCategories=exclude_categories,categoryRequirements=category_requirements,maximumSquadSize=maximum_squad_size,minimumUnitRarity=minimum_unit_rarity,link=q.get('link',''),remaining=q['target']-q['current'],current=q['current'],target=q['target'],available=not combat_reason and (bool(q.get('characterQuest')) or not claim_reason),reason=reason,combatReason=combat_reason,claimReason=claim_reason,shardRequirements=q['shardRequirements'],characterQuest=q.get('characterQuest')))
  if contract_proof is not None:rows[-1]['contractProof']=contract_proof
 return rows

def shared_targets(condition,rows):
 """Prefer different compatible units so one battle can advance several squad quests."""
 if not condition.get('base') or condition.get('shapeRule')=='exact-squad' or condition.get('kind')=='bounty-contract':return [condition]
 selected=[condition];bases=set(condition.get('requiredBases') or [condition['base']])
 alignment={c for c in DATA['units'].get(condition['base'],{}).get('categories',[]) if c in ('alignment_light','alignment_dark')}
 for row in rows:
  capacity=condition.get('maximumSquadSize') or 5
  if len(bases)>=capacity:break
  if not row['available'] or row['kind']!='squad-win':continue
  required=set(row.get('requiredBases') or [row.get('base')])
  if not all(required) or required<=bases or len(bases|required)>capacity:continue
  if not alignment or any(not alignment.intersection(DATA['units'].get(base,{}).get('categories',[])) for base in required):continue
  selected.append(row);bases.update(required)
 return selected

def battle_plan(session,profile,condition,companions=(),require_energy=True,refill_budget=None):
 if condition.get('kind')=='squad-win' and not condition.get('base') and not condition.get('requiredBases') and not condition.get('categoryRequirements'):
  return None
 options=[];refill_quotes={}
 defense_up=condition.get('kind')=='buff-gain' and condition.get('tag')=='featcounter_armor_buff'
 campaigns=('C01L','C01D','C01H','C01MB') if defense_up or condition.get('kind')=='bounty-contract' else ('C01L','C01D','C01H')
 enemy_nodes=set(condition.get('enemyMissions') or ([condition['enemyMission']] if condition.get('enemyMission') else []))
 for raw in session._initial.get(62,[]):
  state=decode(raw);identifier=first(state,1,b'');key=mission_key(decode(identifier));m=MISSIONS.get(key)
  if first(state,2)!=7 or key not in ENTRY or not m or m['campaign'] not in campaigns or m['conditionalCost'] or m['cap'] or m['cooldown'] or len(m['cost'])!=1:continue
  if m['campaign']=='C01MB':
   import inbox
   if inbox.mod_drop_node(key,6) and not inbox.farm_capacity(session._initial,profile['serverTime'],session)[0]:continue
  if enemy_nodes and key not in enemy_nodes:continue
  if not enemy_nodes and condition.get('battleCampaign') and m['campaign']!=condition['battleCampaign']:continue
  entry=ENTRY[key]
  if entry['supplied'] or entry['combat']!=1:continue
  c=m['cost'][0];kind=ENERGY_IDS.get(c.get('id'));cost=c.get('minQuantity',0)
  if c.get('type')!=8 or not kind or cost<=0 or cost!=c.get('maxQuantity') or require_energy and energy(profile,kind)<cost:continue
  if not require_energy and refill_budget is not None and energy(profile,kind)<cost:
   from farming import refill_quote,balance
   # This planner is pure: caps, policy and the response clock cannot change
   # while it considers routes. Price each kind once, including unavailable
   # quotes, and discard the cache before the next planner invocation.
   if kind not in refill_quotes:refill_quotes[kind]=refill_quote(session._initial,kind,profile['serverTime'])
   quote=refill_quotes[kind]
   if not quote or quote['price']>min(refill_budget,balance(profile,2)):continue
  entry=legacy_entry(session._initial,entry)
  bases=list(dict.fromkeys(condition.get('requiredBases') or ([condition['base']] if condition.get('base') else [])))
  bases=list(dict.fromkeys(bases+[b for r in companions for b in (r.get('requiredBases') or [r.get('base')])]))
  if not all(bases) or len(bases)>(condition.get('maximumSquadSize') or 5):continue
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
   categories=list(required_category) if isinstance(required_category,(tuple,list)) else [required_category]
   rules.append(dict(categoryId=categories,matchType=2,minimumRequiredUnitQuantity=minimum))
  if condition.get('maximumSquadSize'):rules.append(dict(maximumAllowedUnitQuantity=condition['maximumSquadSize']))
  if condition.get('minimumUnitRarity'):rules.append(dict(minimumUnitRarity=condition['minimumUnitRarity']))
  if m['campaign'] in ('C01L','C01D'):rules.append(dict(categoryId=['alignment_light' if m['campaign']=='C01L' else 'alignment_dark'],matchType=2))
  options.append(dict(identifier=identifier,rules=rules,cost=cost,energyType=kind,id=key,squadType=2 if m['campaign']=='C01L' else 3 if m['campaign']=='C01D' else 31 if m['campaign']=='C01MB' else 1))
 for option in sorted(options,key=lambda o:(o['cost'],o['id'])):
  squad=event_squad(session._initial,dict(requirements=option['rules'],combat=1),option['squadType'])
  if squad and defense_up and not quest_counter_evidence.defense_up_tags(condition,squad,session._initial):continue
  if squad and condition.get('kind')=='bounty-contract':
   proof=bounty_contracts.squad_proof(session._initial,squad,condition.get('contractProof'))
   if not proof:continue
   return dict(option,squad=squad,contractProof=proof)
  if squad:return dict(option,squad=squad)
 return None

def stats(condition,squad=None):
 if condition.get('kind')=='ability-use' and not squad:raise ValueError('A verified eligible squad is required')
 amount=min(condition['remaining'],100000 if condition['kind']=='damage' else 10)
 if condition.get('observedEnemyCount') is not None:amount=min(amount,condition['observedEnemyCount'])
 category=condition.get('category');categories={category:1} if category else {};cells=decode(squad or b'').get(1,[])
 if cells:
  categories={}
  for raw in cells:
   cell=decode(raw);base=text(cell,2).split(':')[0]
   for tag in DATA['units'].get(base,{}).get('categories',[]):categories[tag]=categories.get(tag,0)+1
 result=b''.join(field(6,field(1,tag)+field(2,count)) for tag,count in categories.items())+field(9,len(cells) or 1)+field(10,5)
 if condition['kind']=='ability-use':result+=field(5,field(1,condition['tag'])+field(2,amount))
 elif condition['kind']=='bounty-contract':
  tags=bounty_contracts.effect_stats(condition.get('contractProof'),squad)
  if not squad or not tags:raise ValueError('A verified owned contract leader and Bounty Hunter squad are required')
  # One Boba contract per battle, regardless of quest remainder or squad size.
  result+=b''.join(field(3,field(1,tag)+field(2,min(condition['remaining'],count))) for tag,count in sorted(tags.items()))
 elif condition['kind'] in ('effect-attempt','buff-gain'):
  # Armor and suppression components share armorshred_effect. The native
  # effects mark just one component with this separate feat counter tag.
  tag='featcounter_armorshred_effect' if condition['tag']=='armorshred_effect' else condition['tag']
  tags={tag,*condition.get('coReportedEffectTags',[])}
  result+=b''.join(field(3,field(1,value)+field(2,amount)) for value in sorted(tags))
 elif condition['kind']=='kills':result+=field(7,field(1,category)+field(2,amount))
 elif condition['kind']=='damage':result+=field(2,field(1,category)+field(2,amount))
 # Enemy objectives count defeated victims, which the native schema keeps in
 # BattleCriteriaStats.death_stat (field 8).  Field 7 is kill_stat and is
 # reserved for conditions where the player's squad member is the counted
 # actor (for example faction kills).
 elif condition['kind'] in ('enemy-defeat','enemy-and-squad'):
  deaths=condition.get('observedEnemyCategories')
  if deaths is None:deaths={condition['enemyCategory']:amount}
  result+=b''.join(field(8,field(1,tag)+field(2,min(amount,count))) for tag,count in sorted(deaths.items()) if type(count) is int and count>0)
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

def failure_stamp(profile,row):
 units={u['definition']:u for u in profile.get('roster',[])}
 bases=row.get('requiredBases') or ([row['base']] if row.get('base') else [])
 stamp=tuple((base,tuple(units.get(base,{}).get(k,0) for k in ('level','stars','gear','relic','skills','mods'))) for base in bases)
 return (row['current'],row['target'],row.get('tag'),row.get('category'),stamp)


def blocker_signature(initial,profile,row,status):
 """Only report dependencies: no wallet, energy, timestamps or RPC payloads."""
 bases=set(filter(None,row.get('requiredBases') or [row.get('base')]))
 categories=row.get('category') or ()
 if isinstance(categories,str):categories=(categories,)
 for category,minimum in row.get('categoryRequirements',[]):
  categories=(*categories,*((category,) if isinstance(category,str) else category))
 if row.get('playerCategory'):categories=(*categories,row['playerCategory'])
 if categories:
  bases.update(base for base,meta in DATA['units'].items() if set(categories)&set(meta.get('categories',[])))
 if row.get('tag'):
  bases.update(ability['unit'] for ability in EFFECT_ABILITIES.get(row['tag'],[]))
 units=sorted((u['definition'],*[u.get(k,0) for k in ('level','stars','gear','relic','skills','mods')]) for u in profile.get('roster',[]) if u['definition'] in bases)
 shards=sorted((r['base'],r['quantity'],collected(initial,r['base'])) for r in row.get('shardRequirements',[]))
 evidence=[]
 if row.get('enemyCategory'):
  for mission,entry in sorted((profile.get('_campaignEnemyCatalogue') or {}).items()):
   if enemy_category_matches(entry.get('categories'),row['enemyCategory']):
    evidence.append((mission,entry.get('campaign'),sorted(entry.get('categories') or []),entry.get('units',[])))
 return quest_blocker_cache.digest(dict(row=row,status=status,units=units,shards=shards,evidence=evidence))

@energy_refills.configured
def run(session,payload,progress,enrich_result=True):
 marquee_events=None
 import energy_refills
 if set(payload)-({'maxBattles','questId','crystalLimit','characterBase'}|energy_refills.KEYS):raise ValueError('Unknown quest battle option')
 quest_id=payload.get('questId')
 character_base=payload.get('characterBase')
 if character_base is not None and (not isinstance(character_base,str) or not 1<=len(character_base)<=100 or quest_id is not None):raise ValueError('Choose one valid character quest line')
 if quest_id is not None and (not isinstance(quest_id,str) or not 1<=len(quest_id)<=300):raise ValueError('Choose a valid quest')
 maximum=payload.get('maxBattles',20)
 budget=payload.get('crystalLimit',0)
 if type(budget)!=int or not 0<=budget<=100000:raise ValueError('Choose a valid quest battle crystal limit')
 if type(maximum)!=int or not 1<=maximum<=100:raise ValueError('Choose 1–100 objective battles')
 profile=account_snapshot(session);paused=getattr(session,'_quest_paused',{});session._quest_paused=paused;results=[];seen=set();totals=RewardTotals();error=None;spent=0;gac_battles=0;coliseum_requested=False;coliseum_reason=None;account_unavailable=False
 reports=quest_blocker_cache.reports_for(session,profile);attempts=quest_blocker_cache.attempts_for(session,reports.context)
 import grand_arena_quests
 # A Smart run has a dedicated, opt-in Grand Arena stage. Do not attempt an
 # attack from each general quest scan or replay one awaiting reconciliation.
 if character_base is None and not hasattr(getattr(session,'_smart_task_failure_run',None),'smart_steps') and grand_arena_quests.pending(session,profile,quest_id):
  profile,gac_result=grand_arena_quests.run(session,profile,maximum,quest_id,progress);results.extend(gac_result['results']);gac_battles=gac_result['battles'];error=gac_result.get('error');totals.restore(gac_result)
 def scan():
  profile['_campaignEnemyCatalogue']=campaign_enemies.catalogue(session._initial,profile,session)
  rows=conditions(session._initial,profile,observed=profile['_campaignEnemyCatalogue']) if profile['_campaignEnemyCatalogue'] and campaign_enemies._identity(session._initial) else conditions(session._initial,profile)
  return [r for r in rows if (r.get('characterQuest') or {}).get('base')==character_base] if character_base is not None else rows
 for _ in range(0 if error else max(0,maximum-gac_battles)):
  rows=scan();row=next((q for q in rows if q['available'] and q['id'] not in seen and (quest_id is None or q['id']==quest_id) and (quest_id is not None or paused.get(q['id'])!=(failure_stamp(profile,q),int(profile['serverTime']//900)))),None)
  if not row:break
  seen.add(row['id'])
  dependency=blocker_signature(session._initial,profile,row,'attempt')
  held=attempts.held(reports.context,row,dependency)
  # An uncertain entry/finish may never be retried merely by selecting it
  # explicitly, changing a squad, waiting 15 minutes or starting another run.
  if held and held['status']!='paused after no progress':continue
  companions=[q for q in rows if q['available'] and paused.get(q['id'])!=(failure_stamp(profile,q),int(profile['serverTime']//900)) and not attempts.held(reports.context,q,blocker_signature(session._initial,profile,q,'attempt'))]
  targets=shared_targets(row,companions) if quest_id is None else [row]
  import marquee_quest_routes
  plan=None
  if marquee_quest_routes.candidate(session._initial,row):
   if marquee_events is None:marquee_events=session.rpc('BattleRpc','GetEvents')
   plan=marquee_quest_routes.plan(session,profile,row,targets[1:],native_events=marquee_events)
   if not plan and len(targets)>1:
    free_plan=marquee_quest_routes.plan(session,profile,row,native_events=marquee_events)
    if free_plan:targets=[row];plan=free_plan
  if not plan:plan=battle_plan(session,profile,row,targets[1:])
  if not plan and len(targets)>1:targets=[row];plan=battle_plan(session,profile,row)
  if not plan and row.get('characterQuest'):
   targets=[row];plan=character_quest_battles.marquee_plan(session,profile,row)
  if (not plan and not coliseum_requested and row.get('characterQuest') and row['kind'] in ('ability-use','damage')
      and character_quest_battles.active_era_actor(session._initial,row.get('base'))):
   import coliseum
   coliseum_requested=True
   options=dict(properCombat=False,maxBattles=1,characterQuestsOnly=True)
   if character_base is not None:options['questId']=row['id']
   if quest_id is not None:options['questId']=quest_id
   profile,entry=coliseum.run(session,options,progress)
   results.extend(entry.get('results',[]));receipts=totals.receipts;totals.restore(entry);totals.receipts+=receipts
   seen.update(r['questId'] for r in entry.get('results',[]) if r.get('questId'))
   if entry.get('error'):error=entry['error'];break
   if entry.get('battles'):continue
   coliseum_reason=next((r['reason'] for r in entry.get('results',[]) if r.get('reason')),None)
  if not plan and energy_refills.enabled():
   candidate=battle_plan(session,profile,row,targets[1:],require_energy=False,refill_budget=max(0,budget-spent))
   if candidate:
    if attempts.held(reports.context,row,dependency,quest_blocker_cache.route_signature(candidate)):continue
    profile,funding=energy_refills.refill(session,profile,candidate['energyType'],candidate['cost'],max(0,budget-spent));spent+=funding['spent']
    if funding['error']:error=funding['error'];break
    if funding['reason']:results.append(dict(activity=row['description'],status='blocked',reason=funding['reason']));continue
    profile['_campaignEnemyCatalogue']=campaign_enemies.catalogue(session._initial,profile,session)
    plan=battle_plan(session,profile,row,targets[1:])
  if not plan or not plan.get('identifier') or not plan.get('squad') and (row.get('base') or row.get('requiredBases')):
   reason=coliseum_reason if row.get('characterQuest') and character_quest_battles.active_era_actor(session._initial,row.get('base')) and row['kind'] in ('ability-use','damage') else None
   results.append(dict(activity=row['description'],questId=row['id'],status='blocked',battleAttempted=False,reason=reason or 'No affordable cleared campaign and eligible squad'));continue
  route=quest_blocker_cache.route_signature(plan)
  if attempts.held(reports.context,row,dependency,route):continue
  if row.get('kind')=='bounty-contract':
   proof=bounty_contracts.squad_proof(session._initial,plan['squad'],row.get('contractProof'))
   if not proof:
    results.append(dict(activity=row['description'],questId=row['id'],status='blocked',battleAttempted=False,reason='The held contract leader, skill or Bounty Hunter squad changed before entry'));continue
   row=dict(row,contractProof=proof)
  admitted={target['id']:blocker_signature(session._initial,profile,target,'attempt') for target in targets}
  def quarantine(status,reason,uncertain=False):
   for target in targets:attempts.remember(reports.context,target,admitted[target['id']],route,status,reason,uncertain)
  phase='battle entry'
  local_snapshot=getattr(session,'_smart_snapshot',None)
  if local_snapshot is not None:local_snapshot.expect_quest_progress(targets,plan,{})
  effect_proof=quest_counter_evidence.defense_up_tags(row,plan['squad'],session._initial)
  if effect_proof:row=dict(row,coReportedEffectTags=effect_proof['tags'])
  emit('Quest battle: '+row['description']+(f' · sharing squad with {len(targets)-1} other objectives' if len(targets)>1 else ''))
  progress(dict(current=row['description'],results=list(results),running=True,**totals.snapshot()))
  try:
   # Install before the write so cancellation/BaseException after dispatch
   # cannot escape without leaving the same session safely quarantined.
   quarantine('battle reconciliation required','Battle entry/finish outcome is not confirmed; reconcile before retrying',True)
   entry_payload=field(1,plan['identifier'])+field(4,plan['squad'])+field(7,1)
   if plan.get('eventId'):entry_payload+=field(5,plan['eventId'])+field(6,plan['instanceId'])
   response=session.rpc('BattleRpc','BattleStart',entry_payload);data=first(response,1,b'')
   if not data:
    error='Objective battle entry could not be confirmed'
    quarantine('battle reconciliation required',error+'; no retry will be sent',True)
    results.append(dict(activity=row['description'],questId=row['id'],status='battle-unconfirmed',reason=error+'; no retry was sent',mission=plan['id'],battleAttempted=True))
    break
   encounter=campaign_enemies.capture(session,plan['id'],MISSIONS.get(plan['id'],{}).get('campaign'),plan.get('squad'),data)
   if row.get('enemyCategory'):
    victims,death_categories=quest_counter_evidence.enemy_death_categories(encounter,row['enemyCategory'],enemy_category_matches)
    if not victims:
     phase='enemy lineup retreat'
     response=session.rpc('BattleRpc','BattleFinish',retreat_payload(data,1));totals.receive(response)
     profile=combat_checkpoints.fresh_quest_counters(session,plan,targets)
     reason='The returned enemy lineup did not confirm the required category; retreated without defeat criteria'
     quarantine('paused after no progress',reason)
     paused[row['id']]=(failure_stamp(profile,row),int(profile['serverTime']//900))
     results.append(dict(activity=row['description'],questId=row['id'],status='enemy lineup unconfirmed',reason=reason,mission=plan['id'],battleAttempted=True))
     continue
    row=dict(row,observedEnemyCount=victims,observedEnemyCategories=death_categories)
   if plan.get('freeMarquee') and row.get('kind')=='kills':
    victims=marquee_quest_routes.enemy_count(data,plan['squad'])
    if not victims:
     response=session.rpc('BattleRpc','BattleFinish',retreat_payload(data,1));totals.receive(response)
     profile=combat_checkpoints.fresh_quest_counters(session,plan,targets)
     reason='The native Marquee enemy lineup could not be verified; retreated without kill criteria'
     quarantine('paused after no progress',reason)
     paused[row['id']]=(failure_stamp(profile,row),int(profile['serverTime']//900))
     results.append(dict(activity=row['description'],questId=row['id'],status='enemy lineup unconfirmed',reason=reason,mission=plan['id'],battleAttempted=True))
     continue
    row=dict(row,observedEnemyCount=victims)
   phase='battle criteria submission'
   response=session.rpc('BattleRpc','BattleFinish',win_payload(data)+field(10,stats(row,plan['squad'])));totals.receive(response)
   profile=combat_checkpoints.fresh_quest_counters(session,plan,targets)
   states={text(decode(r),1):decode(r) for r in session._initial.get(21,[])}
   for target in targets:
    state=states.get(target['id'],{});after=dict(current=first(state,2),target=first(state,3),claimed=bool(first(state,4)));advanced=bool(state) and (after['current']>target['current'] or after['claimed'])
    if not state or after['target']!=target['target']:
     reason='Saved quest counter is missing or its target changed after battle; reconcile before retrying'
     attempts.remember(reports.context,target,admitted[target['id']],route,'battle reconciliation required',reason,True)
     results.append(dict(activity=target['description'],questId=target['id'],mission=plan['id'],battleAttempted=True,status='quest progress unconfirmed',reason=reason,before=target['current']))
     emit(target['description']+': '+reason,'warning')
     error='Objective battle saved counter could not be reconciled; stopped without retrying'
     continue
    results.append(dict(activity=target['description'],questId=target['id'],mission=plan['id'],battleAttempted=True,logSource='questcombat.counter',status=('progress projected' if profile.get('pendingReconciliation') else 'progress verified') if advanced else 'no quest progress',current=after['current'],before=target['current'],method='client-reported battle criteria',sharedBattle=len(targets)>1))
    emit(target['description']+f": {target['current']} → {after['current']}"+((' locally updated; final account check pending' if profile.get('pendingReconciliation') else ' verified') if advanced else ' (no progress; route quarantined for this run)'),'success' if advanced else 'warning')
    if advanced:attempts.verified(reports.context,target)
    if advanced and after['current']<after['target']:seen.discard(target['id'])
    elif not advanced:
     seen.add(target['id']);paused[target['id']]=(failure_stamp(profile,target),int(profile['serverTime']//900))
     attempts.remember(reports.context,target,admitted[target['id']],route,'paused after no progress','Saved quest counter did not advance; identical mission/squad/evidence will not be retried in this run')
   if error:break
  except RpcError as failure:
   paused[row['id']]=(failure_stamp(profile,row),int(profile['serverTime']//900))
   results.append(dict(activity=row['description'],questId=row['id'],battleAttempted=True,status='server-declined',reason=f'{phase}: server code {failure.code}',mission=plan['id']))
   quarantine('battle reconciliation required' if phase!='battle entry' else 'paused after server rejection',f'{phase}: server code {failure.code}; no retry in this run',phase!='battle entry')
   if failure.code in (4,5):
    account_unavailable=True
    error='Saved game sign-in is inactive. Use Link running game for this account; quest battles stopped without retrying.'
    results[-1].update(status='account-unavailable',reason=error,responseCode=failure.code)
    emit(error,'warning');break
   if phase!='battle entry':error='Objective battle criteria could not be confirmed; stopped without retrying';break
  except Exception as failure:
   error=f'Quest battle could not be confirmed; stopped without retrying ({type(failure).__name__})'
   quarantine('battle reconciliation required',f'Unconfirmed {phase}; reconcile before retrying',True)
   from rpc_diagnostics import failure_context
   results.append(dict(activity=row['description'],questId=row['id'],battleAttempted=True,status='battle-unconfirmed',reason=f'{phase}: {type(failure).__name__}; no retry was sent',mission=plan['id'],failurePhase=phase,exceptionType=type(failure).__name__,before=row['current'],**failure_context(failure)))
   emit(f"{row['description']}: stopped after an unconfirmed {phase} ({type(failure).__name__}); no retry sent",'warning')
   break
  finally:
   if local_snapshot is not None:local_snapshot.quest_expectation={}
  progress(dict(results=list(results),running=True,**totals.snapshot()))
 remaining=scan()
 blocked_ids=set()
 for row in remaining:
  held=attempts.held(reports.context,row,blocker_signature(session._initial,profile,row,'attempt')) if row['available'] else None
  if not row['available'] or held:
   blocked_ids.add(row['id'])
   if quest_id is not None and quest_id!=row['id']:continue
   status=held['status'] if held else 'handled by Grand Arena' if row['kind']=='manual-gac' and (row.get('gacRequirement') or {}).get('supported') else 'official battle required' if row['kind'] in ('manual-effect','manual-gac') else 'blocked'
   reason=held['reason'] if held else row['reason']
   changed=reports.changed(row['id'],blocker_signature(session._initial,profile,row,status)+quest_blocker_cache.digest(reason))
   results.append(dict(activity=row['description'],questId=row['id'],status=status,reason=reason,suggestedMission=row.get('suggestedMission'),unlockHint=row.get('unlockHint'),combatReason=row.get('combatReason'),claimReason=row.get('claimReason'),before=row['current'],current=row['current'],battleAttempted=False,logSource='questcombat.blocker',reportChanged=changed))
   if changed and not any(r.get('questId')==row['id'] and r.get('battleAttempted') for r in results):emit(row['description']+': '+status+' — '+reason+' (eligibility check; no battle attempted)','warning' if held else 'info')
 reports.retain(blocked_ids)
 return (finish_snapshot(session,profile) if enrich_result else profile),dict(results=results,conditions=remaining,requiresGameplay=any(r.get('status')=='blocked' for r in results),crystalsSpent=spent,crystalLimit=budget,running=False,error=error,**({'accountUnavailable':True} if account_unavailable else {}),**totals.snapshot())
