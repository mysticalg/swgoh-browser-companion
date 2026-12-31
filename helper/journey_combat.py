"""Offline native ability components. No network, account mutation or win reports.

DecisionTape supplies observed/test hit, resistance, critical and variance results.
The verified Java RNG arithmetic does not establish complete native draw order.
Restricted opening uniques and persistent triggers are available offline.
Counter phase replay supports derived native pools/order or supplied pools;
actions and random outcomes are still explicit observed/test inputs.
Complete opening passes, automatic turns/stages and death reactions are guarded.
"""
from dataclasses import dataclass,field,replace
from copy import deepcopy
from builtins import id as id_builtin
from functools import lru_cache
from pathlib import Path
import gzip,json,math
from journey_damage import f32,mitigation,critical_multiplier,contextual_source_damage,unit_critical_chance,critical_roll
import journey_rules as rules
import journey_conditions as conditions
import journey_persistent as persistent
import journey_reactions as reactions
import journey_targeting as targeting
import journey_target_rules as target_rules
import journey_selected_targets as selected_targets
import journey_dispel as dispel
import journey_unit_values as unit_values
import journey_criteria as criteria
import journey_turns as turns
import journey_clock as clock
import journey_lifecycle as lifecycle
import journey_recovery as recovery
import journey_resistance as resistance
import journey_effect_order as effect_order
import journey_evasion as evasion
import journey_ability_targets as ability_targets
import journey_death_turns as death_turns
import journey_death_callbacks as death_callbacks
import journey_encounter_recovery as encounter_recovery
import journey_death_scheduler as death_scheduler
import journey_health_limits as health_limits
import journey_attack_registrations as attack_registrations
import journey_results as results
import journey_final_state as final_state
import journey_pool_modifiers as pool_modifiers
import journey_turn_statistics as turn_statistics
import journey_move_finish as move_finish
import journey_shields as shields
import journey_cooldown_recovery as cooldown_recovery
import journey_squad_blackboard as squad_blackboard
import journey_blackboard_loop as blackboard_loop
import journey_damage_modifiers as damage_modifiers
import journey_recovery_modifiers as recovery_modifiers
import journey_battle_type_query as battle_type_query
import journey_source_damage as source_damage
import journey_scripted_outcome as scripted_outcome
import coliseum_configuration
import coliseum_encounter
import coliseum_records as native_records
import journey_bonus_moves as bonus_moves
import journey_bonus_runtime as bonus_runtime
from journey_rng import JavaRandom,BattleRandomStreams

class UnsupportedCombat(ValueError):pass

# Omitted input may resolve a captured controller field. Explicit unknown must
# remain unknown, especially at a triggered boundary not yet source-admitted.
class _SelectedTargetMarker:
 def __deepcopy__(self,memo):return self
if '_UNSET_SELECTED_ALLY' not in globals():_UNSET_SELECTED_ALLY=_SelectedTargetMarker()
if '_UNKNOWN_SELECTED_ALLY' not in globals():_UNKNOWN_SELECTED_ALLY=_SelectedTargetMarker()

@lru_cache(maxsize=1)
def catalogue():
 with gzip.open(Path(__file__).with_name('ability-catalogue.json.gz'),'rt',encoding='utf-8') as f:return json.load(f)

@dataclass
class Persistent:
 id:str
 tags:set
 affected:set=field(default_factory=set)
 stat:int=0
 add:float=0
 multiplier:float=0
 expiry:list=field(default_factory=list)
 counts:dict=field(default_factory=dict)
 kind:int=0
 source:str=''
 trigger_states:list|None=None
 expiry_states:list|None=None
 stacking_line:str=''
 numeric_amount:float|None=None
 is_buff:bool|None=None
 is_debuff:bool|None=None
 context:float=0
 damage_modifier:damage_modifiers.Modifier|None=None
 recovery_modifier:recovery_modifiers.Modifier|None=None

@dataclass
class DeathLatch:
 # Native killedBy/effectKilledBy/DEAD latch is separate from current HP.
 # UpdateHealth never clears it; revive needs its own unsupported lifecycle.
 killer:str
 effect:str
 tags:tuple
 started_conditions_replayed:bool=False
 conditions_replayed:bool=False

@dataclass
class CombatUnit(rules.UnitState):
 stats:dict=field(default_factory=dict)
 health:int=1
 protection:int=0
 bonus_shields:list=field(default_factory=list)
 level:int=1
 effects:list=field(default_factory=list)
 abilities:dict=field(default_factory=dict)
 cooldowns:dict=field(default_factory=dict)
 base_tags:set=field(default_factory=set)
 speed_fill:float=0
 speed_overflow:float=0
 blackboard:dict=field(default_factory=dict)
 blackboard_sources:dict=field(default_factory=dict)
 blackboard_limit_trackers:dict=field(default_factory=dict)
 squad_role:int=1 # Protos SquadUnitType; never infer a leader from list/slot order.
 squad_position_priority:int|None=None
 combat_type:int|None=None
 fled:bool=False
 death_required_for_encounter:bool|None=None
 summoned:bool|None=None
 transformed:bool|None=None
 unit_class:int|None=None
 native_relic_tier:int|None=None # Native UnitDO relic enum, not protocol tier or displayed level.
 native_era_level:int|None=None # Captured UnitDO.CurrentEraLevel; unknown is not zero.
 force_alignment:int|None=None # Native NEUTRAL0/LIGHT1/DARK2; never guessed from categories.
 transformed_unit:str|None=None
 action_count_min:int|None=None
 action_count_max:int|None=None
 recently_summoned:bool=False
 unload_on_turn_end:bool=False
 remove_on_turn_end:bool=False
 bonus_moves_given:dict=field(default_factory=dict)
 def __post_init__(self):self.base_tags=set(self.tags)|set(self.base_tags)
 def stat(self,id):
  return persistent.query(self.stats,self.effects,id)
 def refresh_tags(self):self.tags=self.base_tags|{tag for e in self.effects for tag in e.tags}

class DecisionTape:
 """Explicit external decisions; never treated as verified seeded-battle replay."""
 def __init__(self,rows=()):self.rows=list(rows);self.used=set();self.reads={}
 def get(self,effect,target,key):
  matches=[(i,r) for i,r in enumerate(self.rows) if r.get('effect')==effect and r.get('target')==target and key in r and (i,key) not in self.used]
  ordinal=self.reads.get((effect,target,key),0)
  if matches and all('occurrence' in r for _,r in matches):
   matches=[(i,r) for i,r in matches if type(r['occurrence'])==int and r['occurrence']==ordinal]
  if len(matches)!=1:raise UnsupportedCombat(f'Missing or ambiguous {key} decision: {effect} / {target}')
  i,row=matches[0];self.used.add((i,key));self.reads[(effect,target,key)]=ordinal+1;return row[key]
 def boolean(self,effect,target,key):
  value=self.get(effect,target,key)
  if type(value)!=bool:raise UnsupportedCombat('Expected an explicit boolean '+key+' decision')
  return value
 def integer(self,effect,target,key,bound):
  value=self.get(effect,target,key)
  if type(value)!=int or not 0<=value<bound:raise UnsupportedCombat('Expected an explicit bounded integer '+key+' decision')
  return value

class SeededDecisions:
 """Restricted original component draws; never a full battle RNG claim."""
 def __init__(self,rng,trace,target_checkpoint):self.rng=rng;self.trace=trace;self.target_checkpoint=target_checkpoint
 def integer(self,effect,target,key,bound):
  if not ((key in ('chanceRoll','resistanceRoll','criticalRoll','evasionRoll','counterRoll') and bound==100) or (key in ('varianceRoll','counterTargetIndex') and type(bound)==int and 1<=bound<1<<31)):raise UnsupportedCombat('Native draw scheduling is not implemented: '+key)
  before=self.rng.seed;roll=self.rng.next_int(bound)
  self.trace.append(dict(action='native random draw',effect=effect,target=target,kind=key,bound=bound,roll=roll,stateBefore=before,stateAfter=self.rng.seed))
  return roll
 def boolean(self,effect,target,key):raise UnsupportedCombat('Native decision/configuration is not implemented: '+key)
 def get(self,effect,target,key):raise UnsupportedCombat('Native draw scheduling is not implemented: '+key)
 def selection(self,effect,owner,phase,*,module_index=None):
  before=self.rng.seed;roll=self.rng.next(32)
  observation=dict(action='native random draw',effect=effect,target=owner,kind='moduleSelectionRoll',phase=phase,bits=32,roll=roll,stateBefore=before,stateAfter=self.rng.seed)
  if module_index is not None:observation['moduleIndex']=module_index
  self.trace.append(observation)
  return roll

class SeededAbilityDecisions(SeededDecisions):
 def __init__(self,rng,trace):super().__init__(rng,trace,None);self.targets=None;self.evasion_cache=None;self.root_effect=None;self.in_triggered=False;self.module_effects=();self.module_owner=None;self.selection_seeds=();self.selected_ally=_UNKNOWN_SELECTED_ALLY

def amount(e,key):return f32(int(e.get(key,0))/10000)
def tags(e,key='descriptiveTag'):return {r['tag'] for r in e.get(key,[]) if not r.get('exclude')}
MOD_STATS={'TAUNT':59,'COUNTER_ATTACK_RATING':58,'ACCURACY':17,'SPEED':5,'ARMOR':8,'SUPPRESSION':9,'DEFENSE_PERCENT_ADDITIVE':49,'OFFENSE_PERCENT_ADDITIVE':48,'CRITICAL_NEGATE_CHANCE_PERCENT_ADDITIVE':54,'MAX_HEALTH':1,'MAX_SHIELD':28,'ATTACK_DAMAGE':6,'ABILITY_POWER':7,'ATTACK_CRITICAL_PERCENT_ADDITIVE':21,'ABILITY_CRITICAL_PERCENT_ADDITIVE':22,'DODGE_PERCENT_ADDITIVE':19,'SHIELD_PENETRATION':29}
MOD_STATS['DEFLECTION_PERCENT_ADDITIVE']=20
MOD_STATS.update(ARMOR_PENETRATION=10,SUPPRESSION_PENETRATION=11)
# Tenacity is native UnitStatEnum.RESISTANCE19, protocol stat18. It is
# distinct from SUPPRESSION9 (special defensive rating), and remains decimal.
MOD_STATS['RESISTANCE']=18
# Native physical/special critical avoidance are separate decimal stats.
MOD_STATS.update(ATTACK_CRITICAL_NEGATE_PERCENT_ADDITIVE=35,ABILITY_CRITICAL_NEGATE_PERCENT_ADDITIVE=36)
# Native16 is damage bonus; native59/protocol53 aliases both crit chances.
MOD_STATS.update(CRITICAL_DAMAGE=16,CRITICAL_CHANCE_PERCENT_ADDITIVE=53)
MOD_STATS.update(HEALTH_STEAL=27,EVASION_NEGATE_PERCENT_ADDITIVE=52)
SUPPORTED={1,2,3,4,5,6,7,8,9,11,12,18,20,21,22,25,26,27,29,32,33,35,36,41,42,46}
with gzip.open(Path(__file__).with_name('stat-query-catalogue.json.gz'),'rt',encoding='utf8') as f:STAT_QUERY_DATA=json.load(f)
QUERY_STATS={name:row['protocol'] for name,row in STAT_QUERY_DATA['stats'].items()}
GATES={'CONTEXTUAL_EXECUTE','CONTEXTUAL_SKIP'}
PARAMS={1:{'ATTACK_DAMAGE','ABILITY_POWER','DAMAGE_HEALTH_PERCENTAGE','NO_KILL','NO_HEALTH_STEAL','NO_COUNTER_ATTACK'},2:{'HEALTH','SHIELD','SPEED_FILL','ABILITY_COOLDOWN','RECOVER_ABILITIES_TAG','CONTEXT_MAX_MULTIPLIER'},3:{'FORCE_DEBUFF','UNRESISTABLE'},4:{'FORCE_DEBUFF','UNRESISTABLE'},5:{'DISPELL_ALL','UNRESISTABLE'},6:{'FORCE_DEBUFF','FORCE_BUFF','UNRESISTABLE'},8:set(MOD_STATS)|{'FORCE_DEBUFF','FORCE_BUFF','UNRESISTABLE','CONTEXT_MAX_MULTIPLIER'},9:{'FORCE_DEBUFF','FORCE_BUFF','UNRESISTABLE'},11:{'CONDITIONAL_FILTER'},12:set(QUERY_STATS),20:{'MAX_HEALTH','MIN_HEALTH_LIMIT','MAX_HEALTH_LIMIT'},21:{'BLACKBOARD_OVERRIDE'},22:set(),27:{'VICTORY','DEFEAT','DRAW'}}
CREATOR_DAMAGE_EFFECTS=frozenset(('basicability_pirateatst_coliseum_dot_damage',
 'basicability_pirateatst_coliseum_dot_damage_percenthealthresistant',
 'specialability_pirateatst01_coliseum_expose_damage',
 'specialability_pirateatst01_coliseum_expose_damage_percenthealthresistant'))
PARAMS[1].add('SOURCE_OVERRIDE_CREATOR')
PARAMS[8].add('CONTEXTUAL_FILTER')
# The shared base filter precedes concrete persistent-handler dispatch too.
PARAMS[9].update(('CONTEXTUAL_FILTER','CONDITIONAL_FILTER'))
PARAMS[2].update(('UNRESISTABLE','PRIORITY'))
# Base ApplyToValidTargets13DE744..13DE7D6 applies this filter before
# concrete-module dispatch, including Expose's type6 immunity marker.
# Both flags are applied by the common ApplyToValidTargets13DE638..7D6
# before the concrete tag module; neither changes tag persistence semantics.
PARAMS[6].update(('CONDITIONAL_FILTER','CONTEXTUAL_FILTER'))
PARAMS[5].update(('CONTEXTUAL_FILTER','CONDITIONAL_FILTER'))
PARAMS[25]=set()
PARAMS[29]={'INCOMING','OUTGOING','UNRESISTABLE'}
PARAMS[33]=set(recovery_modifiers._PARAMETERS)
PARAMS[7]={'CONTEXTUAL_FILTER','CONDITIONAL_FILTER'}
PARAMS[32]=set()
PARAMS[26]=unit_values.POOLS|set(unit_values.MODES)|unit_values.LEVELS
RELATIONAL_QUERIES=('GREATER_THAN','LESS_THAN','GREATER_THAN_OR_EQUAL','LESS_THAN_OR_EQUAL')
BLACKBOARD_COMPARISONS=('EQUAL',*RELATIONAL_QUERIES,'NOT_EQUAL')
PARAMS[22].update(BLACKBOARD_COMPARISONS)
PARAMS[11].add('COUNT_ACTIVE_EFFECTS')
PARAMS[21].add('CONTEXT_MAX_MULTIPLIER')
PARAMS[46]=set()
PARAMS[42]={'MAX_STAT_LIMIT','MIN_STAT_LIMIT'}
PARAMS.update({kind:values for kind,values in squad_blackboard.PARAMS.items() if kind!=43})
# Native ConditionStatus supports these subscriptions, while their separate
# FLEE/SUMMON producers remain unavailable. Registration alone must not reject
# an ordinary START_OF_ENCOUNTER handler sharing either subscription.
GUARDED_EVENT_PRODUCERS={52,53,54,72,73,74}

def validate_condition(row):
 try:state=conditions.Status(row)
 except conditions.UnsupportedCondition as error:raise UnsupportedCombat(str(error)) from error
 if state.kind==5:raise UnsupportedCombat('Automatic chance-condition RNG consumption is not verified')
 if state.kind not in ({1,2,3,4,7,8,9,10,11,12,13,14,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,48,49,50,51,58,59,60,61,62,63,64,65,66,67,68,69,70,71,83,84,85,86,98,99,100,101,102,103,104,105}|GUARDED_EVENT_PRODUCERS):raise UnsupportedCombat('Condition dispatch is not implemented: '+str(state.kind))
 return state

def validate_effect(effects,id,path=(),*,defer_triggered_effects=False):
 if id in path or len(path)>64:raise UnsupportedCombat('Cyclic/deep effect graph: '+id)
 e=effects.get(id)
 if not e:raise UnsupportedCombat('Missing native effect: '+id)
 kind=e['type'];params=set(e.get('param',[]))
 if kind not in SUPPORTED:raise UnsupportedCombat(f'Effect type {kind}: {id}')
 supported_params={'MAX_HEALTH','MAX_SHIELD','UNRESISTABLE'} if kind==18 else PARAMS[kind]
 if params-supported_params-GATES:raise UnsupportedCombat('Effect parameters: '+id)
 if GATES<=params:raise UnsupportedCombat('Conflicting context gates: '+id)
 if e.get('applyType',1) not in (1,2,3):raise UnsupportedCombat('Unknown application type: '+id)
 if not 0<=e.get('chance',100)<=100:raise UnsupportedCombat('Invalid chance: '+id)
 if e.get('triggerOnApplication') or e.get('expireOnApplication'):raise UnsupportedCombat('Application-triggered lifecycle: '+id)
 if e.get('triggerCondition') and kind!=9:raise UnsupportedCombat('Only native ApplyEffect trigger handlers are implemented: '+id)
 for row in e.get('triggerCondition',[])+e.get('expirationCondition',[]):validate_condition(row)
 # Protos.Effect.ApplyEffectEnabled/Label(+140/+148) are not consumed by
 # matched Factory.Get10573B0..105956F or retained in BattleEffectDefinitionDO.
 # They must not block ordinary buffs. Actual inline/replacement graphs remain
 # separately guarded rather than being confused with these legacy DTO fields.
 if any(e.get(k) for k in ('effectDefinition','summonEffect','infiniteCycleEffect','replaceTableId')) or kind!=41 and e.get('blackboardCompareName'):raise UnsupportedCombat('Inline/summoned/replacement graph: '+id)
 if kind in (35,36,41):
  try:squad_blackboard.validate_effect(e)
  except squad_blackboard.UnsupportedSquadBlackboard as error:raise UnsupportedCombat(str(error)+': '+id) from error
 if kind==29:
  try:damage_modifiers.validate_effect(e)
  except damage_modifiers.UnsupportedDamageModifier as error:raise UnsupportedCombat(str(error)+': '+id) from error
 if kind==33:
  try:recovery_modifiers.validate_effect(e)
  except recovery_modifiers.UnsupportedRecoveryModifier as error:raise UnsupportedCombat(str(error)+': '+id) from error
 if kind==7:
  try:bonus_moves.validate_effect(e)
  except bonus_moves.UnsupportedBonusMove as error:raise UnsupportedCombat(str(error)+': '+id) from error
 if kind==32:
  try:battle_type_query.validate_effect(e)
  except battle_type_query.UnsupportedBattleTypeQuery as error:raise UnsupportedCombat(str(error)+': '+id) from error
 if kind in (21,22,35,36,41,42,46):
  if not isinstance(e.get('blackboardName'),str) or not e['blackboardName']:raise UnsupportedCombat('Missing native blackboard name: '+id)
  if e.get('applyType',1)!=1:raise UnsupportedCombat('Resistible blackboard operation: '+id)
 elif e.get('blackboardName'):raise UnsupportedCombat('Unexpected native blackboard name: '+id)
 if kind==42:
  if len(params&{'MAX_STAT_LIMIT','MIN_STAT_LIMIT'})!=1:raise UnsupportedCombat('Native blackboard limit must select exactly one bound: '+id)
  if amount(e,'multiplierAmountDecimal') or amount(e,'contextMultiplierDecimal') or e.get('contextIndex'):
   raise UnsupportedCombat('Contextual native blackboard limits are not implemented: '+id)
 if any(type(i)!=int or i<0 for i in e.get('contextIndex',[])):raise UnsupportedCombat('Invalid effect context: '+id)
 if kind not in (1,2,7,8,21,22,29,33,35,36,41,46) and amount(e,'contextMultiplierDecimal'):raise UnsupportedCombat('Numeric result context: '+id)
 if kind==5:
  if e.get('applyType',1)!=1 and 'UNRESISTABLE' not in params:raise UnsupportedCombat('Resistible dispel requires native resistance execution: '+id)
  affected=e.get('effectedTag',[])
  if type(affected) is not list or any(type(row) is not dict or type(row.get('tag')) is not str or not row['tag'] or row.get('exclude',False) is not False for row in affected):raise UnsupportedCombat('Actual positive dispel tag criteria are required: '+id)
  quota=amount(e,'additiveAmountDecimal')
  if amount(e,'multiplierAmountDecimal') or quota<0 or quota!=int(quota) or quota>2147483647:raise UnsupportedCombat('Dispel quota/ordering needs verification: '+id)
 if kind!=1 and amount(e,'resultVarianceDecimal'):raise UnsupportedCombat('Nondamage variance: '+id)
 # QueryCount13E4520..13E4BD7 appends one immediate context result and
 # finishes; unlike persistent modules it never consumes definition+D0's
 # expiration metadata or registers a tracker. Conditions remain validated.
 if kind not in (3,4,6,8,9,11,18,20,29,33,42) and e.get('expirationCondition'):raise UnsupportedCombat('Unexpected persistent lifetime: '+id)
 if any(r.get('exclude') for r in e.get('descriptiveTag',[])+(e.get('effectedTag',[]) if kind not in (29,32,33) else [])):raise UnsupportedCombat('Excluded persistent tag: '+id)
 if kind==1 and (len(params&{'ATTACK_DAMAGE','ABILITY_POWER'})>1 or not params&{'ATTACK_DAMAGE','ABILITY_POWER','DAMAGE_HEALTH_PERCENTAGE'}):raise UnsupportedCombat('Ambiguous source damage: '+id)
 if kind==1 and 'DAMAGE_HEALTH_PERCENTAGE' in params and (e.get('applyType',1)!=1 or amount(e,'resultVarianceDecimal')):raise UnsupportedCombat('Only unavoidable fixed percentage damage is verified: '+id)
 if kind==1 and 'DAMAGE_HEALTH_PERCENTAGE' in params and amount(e,'additiveAmountDecimal'):raise UnsupportedCombat('Percentage damage additive/context interaction is not implemented: '+id)
 if kind==1 and 'SOURCE_OVERRIDE_CREATOR' in params and (id not in CREATOR_DAMAGE_EFFECTS or not {'DAMAGE_HEALTH_PERCENTAGE','NO_COUNTER_ATTACK','NO_HEALTH_STEAL'}<=params or e.get('damageType',1)!=1):raise UnsupportedCombat('Creator override is qualified only for fixed untyped percentage damage without counters or health steal: '+id)
 if kind==1 and (e.get('damageType',1) not in (1,2,3) or amount(e,'resultVarianceDecimal')<0):raise UnsupportedCombat('Unknown damage/variance: '+id)
 if kind not in (1,2,5,7,8,18,20,21,22,29,33,35,36,41,42,46) and any(amount(e,k) for k in ('additiveAmountDecimal','multiplierAmountDecimal')):raise UnsupportedCombat('Unexpected numeric modifier: '+id)
 if kind==18 and (len(params&{'MAX_HEALTH','MAX_SHIELD'})!=1 or e.get('applyType',1)!=1 or amount(e,'additiveAmountDecimal')<0 or amount(e,'multiplierAmountDecimal')<0):raise UnsupportedCombat('Unsupported native bonus-protection grant: '+id)
 if kind==25 and e.get('applyType',1)!=1:raise UnsupportedCombat('Only unavoidable native cooldown queries are implemented: '+id)
 if kind==26:
  selectors=params&(unit_values.POOLS|unit_values.LEVELS);modes=params&set(unit_values.MODES)
  if len(selectors)!=1 or (bool(modes) if selectors&unit_values.LEVELS else len(modes)!=1) or e.get('applyType',1)!=1:raise UnsupportedCombat('Only unambiguous unavoidable native unit-value queries are implemented: '+id)
 if kind==12 and (len(params&set(QUERY_STATS))!=1 or e.get('applyType',1)!=1):raise UnsupportedCombat('Only unavoidable single-stat queries are implemented: '+id)
 # RecoveryModule13E71C6 dispatches health/shield/cooldown directly to
 # their branches. Cooldown13E7407..7956 does not inspect UNRESISTABLE;
 # only speed fill13E7964 reads application/resistance flags.
 if kind==2 and len(params&{'HEALTH','SHIELD','SPEED_FILL','ABILITY_COOLDOWN'})!=1:raise UnsupportedCombat('Ambiguous recovery: '+id)
 if kind==2 and 'PRIORITY' in params and 'SPEED_FILL' not in params:raise UnsupportedCombat('Native priority is only connected for speed-fill recovery: '+id)
 if kind==2 and 'RECOVER_ABILITIES_TAG' in params and 'ABILITY_COOLDOWN' not in params:raise UnsupportedCombat('Ability-tag filtering requires native cooldown recovery: '+id)
 if kind==2 and 'ABILITY_COOLDOWN' in params and e.get('applyType',1)!=1:raise UnsupportedCombat('Resistible cooldown recovery is not connected: '+id)
 if kind==8 and len(params&set(MOD_STATS))!=1:raise UnsupportedCombat('Unsupported stat modification: '+id)
 if kind==20 and ('MAX_HEALTH' not in params or len(params&{'MIN_HEALTH_LIMIT','MAX_HEALTH_LIMIT'})!=1):raise UnsupportedCombat('Unsupported health limit: '+id)
 if kind==27 and len(params&{'VICTORY','DEFEAT','DRAW'})!=1:raise UnsupportedCombat('Ambiguous scripted resolution: '+id)
 if kind not in (9,46) and e.get('effectReference'):raise UnsupportedCombat('Leaf effect has children: '+id)
 if kind==9 and not e.get('triggerCondition') and (e.get('descriptiveTag') or e.get('expirationCondition')):raise UnsupportedCombat('Untriggered persistent marker lifetime is not verified: '+id)
 for target in e.get('target',[]):
  copy=deepcopy(target);copy['statValue']=[]
  if type(copy.get('forceAlignment',[])) is not list or any(type(value) is not int or value not in (1,2,3) for value in copy.get('forceAlignment',[])):raise UnsupportedCombat('Unknown native alignment criterion: '+id)
  copy['forceAlignment']=[]
  try:target_rules.unit_class_criteria(copy.get('unitClass',[]))
  except ValueError as error:raise UnsupportedCombat(str(error)+': '+id) from error
  copy['unitClass']=[]
  if copy.get('unitSelect') in (3,5,7,8):copy['unitSelect']=1
  if copy.get('unitSelect') in (9,10):copy['unitSelect']=1
  for key in ('activeEffectTagCriteria','requiredActiveEffectTagCriteria'):
   copy[key]=[]
  # Native category lists use OR for positive categories, with exclusions
  # filtering that union. RequiredCategory remains a separate predicate.
  for key in ('category','requiredCategory'):
   category=copy.get(key)
   if category and not category.get('exclude') and not category.get('categoryId'):category['category']=[]
  try:rules.validate_target(copy)
  except rules.UnsupportedRule as error:raise UnsupportedCombat(str(error))
  try:target_rules.stat_ranges(target.get('statValue',[]))
  except ValueError as error:raise UnsupportedCombat(str(error)+': '+id) from error
 for ref in e.get('effectReference',[]):
  if any(type(i)!=int or i<0 for i in ref.get('contextIndex',[])):raise UnsupportedCombat('Invalid reference context: '+id)
  if ref['id'] not in effects:raise UnsupportedCombat('Missing native effect: '+ref['id'])
  # Child modules are admitted at the actual native trigger boundary.
  if defer_triggered_effects and kind==9 and e.get('triggerCondition'):continue
  validate_effect(effects,ref['id'],path+(id,),defer_triggered_effects=defer_triggered_effects)

def ability_plan(id,tier=-1,data=None,passive=False,*,defer_triggered_effects=False):
 data=data or catalogue();ability=data['ability'].get(id)
 if not ability:raise UnsupportedCombat('Unknown native ability: '+id)
 if type(tier)!=int or tier< -1 or tier>=len(ability.get('tier',[])):raise UnsupportedCombat('Unknown native ability tier')
 # Active PerformMove -> ActivateAbility -> ApplyAbilityImmediately ->
 # ApplyEffects does not evaluate AbilityDO.Triggers. Those definitions
 # belong to triggered/passive registration, not an active-move chance gate.
 # Source build0.41.1: 1C481B0,18D18C0,18D1AD0,18D1F20.
 if (passive and ability.get('triggerCondition')) or ability.get('ultimateChargeRequired') or ability.get('blockingEffectId'):raise UnsupportedCombat('Ability activation/charge handler: '+id)
 # ApplyUniqueAbilities1C434D0 dispatches every actual unique context using
 # moveType6, without an AbilityType filter. Some real contract references
 # use protocol REINFORCEMENT9 here. This phase is distinct from activated
 # input; keep trigger/ultimate/blocking/cooldown and effect guards above.
 if ability.get('abilityType',7) not in ((7,8,9,10,11) if passive else (7,10)) or ability.get('cooldownType',1) not in ((1,2) if passive else (1,)):raise UnsupportedCombat('Passive/reinforcement/speed cooldown activation: '+id)
 selected=ability['tier'][tier] if tier>=0 else ability
 if selected.get('blockingEffectId'):raise UnsupportedCombat('Tier blocking effect: '+id)
 refs=selected.get('effectReference',[])
 if not refs:raise UnsupportedCombat('No native ability effects: '+id)
 for ref in refs:
  if any(type(i)!=int or i<0 for i in ref.get('contextIndex',[])):raise UnsupportedCombat('Invalid ability context: '+id)
  validate_effect(data['effect'],ref['id'],defer_triggered_effects=defer_triggered_effects)
 try:maximum,cooldown_type=turns.cooldown_definition(ability,tier)
 except turns.UnsupportedTurn as error:raise UnsupportedCombat(str(error)) from error
 return dict(id=id,tier=tier,references=refs,cooldown=maximum,cooldownType=cooldown_type)

class CombatRuntime:
 """Transactional, externally driven ability replay; deliberately no run/submit."""
 def __init__(self,units,data=None,*,defer_triggered_effects=False):
  if type(defer_triggered_effects)!=bool:raise UnsupportedCombat('Explicit triggered-effect execution mode is required')
  self.defer_triggered_effects=defer_triggered_effects
  from journey_observations import ObservationTrace
  self.data=data or catalogue();self.units={u.id:u for u in units};self.trace=ObservationTrace();self.outcome=None
  if len(self.units)!=len(units):raise ValueError('Duplicate combat unit IDs')
  for u in units:
   if type(u.squad_role)!=int or u.squad_role not in (1,2,3,4,5):raise UnsupportedCombat('Native squad role is unknown')
   if u.squad_position_priority is not None and (type(u.squad_position_priority)!=int or not -(1<<31)<=u.squad_position_priority<1<<31):raise UnsupportedCombat('Native squad position priority is invalid')
   if u.combat_type is not None and (type(u.combat_type)!=int or u.combat_type not in (1,2)):raise UnsupportedCombat('Native combat type is invalid')
   if not set(map(str,range(1,63)))<=set(u.stats):raise UnsupportedCombat('Complete native query values are required')
   for value in u.stats.values():f32(value)
   if u.stat(1)<=0 or u.stat(28)<0 or u.alive!=(u.health>0):raise UnsupportedCombat('Native health/protection state is inconsistent')
   if type(u.level)!=int or not 1<=u.level<=85:raise UnsupportedCombat('Native unit level is unknown')
   for value,maximum in ((u.health,u.stat(1)),(u.protection,u.stat(28))):
    if not math.isfinite(value) or value!=int(value) or not 0<=value<=maximum:raise UnsupportedCombat('Native survival pool is invalid')
  self.scripts=rules.RuleRuntime(self.data['effect'],units)
  self.full_encounter_ready=False;self.native_draw_order_verified=False
  self.opening_applied=set();self._event_depth=0;self._event_budget=4096;self._active_tape=None;self._distinct_line=0
  self._counter_frame=None;self.native_targeting=None;self.criteria=criteria.Criteria();self.deaths={}
  self.action_states={u.id:turns.ActionState(u.id) for u in units}
  self.round_state=turns.RoundState()
  self.turn_priority=[] # Fresh controller queue; granting turns is unsupported.
  self.turn_machine=None
  self.native_scripted_outcome_build=None
  self.native_scripted_outcome_allowed=()
  self.native_scripted_outcome_events=[]
  self.native_critical_constants=None # Explicit captured GameConstants, not UI critical percentages.
  self.native_allow_chance_mechanics=None
  self.native_resistance_config=None
  self.native_rng=None
  self.native_random_streams=None
  self.native_ability_context=None
  self._seeded_trigger_keys=[]
  self.native_death_mode=None;self.native_death_units={}
  self.death_statistics=death_callbacks.DeathStatistics()
  self.native_recovery_mode=None;self.native_recovery_admissions={};self.native_recovery_blackboard_bounds={}
  self.native_heal_mode=None;self.native_heal_admissions={};self.native_heal_blackboard_bounds={}
  self.character_deaths={}
  self.character_death_waits={}
  self.native_death_wait_profiles={};self.native_character_schedulers={}
  self.native_death_frame_time=None;self.native_attacking_units=None
  self.attack_registrations=attack_registrations.AttackRegistrations({id:[] for id in self.units},{id:[] for id in self.units})
  self.native_attacking_units=self.attack_registrations.attacking_units
  self.native_player_successful_evasions=0
  self.native_statistics_units={};self.battle_statistics=None
  self.battle_tracking=None;self.move_statistics=None;self.native_original_basic_ids={}
  self.native_move_callbacks=None;self.native_move_observers=None
  self._damage_critical_stack=[]
  self.native_unscathed_latches={}
  self.native_health_limit_epsilon=None
  self.native_damage_modifier_epsilon=None
  self.native_recovery_modifier_epsilon=None
  self.native_input_battle_type=None
  self.native_battle_type_query_profile={}
  self.native_blackboard_epsilon=None;self.native_blackboard_bounds=None
  self.native_unique_context_order=[]
  self.native_squad_blackboards=None;self.native_coliseum_score=None
  self.native_coliseum_points=None
  self.native_source_damage_settings=None;self.native_source_damage_controller_deltas=None
  self.native_source_damage_is_era_battle=None
  self.native_bonus_identities=None;self.native_selected_targets=None;self.native_bonus_callbacks=None
  self.native_bonus_move_queues=None

 def configure_native_bonus_moves(self,selected_targets,*,select_enemy,before_move,finish_evaluate):
  """Bind actual retained controller targets and functional headless callbacks.

  Callbacks receive this runtime, so transactional copies never close over a
  different mutable runtime. The real actor basic and shared RNG remain owned
  by PerformBonusMove's bounded bridge. Unknown continuations stay guarded.
  """
  if type(selected_targets) is not dict or set(selected_targets)!=set(self.units):raise UnsupportedCombat('Actual selected targets are required for every native controller')
  clean={}
  for owner,targets in selected_targets.items():
   if type(targets) is not dict or set(targets)!={'enemy','ally'}:raise UnsupportedCombat('Both native selected-target fields are required')
   for key,identity in targets.items():
    if identity is not None and (type(identity) is not str or identity not in self.units or (self.units[owner].side==self.units[identity].side)!=(key=='ally')):raise UnsupportedCombat('Native selected target does not match its side')
   clean[owner]=dict(targets)
  if any(not callable(callback) for callback in (select_enemy,before_move,finish_evaluate)):raise UnsupportedCombat('Native bonus target, view and finish callbacks are required')
  try:identities=bonus_runtime.DefinitionIdentities(self.data)
  except bonus_runtime.UnsupportedBonusRuntime as error:raise UnsupportedCombat(str(error)) from error
  self.native_bonus_identities=identities;self.native_selected_targets=clean
  self.native_bonus_callbacks=dict(select=select_enemy,before=before_move,finish=finish_evaluate)
  self.native_bonus_move_queues={owner:[] for owner in self.units}

 def configure_native_squad_blackboards(self,*,epsilon,score=None,encounter_id=None):
  boards=squad_blackboard.SquadBlackboards(epsilon=epsilon)
  if score is not None:
   from coliseum_battle_score import ScoreAccumulator
   if not isinstance(score,ScoreAccumulator) or not isinstance(encounter_id,str) or not encounter_id:raise UnsupportedCombat('Actual Coliseum score source and encounter identity are required')
  self.native_squad_blackboards=boards
  self.native_coliseum_score=score;self.native_coliseum_encounter_id=encounter_id

 def _squad_blackboard_changed(self):
  if self.native_coliseum_score is not None:
   if self.turn_machine is None:raise UnsupportedCombat('Native encounter status is unavailable for Coliseum scoring')
   if self.turn_machine.status!=1:return
   self.native_coliseum_score.observe(self.native_coliseum_encounter_id,self.native_squad_blackboards.values['player'],encounter_status=self.turn_machine.status)

 def configure_native_source_damage(self,settings,controller_deltas,*,is_era_battle):
  """Bind actual metadata and freshly initialized cached controller state.

  IsEraUnit is copied from the global IsEraBattle transition flag for every
  native actor. Levels/relic tiers are read from the current actual unit at
  each damage checkpoint. The legacy component path stays available only
  outside connected type11 input when this explicit profile is absent.
  """
  try:source_damage.validate_settings(settings)
  except (ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
  if self.data.get('version')!=settings.version:raise UnsupportedCombat('Source-damage settings do not match the native decoder')
  if type(is_era_battle) is not bool or not isinstance(controller_deltas,source_damage.ControllerDeltas):raise UnsupportedCombat('Actual global Era flag and cached damage-controller state are required')
  if type(controller_deltas.relic_enabled) is not bool or type(controller_deltas.era_enabled) is not bool:raise UnsupportedCombat('Actual cached damage-controller enabled flags are required')
  # BattleUnits.Initialize1D7DA10 disables relic deltas in Era battles;
  #1D7DAFD copies EraLevelDeltaTableEnabled into the independent Era flag.
  if controller_deltas.relic_enabled!=(settings.relic_level_delta_enabled and not is_era_battle) or controller_deltas.era_enabled!=settings.era_level_delta_table_enabled:raise UnsupportedCombat('Cached damage-controller flags differ from actual native initialization')
  self.native_source_damage_settings=deepcopy(settings)
  self.native_source_damage_controller_deltas=deepcopy(controller_deltas)
  self.native_source_damage_is_era_battle=is_era_battle

 def _native_source_damage_inputs(self,unit):
  if unit.side not in ('player','opponent'):raise UnsupportedCombat('Actual native damage unit owner is unavailable')
  return source_damage.UnitInputs(self.native_source_damage_is_era_battle,unit.level,
      getattr(unit,'native_era_level',None),getattr(unit,'native_relic_tier',None),0 if unit.side=='player' else 1)

 def configure_native_coliseum_points(self,configuration,mission,battle_data):
  """Native InitializePoints for this actual fresh type11 entry, before opening."""
  if getattr(self,'native_input_connected',False) is not True or type(getattr(self,'native_input_battle_type',None)) is not int or self.native_input_battle_type!=11:raise UnsupportedCombat('Actual connected Coliseum constructor inputs are required')
  if self.native_coliseum_points is not None:raise UnsupportedCombat('This Coliseum attempt already has initialized points')
  encounter=getattr(self,'native_current_encounter_id',getattr(self,'native_battle_data_encounter_id',None))
  try:
   coliseum_configuration.validate_bound(configuration,self.data.get('version'),11,mission,encounter)
   if getattr(self,'native_coliseum_encounter_id',None)!=encounter:raise UnsupportedCombat('Coliseum score and constructor encounter identities differ')
   previous=getattr(self,'native_input_mission',None)
   if previous is not None and previous!=mission:raise UnsupportedCombat('Coliseum mission differs from the held native constructor input')
   initialized=coliseum_encounter.initialize_points(mission,self.native_coliseum_score,battle_data,squad_blackboards=self.native_squad_blackboards)
  except (ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
  self.native_coliseum_configuration=deepcopy(configuration)
  self.native_input_mission=deepcopy(mission)
  self.native_coliseum_points=initialized

 def _copy(self):
  # A fixture/catalogue overlay may replace data.effect after construction.
  # The rule interpreter's original definitions are equally immutable; do not
  # copy that entire catalogue through its separate alias on every move.
  from journey_observations import copy_observations
  memo={id_builtin(self.data):self.data,id_builtin(self.data['effect']):self.data['effect'],id_builtin(self.scripts.effects):self.scripts.effects}
  # Trace rows are plain diagnostic dictionaries, predominantly scalar. Copy
  # them with the same memo before the object graph so active tape aliases and
  # any nested gameplay references retain normal deep-copy/rollback semantics.
  copy_observations(self.trace,memo)
  return deepcopy(self,memo)

 def advance_timed_combat(self,**observations):
  from journey_timed_combat import advance_timed_combat
  return advance_timed_combat(self,**observations)

 def _require_round_finished(self):
  if self.round_state.pending_owner is not None:raise UnsupportedCombat('Finish the pending native round before another combat operation')

 def configure_native_scripted_outcomes(self,*,native_build,allowed_overrides=(3,)):
  """Admit source-ported status-override writes before any gameplay.

  Current connected Coliseum admission is DEFEAT only. The isolated leaf
  component also describes other native flags; their complete victory/star
  routing is not silently admitted by this configuration.
  """
  if self.trace or self.deaths or self.native_scripted_outcome_events:raise UnsupportedCombat('Configure native scripted outcomes before gameplay')
  if native_build!=scripted_outcome.BUILD or type(allowed_overrides) is not tuple or allowed_overrides!=(3,):raise UnsupportedCombat('Only source-qualified native scripted defeat is admitted')
  self.native_scripted_outcome_build=native_build;self.native_scripted_outcome_allowed=allowed_overrides

 def validate_native_scripted_outcome(self,*,require_recording=False):
  """Validate sealed gameplay provenance, never a diagnostic terminal integer."""
  events=self.native_scripted_outcome_events
  if self.native_scripted_outcome_build!=scripted_outcome.BUILD or self.native_scripted_outcome_allowed!=(3,) or type(events) is not list or not events:raise UnsupportedCombat('Actual executed native scripted outcome is required')
  if type(require_recording) is not bool:raise UnsupportedCombat('Explicit native scripted recording requirement is required')
  recorder=getattr(self,'native_recording',None)
  if require_recording and not isinstance(recorder,native_records.NativeRecorder):raise UnsupportedCombat('Native scripted outcome requires its actual record controller')
  for event in events:
   if not isinstance(event,scripted_outcome.NativeExecution) or event.native_build!=self.native_scripted_outcome_build or event.data_version!=self.data.get('version') or event.owner not in self.units:raise UnsupportedCombat('Native scripted execution identity is unavailable')
   effect=self.data['effect'].get(event.effect_id)
   try:
    if scripted_outcome.effect_digest(effect)!=event.effect_digest:raise UnsupportedCombat('Native scripted definition changed after execution')
    if type(event.context_value) is not float:raise UnsupportedCombat('Native scripted context value is absent')
    scalar=f32(event.context_value);params=set(effect.get('param',[]))
    if 'CONTEXTUAL_EXECUTE' in params and abs(scalar)<f32(.000001) or 'CONTEXTUAL_SKIP' in params and scalar>0:raise UnsupportedCombat('Native scripted contextual gate did not admit execution')
    actual=scripted_outcome.resolve(victory='VICTORY' in params,defeat='DEFEAT' in params,draw='DRAW' in params,
      additive_amount=amount(effect,'additiveAmountDecimal'),qualified_targets=event.qualified_targets,
      chance_failures=event.chance_failures,native_build=event.native_build)
   except scripted_outcome.UnsupportedScriptedOutcome as error:raise UnsupportedCombat(str(error)) from error
   if actual!=event.resolution or actual.override not in self.native_scripted_outcome_allowed or any(identity not in self.units for identity in event.qualified_targets):raise UnsupportedCombat('Native scripted override disagrees with actual execution')
   if event.record_ordinal is not None:
    if type(event.record_ordinal) is not int or not isinstance(recorder,native_records.NativeRecorder) or not 0<=event.record_ordinal<len(recorder.invocations) or recorder.invocations[event.record_ordinal]!=event.record_token or event.record_token[0]!='BattleEffectRecordDO':raise UnsupportedCombat('Native scripted effect-record invocation is unavailable')
   elif require_recording or event.record_token is not None:raise UnsupportedCombat('Native scripted effect-record provenance is absent')
  latest=events[-1]
  if self.turn_machine is None or self.turn_machine.override!=latest.resolution.override or self.turn_machine.victory_star_override!=latest.resolution.victory_star_override:raise UnsupportedCombat('Native scripted FSM override changed without an executing module')
  return latest

 def install_script(self,handler,owner):
  self._require_round_finished()
  refs=handler.get('effectReferences') or [dict(id=id) for id in handler.get('effectRefs',[])]
  if not refs or owner not in self.units:raise UnsupportedCombat('Missing script effects or owner')
  for ref in refs:validate_effect(self.data['effect'],ref['id'],defer_triggered_effects=self.defer_triggered_effects)
  shadow=self._copy();context=[];tape=DecisionTape()
  for ref in refs:shadow._effect(ref['id'],owner,None,context,ref.get('contextIndex',[]),tape)
  self.__dict__.update(shadow.__dict__)

 def _emit(self,event,recipient=None,value='',*,before=None,after=None,maximum=None,selected=None,associated=None,event_tags=None):
  self._emit_batch([(event,recipient)],value,before=before,after=after,maximum=maximum,selected=selected,associated=associated,event_tags=event_tags)

 def _emit_batch(self,signals,value='',*,before=None,after=None,maximum=None,selected=None,associated=None,event_tags=None):
  if any(event in GUARDED_EVENT_PRODUCERS for event,_ in signals):raise UnsupportedCombat('Native flee/summon event producers are not implemented')
  # ProcessDirectedGroupedCondition gathers every recipient's conditions before
  # one priority sort. Separate _emit calls would change cross-unit ordering.
  self._event_budget-=1
  if self._event_budget<0 or self._event_depth>=64:raise UnsupportedCombat('Native event recursion/budget limit')
  pending=[]
  for event,recipient in signals:
   self.trace.append(dict(event=event,recipient=recipient,value=value))
   for u in self.units.values():
    if recipient is not None and recipient!=u.id:continue
    if associated is not None and associated not in self.units:raise UnsupportedCombat('Unknown directed-event associate')
    category_source=self.units[associated] if associated is not None else u
    payload=tuple(event_tags) if event_tags else (value,) if value else None
    signal=conditions.Event(event,payload,frozenset(category_source.categories),before,after,maximum,associated is not None)
    snapshot=list(u.effects)
    for p in snapshot:self._prepare_conditions(p)
    if isinstance(self._active_tape,SeededDecisions):
     identities=[id_builtin(status) for p in snapshot for status in p.trigger_states]
     if len(identities)!=len(set(identities)):raise UnsupportedCombat('Shared native condition-instance registration requires grouped completion')
    # Native Initialize registers each owner's trigger tracker before expiration
    # (1AE8864/1AE8885). Stable descending priority preserves that tie order.
    for expire in (False,True):
     for p in snapshot:
      for status in (p.expiry_states if expire else p.trigger_states):
       if status.consume(signal):pending.append((status.priority,u,p,status,expire,event))
  self._event_depth+=1
  try:
   for _,u,p,status,expire,event in sorted(pending,key=lambda row:-row[0]):
    if not any(x is p for x in u.effects):continue
    # TriggerConditionMet1AEDA43 / ExpirationConditionMet1AECD59 log
    # once at the real completed tracker callback, before child/removal work.
    native_records.invoke(self,'BattleConditionRecordDO')
    if expire:self._remove_persistent(u,p)
    else:
     e=self.data['effect'][p.id];self.trace.append(dict(effect=p.id,action='triggered',target=u.id,event=event))
     context=[];tape=self._active_tape or DecisionTape()
     # PersistentData.Initialize clones each BattleConditionDO. Equal
     # effect IDs/type/value do not make those distinct trackers one group.
     key=(u.id,id_builtin(status))
     if isinstance(tape,SeededDecisions):
      if key in self._seeded_trigger_keys or sum(not row[4] and row[1].id==u.id and row[3] is status for row in pending)>1:raise UnsupportedCombat('Native shared condition-instance completion is not implemented')
      self._seeded_trigger_keys.append(key)
     # Native SortAndFireConditions1730598..17305BE forwards the directed
     # event's associate. It is independent of the UI-selected target.
     # Persistent.ApplyEffect1AEE6CB passes the affected holder as owner.
     # Creator retains the original applier, but only explicit source/stat
     # override flags substitute it; only the four Pirate percentage leaves
     # currently admit the creator source path.
     try:
      for ref in e.get('effectReference',[]):
       validate_effect(self.data['effect'],ref['id'],defer_triggered_effects=self.defer_triggered_effects)
       if isinstance(tape,SeededDecisions):self._seeded_triggered_child(ref,u,p,selected,context,tape,associated)
       else:self._effect(ref['id'],u.id,selected,context,ref.get('contextIndex',[]),tape,condition_target=associated,stacking_line=p.stacking_line,effect_reference=ref,creator_id=p.source)
     finally:
      if isinstance(tape,SeededDecisions):self._seeded_trigger_keys.pop()
     status.reset()
  finally:self._event_depth-=1

 def _death_checkpoint_guard(self,unit):
  if unit not in self.deaths:raise UnsupportedCombat('No native damage-path death latch')
  if self.units[unit].health>0:raise UnsupportedCombat('Death/revive health-state interaction is not implemented')

 def _death_started_conditions(self,unit):
  self._death_checkpoint_guard(unit);latch=self.deaths[unit]
  if latch.started_conditions_replayed:raise UnsupportedCombat('Death-start conditions already replayed')
  # AssignSquad1D7F02B binds Units.OnUnitDied to OnUnitDeathStarted,
  # NOT OnUnitDeathFinished. It broadcasts grouped death conditions through
  # Priority.OnUnitDied before Dead Idle later fires the victim's own DEATH.
  if self.native_targeting is not None:player_main=set(self.native_targeting.members['player'])
  elif any(u.squad_role==5 for u in self.units.values()):raise UnsupportedCombat('Native reinforcement membership is unavailable')
  else:player_main={u.id for u in self.units.values() if u.side=='player'}
  victim_player=unit in player_main
  self._emit_batch([(20 if (u.id in player_main)==victim_player else 19,u.id) for u in self.units.values() if u.id!=unit],associated=unit)
  latch.started_conditions_replayed=True
  self.trace.append(dict(action='native death-start conditions replayed',unit=unit))

 def _death_finished_conditions(self,unit):
  self._death_checkpoint_guard(unit);latch=self.deaths[unit]
  if not latch.started_conditions_replayed:raise UnsupportedCombat('Replay native death-start conditions before death finish')
  if latch.conditions_replayed:raise UnsupportedCombat('Death conditions already replayed')
  self._emit(21,unit,associated=latch.killer,event_tags=latch.tags)
  latch.conditions_replayed=True
  self.trace.append(dict(action='native death-finish conditions replayed',unit=unit))

 def configure_native_headless_death_callbacks(self,mode,unit_flags):
  """Admit an explicit native no-op-view PvE profile, not an inferred renderer."""
  if not isinstance(mode,death_callbacks.CallbackMode):raise UnsupportedCombat('Explicit native death-callback profile is required')
  try:mode.validate()
  except (death_callbacks.UnsupportedDeathCallbacks,AttributeError) as error:raise UnsupportedCombat(str(error)) from error
  if self.native_targeting is None:raise UnsupportedCombat('Native main-controller membership is required for death callbacks')
  main=set(self.native_targeting.members['player'])|set(self.native_targeting.members['opponent'])
  if main!=set(self.units) or any(u.squad_role==5 or u.combat_type!=1 for u in self.units.values()):raise UnsupportedCombat('Only captured main character death callbacks are admitted')
  if not isinstance(unit_flags,dict) or set(unit_flags)!=main:raise UnsupportedCombat('Explicit native lifecycle flags are required for every unit')
  if self.deaths:raise UnsupportedCombat('Configure native death callbacks before any damage-path death')
  states={}
  for id,flags in unit_flags.items():
   if not isinstance(flags,dict) or set(flags)!={'summoned','transformed','active'}:raise UnsupportedCombat('Complete native lifecycle flags are required')
   state=death_callbacks.UnitCallbacks(id,0 if id in self.native_targeting.members['player'] else 1,**flags)
   try:state.validate()
   except death_callbacks.UnsupportedDeathCallbacks as error:raise UnsupportedCombat(str(error)) from error
   states[id]=state
  self.native_death_mode=deepcopy(mode);self.native_death_units=states
  for id,state in states.items():self.units[id].summoned=state.summoned;self.units[id].transformed=state.transformed

 def _native_death_started(self,unit):
  if self.native_death_mode is None:return self._death_started_conditions(unit)
  self._death_checkpoint_guard(unit)
  def record_statistics(state):
   self.death_statistics.unit_died(state)
   if self.battle_statistics is not None:self.battle_statistics.unit_died(self._statistics_unit(state.id))
   if self.battle_tracking is not None and self._statistics_unit(state.id).owner==1:self.battle_tracking.opponent_unit_died()
  try:death_callbacks.death_started(self.native_death_mode,self.native_death_units[unit],record_statistics=record_statistics,grouped_conditions=lambda state:self._death_started_conditions(state.id))
  except death_callbacks.UnsupportedDeathCallbacks as error:raise UnsupportedCombat(str(error)) from error
  self._death_checkpoint_guard(unit)
  self.trace.append(dict(action='native headless death-start callbacks executed',unit=unit,enemyDeathsThisTurn=self.death_statistics.current_enemy_deaths_per_turn))

 def _native_death_finished(self,unit,evaluation):
  if self.native_death_mode is None:return self._death_finished_conditions(unit)
  required={'views','module','time_ran_out','portrait_animating','encounter_over','is_pvp','prevent_before_move','check_queues'}
  def current_evaluation():
   value=evaluation(self) if callable(evaluation) else evaluation
   if not isinstance(value,dict) or not required<=value.keys() or value.keys()-required-{'shutdown'}:raise UnsupportedCombat('Actual idle-evaluation observations are required at native death finish')
   return value
  if not callable(evaluation):current_evaluation()
  if self.units[unit].summoned is not False or self.units[unit].transformed is not False:raise UnsupportedCombat('Native summon/transformation death callbacks are not implemented')
  try:death_callbacks.death_finished(self.native_death_mode,self.native_death_units[unit],own_death=lambda state:self._death_finished_conditions(state.id),fsm_finished=lambda state:self._death_finished_turn_subscriber(state.id),evaluate_idle=lambda state:self._evaluate_turn_conditions(**current_evaluation()))
  except death_callbacks.UnsupportedDeathCallbacks as error:raise UnsupportedCombat(str(error)) from error
  self.trace.append(dict(action='native headless death-finish and idle callbacks executed',unit=unit,active=self.native_death_units[unit].active,nextState=self.turn_machine.next_state,immediateState=self.turn_machine.immediate_state))

 def _pending_death_lifecycle(self):
  for id,u in self.units.items():
   if id in self.deaths:
    latch=self.deaths[id]
    if u.health>0 or not latch.started_conditions_replayed or not latch.conditions_replayed or not death_callbacks.callbacks_complete(self.native_death_units.get(id)):return True
   elif not u.alive or u.health<=0:return True
  return False

 def configure_native_battle_statistics(self,units,*,original_basic_ids=None):
  """Provide actual native unit IDs and ordered categories before callbacks."""
  if self.native_death_mode is None:raise UnsupportedCombat('Native functional death/owner profile is required for statistics')
  if self.trace or self.deaths or self.criteria.abilities or self.criteria.effects:raise UnsupportedCombat('Configure native statistics before executing combat checkpoints')
  if not isinstance(units,dict) or set(units)!=set(self.units):raise UnsupportedCombat('Native statistics identity is required for every current controller')
  for id,description in units.items():
   if not isinstance(description,results.StatisticsUnit) or description.key!=id:raise UnsupportedCombat('Explicit native statistics unit is required')
   try:description.validate()
   except results.UnsupportedResult as error:raise UnsupportedCombat(str(error)) from error
   owner=0 if id in self.native_targeting.members['player'] else 1
   if description.owner!=owner or set(description.categories)!=self.units[id].categories:raise UnsupportedCombat('Native statistics categories/owner disagree with the controller')
  if original_basic_ids is not None:
   if not isinstance(original_basic_ids,dict) or set(original_basic_ids)!=set(self.units) or any(type(value)!=str or not value for value in original_basic_ids.values()):raise UnsupportedCombat('Original native UnitDO basic definition is required for every controller')
  self.native_statistics_units=deepcopy(units);self.battle_statistics=results.BattleStatistics();self.battle_tracking=turn_statistics.TrackingState()
  self.native_original_basic_ids=dict(original_basic_ids or {});self.move_statistics=turn_statistics.MoveStatistics() if original_basic_ids is not None else None

 def configure_native_unscathed(self,*,fresh_units,observations=None):
  """Preserve native initialization or actual captured damage-latch values."""
  if type(fresh_units)!=bool:raise UnsupportedCombat('Native initialization/checkpoint mode must be explicit')
  if fresh_units:
   if observations is not None or self.trace or self.deaths:raise UnsupportedCombat('Fresh unscathed initialization must precede all combat callbacks')
   self.native_unscathed_latches={id:final_state.UnscathedLatch.initialized() for id in self.units}
  else:
   if not isinstance(observations,dict) or set(observations)!=set(self.units):raise UnsupportedCombat('Actual unscathed observations are required for every controller')
   try:latches={id:final_state.UnscathedLatch.checkpoint(value) for id,value in observations.items()}
   except results.UnsupportedResult as error:raise UnsupportedCombat(str(error)) from error
   self.native_unscathed_latches=latches

 def configure_native_move_callbacks(self,profile,observers):
  """Install the intentional fresh headless actor/module callback profile."""
  if self.trace or self.deaths or self.criteria.abilities:raise UnsupportedCombat('Configure move callbacks before executing combat')
  if not isinstance(profile,move_finish.OrdinaryPveSpecialProfile) or not isinstance(observers,move_finish.FreshAbilityObservers):raise UnsupportedCombat('Explicit native special/ability observer profiles are required')
  try:profile.validate();observers.validate()
  except move_finish.UnsupportedMoveFinish as error:raise UnsupportedCombat(str(error)) from error
  self.native_move_callbacks=move_finish.OrdinaryPveSpecials(deepcopy(profile));self.native_move_observers=deepcopy(observers)

 def _native_special_started(self,owner,ability):
  self.native_move_callbacks.module_started(owner,0 if self.units[owner].side=='player' else 1,ability=ability)

 def _native_special_finished(self,owner):
  self.native_move_callbacks.module_finished(owner,0 if self.units[owner].side=='player' else 1)

 def _move_evaluation(self,evaluation):
  value=evaluation(self) if callable(evaluation) else evaluation
  if not isinstance(value,dict) or 'decisions' in value:raise UnsupportedCombat('Functional native turn-evaluation inputs are required')
  return self._evaluate_turn_conditions(**value)

 def _statistics_unit(self,id):
  description=self.native_statistics_units.get(id)
  if description is None or set(description.categories)!=self.units[id].categories:raise UnsupportedCombat('Current native statistics identity/category order is unavailable')
  return description

 def _all_pending_deaths_scheduled(self):
  """Permit committed timed deaths without pretending their finish ran."""
  if not self.native_death_wait_profiles:return False
  for id,u in self.units.items():
   if id in self.deaths:
    if u.health>0:return False
    if death_callbacks.callbacks_complete(self.native_death_units.get(id)):continue
    state=self.native_character_schedulers.get(id);callbacks=self.native_death_units.get(id)
    if state is None or not state.started or callbacks is None or not callbacks.started_complete:return False
   elif not u.alive or u.health<=0:return False
  return True

 def configure_native_encounter_recovery(self,mode,admissions,blackboard_bounds):
  """Admit captured recovery constants, lifecycle fields and key bounds."""
  if not isinstance(mode,encounter_recovery.RecoveryMode):raise UnsupportedCombat('Explicit native encounter-recovery mode is required')
  try:mode.validate()
  except (encounter_recovery.UnsupportedEncounterRecovery,ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
  if self.native_targeting is None:raise UnsupportedCombat('Native player-list membership is required for encounter recovery')
  players=set(self.native_targeting.members['player'])
  if not isinstance(admissions,dict) or set(admissions)!=players or not isinstance(blackboard_bounds,dict) or set(blackboard_bounds)!=players:raise UnsupportedCombat('Current lifecycle fields and recent-recovery key bounds are required for every native player')
  for id in players:
   if self.units[id].combat_type!=mode.combat_type or not isinstance(admissions[id],encounter_recovery.UnitAdmission):raise UnsupportedCombat('Native recovery character profile is incomplete')
   if self.units[id].health>0:
    try:admissions[id].validate(self.units[id],allow_generated_bonus_shields=True)
    except encounter_recovery.UnsupportedEncounterRecovery as error:raise UnsupportedCombat(str(error)) from error
   bounds=blackboard_bounds[id]
   if not isinstance(bounds,tuple) or len(bounds)!=2:raise UnsupportedCombat('Explicit current native blackboard bounds are required')
   try:
    if any(value is not None and not math.isfinite(f32(value)) for value in bounds) or all(value is not None for value in bounds) and bounds[0]>bounds[1]:raise ValueError()
   except (ValueError,TypeError,OverflowError):raise UnsupportedCombat('Invalid native blackboard bounds') from None
  self.native_recovery_mode=deepcopy(mode);self.native_recovery_admissions=deepcopy(admissions);self.native_recovery_blackboard_bounds=deepcopy(blackboard_bounds)

 def _process_native_encounter_recovery(self):
  mode=self.native_recovery_mode
  if mode is None:raise UnsupportedCombat('Native encounter-recovery profile is not configured')
  def admit(u):
   u.alive=u.health>0
   if u.id in self.deaths and u.health>0:raise UnsupportedCombat('Native encounter recovery cannot clear a death latch or revive a unit')
   if any(p.kind==20 for p in u.effects) and self.native_health_limit_epsilon is None:raise UnsupportedCombat('Native health-limit aggregation requires explicit Mathf.Epsilon')
   # Source-backed MODIFY_RECOVER33 does not alter direct Unit.ApplyHeal;
   # recovery-effect modules query it separately at their four discriminators.
   if any(p.kind not in (3,4,6,8,9,18,20,29,33) for p in u.effects):raise UnsupportedCombat('Native encounter recovery persistent family is not implemented')
   return self.native_recovery_admissions[u.id]
  def condition(u,event,**payload):
   u.alive=u.health>0;self._emit(event,u.id,**payload)
  def set_blackboard(u,key,value):
   old=u.blackboard.get(key);value=f32(value)
   if key in u.blackboard:
    minimum,maximum=self.native_recovery_blackboard_bounds[u.id]
    if minimum is not None:value=max(f32(minimum),value)
    if maximum is not None:value=min(f32(maximum),value)
   u.blackboard[key]=value;u.blackboard_sources[key]=None
   self.trace.append(dict(action='native encounter recovery blackboard set',unit=u.id,name=key,before=old,after=value,sourceEffect=None))
  hooks=encounter_recovery.RecoveryHooks(lambda u,stat:u.stat(stat),lambda u,maximum,upper:self._native_health_limit(u,maximum,upper),condition,set_blackboard,admit,shield_depleted=lambda u,tracker:self._remove_persistent(u,tracker))
  players=[self.units[id] for id in self.native_targeting.members['player']]
  try:results=encounter_recovery.process_encounter_recovery(players,mode=mode,hooks=hooks,trace=self.trace)
  except encounter_recovery.UnsupportedEncounterRecovery as error:raise UnsupportedCombat(str(error)) from error
  for u in players:u.alive=u.health>0
  self.trace.append(dict(action='native encounter recovery executed',results=results,wholeBattleComplete=False))
  return results

 def configure_native_healing(self,mode,admissions,blackboard_bounds):
  """Bind genuine noUI healing to actual owners, lifecycle fields and bounds."""
  if not isinstance(mode,encounter_recovery.HealMode):raise UnsupportedCombat('Explicit native healing mode is required')
  try:mode.validate()
  except (encounter_recovery.UnsupportedEncounterRecovery,ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
  if self.native_targeting is None:raise UnsupportedCombat('Native controller membership is required for healing')
  if set(self.native_targeting.members['player'])|set(self.native_targeting.members['opponent'])!=set(self.units):raise UnsupportedCombat('Native reserve/summon healing ownership is not implemented')
  if self.native_death_mode is not None and self.native_death_mode.factory_flags!=mode.factory_flags:raise UnsupportedCombat('Native healing/death factory profiles disagree')
  if not isinstance(admissions,dict) or set(admissions)!=set(self.units) or not isinstance(blackboard_bounds,dict) or set(blackboard_bounds)!=set(self.units):raise UnsupportedCombat('Current healing metadata is required for every controller')
  for id,u in self.units.items():
   admission=admissions[id];owner=0 if id in self.native_targeting.members['player'] else 1
   if u.combat_type!=mode.combat_type or not isinstance(admission,encounter_recovery.UnitAdmission) or type(admission.owner)!=int or admission.owner!=owner:raise UnsupportedCombat('Native healing owner/character profile is incomplete')
   if type(admission.health_state)!=int or admission.health_state not in (0,1) or type(admission.bonus_shields)!=tuple or type(admission.child_prefabs)!=tuple or not isinstance(admission.shield_owner_id,str) or not admission.shield_owner_id:raise UnsupportedCombat('Complete current native healing lifecycle fields are required')
   # A healer only exposes Owner. Target-specific DEAD/bonus/child guards run
   # at actual ApplyHeal, rather than incorrectly rejecting a dead healer.
   bounds=blackboard_bounds[id]
   if not isinstance(bounds,tuple) or len(bounds)!=2:raise UnsupportedCombat('Explicit native recent-recovery bounds are required')
   try:
    if any(value is not None and not math.isfinite(f32(value)) for value in bounds) or all(value is not None for value in bounds) and bounds[0]>bounds[1]:raise ValueError()
   except (ValueError,TypeError,OverflowError):raise UnsupportedCombat('Invalid native healing blackboard bounds') from None
  self.native_heal_mode=deepcopy(mode);self.native_heal_admissions=deepcopy(admissions);self.native_heal_blackboard_bounds=deepcopy(blackboard_bounds)

 def _apply_native_heal(self,target,healer,health_amount,shield_amount,*,source_effect,track_healing_stat,resolve_heal_triggers):
  if self.native_heal_mode is None:raise UnsupportedCombat('Native healing profile is not configured')
  if target not in self.units or healer is not None and healer not in self.units:raise UnsupportedCombat('Native healing target/healer is unknown')
  source=None
  if source_effect is not None:
   definition=self.data['effect'].get(source_effect)
   if definition is None:raise UnsupportedCombat('Native healing source effect is unavailable')
   source=encounter_recovery.HealSource(source_effect,tuple(row['tag'] for row in definition.get('descriptiveTag',[])))
  def admit(u):
   admission=self.native_heal_admissions[u.id]
   return replace(admission,health_state=1) if u.id in self.deaths else admission
  def condition(u,event,**payload):
   u.alive=u.health>0;self._emit(event,u.id,**payload)
  def set_blackboard(u,key,value,effect):
   before=u.blackboard.get(key);value=f32(value)
   if key in u.blackboard:
    minimum,maximum=self.native_heal_blackboard_bounds[u.id]
    if minimum is not None:value=max(f32(minimum),value)
    if maximum is not None:value=min(f32(maximum),value)
   u.blackboard[key]=value;u.blackboard_sources[key]=None if effect is None else effect.id
   self.trace.append(dict(action='native healing blackboard set',unit=u.id,name=key,before=before,after=value,sourceEffect=u.blackboard_sources[key]))
  def record_healing(actor,health,shield):
   if self.battle_statistics is not None:self.battle_statistics.healing_applied(self._statistics_unit(actor.id),health,shield)
   self.trace.append(dict(action='native healing-stat checkpoint',unit=actor.id,health=health,shield=shield,statisticsTracked=self.battle_statistics is not None))
  hooks=encounter_recovery.HealHooks(lambda u,stat:u.stat(stat),lambda u,maximum,upper:self._native_health_limit(u,maximum,upper),condition,set_blackboard,admit,record_healing,shield_depleted=lambda u,tracker:self._remove_persistent(u,tracker))
  try:result=encounter_recovery.apply_heal_no_ui(self.units[target],None if healer is None else self.units[healer],health_amount,shield_amount,source=source,mode=self.native_heal_mode,hooks=hooks,track_healing_stat=track_healing_stat,resolve_heal_triggers=resolve_heal_triggers,trace=self.trace)
  except (encounter_recovery.UnsupportedEncounterRecovery,ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
  self.units[target].alive=self.units[target].health>0
  return result

 def apply_native_heal(self,target,healer,health_amount,shield_amount,*,source_effect=None,track_healing_stat,resolve_heal_triggers,decisions=(),native_rolls=False):
  """Atomic ApplyHeal checkpoint, never a heal/quest success fabrication."""
  shadow=self._copy();shadow._active_tape=shadow._death_decisions(decisions,native_rolls);shadow._event_budget=4096
  result=shadow._apply_native_heal(target,healer,health_amount,shield_amount,source_effect=source_effect,track_healing_stat=track_healing_stat,resolve_heal_triggers=resolve_heal_triggers)
  shadow.trace.append(dict(action='native healing executed',unit=target,healer=healer,requestedHealth=health_amount,requestedShield=shield_amount,actualHealth=result.actual_health,actualShield=result.actual_shield,wholeBattleComplete=False))
  shadow._active_tape=None;self.__dict__.update(shadow.__dict__);return self.trace

 def process_native_encounter_recovery(self,*,decisions=(),native_rolls=False):
  """Run real recovery/reactions atomically at an explicit stage boundary."""
  shadow=self._copy();shadow._active_tape=shadow._death_decisions(decisions,native_rolls);shadow._event_budget=4096
  shadow._process_native_encounter_recovery()
  shadow._active_tape=None;self.__dict__.update(shadow.__dict__);return self.trace

 def _replay_death_checkpoints(self,unit,phases,decisions):
  self._require_round_finished()
  shadow=self._copy();shadow._active_tape=DecisionTape(decisions);shadow._event_budget=4096
  for phase in phases:
   if phase=='start':shadow._death_started_conditions(unit)
   else:shadow._death_finished_conditions(unit)
  shadow._active_tape=None
  shadow.trace.append(dict(action='death condition checkpoints replayed',unit=unit,phases=list(phases),automatic=False))
  self.__dict__.update(shadow.__dict__);return self.trace

 def replay_death_started_checkpoint(self,unit,decisions=()):
  """Observed death-start condition portion; not a complete FSM callback."""
  return self._replay_death_checkpoints(unit,('start',),decisions)

 def replay_character_death_event(self,unit,event,*,play_sequence=None,decisions=(),evaluation=None,native_rolls=False):
  """Connect the original character-state event path to death conditions.

  FINISHED/MaterializeFinished are observed completion events. No guessed
  timer, full native callback, turn transition or account outcome is implied.
  """
  self._require_round_finished()
  if unit in self.native_character_schedulers:raise UnsupportedCombat('Native scheduled death must advance through its frame driver')
  if unit in self.character_death_waits:raise UnsupportedCombat('Timed character death must advance through its wait driver')
  shadow=self._copy()
  shadow._active_tape=shadow._death_decisions(decisions,native_rolls);shadow._event_budget=4096
  try:
   shadow._death_checkpoint_guard(unit)
   if event=='PlayDeath':
    if shadow.native_death_mode is not None and play_sequence is not True:raise UnsupportedCombat('Native HeadlessUnitComponent does not suppress the death sequence')
    if unit in shadow.character_deaths:raise lifecycle.UnsupportedLifecycle('Character death sequence already exists')
    state=lifecycle.CharacterDeathState();shadow.character_deaths[unit]=state
    state.play_death(play_sequence,lambda:shadow._native_death_started(unit),lambda:shadow._native_death_finished(unit,evaluation))
   else:
    if play_sequence is not None:raise lifecycle.UnsupportedLifecycle('Death-sequence configuration belongs to PlayDeath')
    state=shadow.character_deaths.get(unit)
    if state is None:raise lifecycle.UnsupportedLifecycle('Character death sequence has not started')
    state.event(event,lambda:shadow._native_death_finished(unit,evaluation))
   shadow.trace.append(dict(action='native character death state',unit=unit,state=state.state,completeCallback=death_callbacks.callbacks_complete(shadow.native_death_units.get(unit))))
  except lifecycle.UnsupportedLifecycle as error:raise UnsupportedCombat(str(error)) from error
  shadow._active_tape=None;self.__dict__.update(shadow.__dict__);return self.trace

 def advance_character_death_wait(self,unit,*,now,delta=None,wait_duration=None,fade_duration=None,decisions=(),evaluation=None,native_rolls=False):
  """Drive recovered death conditions from explicit native frame/config inputs.

  This is the Wait fallback component. It does not execute full module/view
  callbacks, resolve native tween races or advance/submit an encounter.
  """
  self._require_round_finished()
  if unit in self.native_character_schedulers:raise UnsupportedCombat('Native scheduled death must advance through its frame driver')
  shadow=self._copy()
  shadow._active_tape=shadow._death_decisions(decisions,native_rolls);shadow._event_budget=4096
  try:
   shadow._death_checkpoint_guard(unit)
   state=shadow.character_deaths.get(unit)
   if state is None:raise lifecycle.UnsupportedLifecycle('Character death sequence has not started')
   finish=lambda:shadow._native_death_finished(unit,evaluation)
   if delta is None:
    if unit in shadow.character_death_waits:raise lifecycle.UnsupportedLifecycle('Character death wait already configured')
    if wait_duration is None or fade_duration is None:raise lifecycle.UnsupportedLifecycle('Native per-unit death durations are required')
    timing=lifecycle.CharacterDeathWaits(state,f32(wait_duration),f32(fade_duration));shadow.character_death_waits[unit]=timing
    timing.enter(now,finish)
   else:
    if wait_duration is not None or fade_duration is not None:raise lifecycle.UnsupportedLifecycle('Configure death durations before frame updates')
    timing=shadow.character_death_waits.get(unit)
    if timing is None:raise lifecycle.UnsupportedLifecycle('Character death wait is not configured')
    timing.update(now,delta,finish)
   shadow.trace.append(dict(action='character death wait advanced',unit=unit,state=state.state,completeCallback=death_callbacks.callbacks_complete(shadow.native_death_units.get(unit))))
  except lifecycle.UnsupportedLifecycle as error:raise UnsupportedCombat(str(error)) from error
  shadow._active_tape=None;self.__dict__.update(shadow.__dict__);return self.trace

 def configure_native_asset_death_profiles(self,**bindings):
  from journey_character_death_profile import bind_renderer_free_profiles
  return bind_renderer_free_profiles(self,**bindings)

 def configure_native_death_wait_profiles(self,profiles):
  """Supply resolved native bindings and verified zero successful tween jobs."""
  if self.native_death_mode is None:raise UnsupportedCombat('Native functional death callbacks must be configured first')
  if not isinstance(profiles,dict) or not profiles or not set(profiles)<=self.units.keys():raise UnsupportedCombat('Resolved native per-unit death profiles are required')
  if self.deaths or self.native_character_schedulers or self.character_deaths:raise UnsupportedCombat('Configure death timing before any death sequence')
  for profile in profiles.values():
   if not isinstance(profile,death_scheduler.WaitProfile):raise UnsupportedCombat('Native death wait profile is absent')
   try:profile.validate()
   except (death_scheduler.UnsupportedDeathScheduler,ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
   if profile.play_sequence is not True:raise UnsupportedCombat('Native HeadlessUnitComponent does not suppress the death sequence')
  self.native_death_wait_profiles=deepcopy(profiles)

 def configure_native_death_frame(self,*,now,attacking_units=None):
  """Supply frame time, optionally restoring observed native attacker lists.

  Fresh runtimes own initially empty registrations. Seeded native selection
  updates them before evasion; optional lists restore explicit observations.
  A count greater than one still needs the native assist-window path.
  """
  if type(now) not in (int,float) or not math.isfinite(now):raise UnsupportedCombat('Native death frame time is absent')
  try:now=f32(now)
  except (ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat('Native death frame time is invalid') from error
  if attacking_units is not None:
   if not isinstance(attacking_units,dict) or set(attacking_units)!=set(self.units):raise UnsupportedCombat('Actual native attacking-unit lists are required for every unit')
   for rows in attacking_units.values():
    if not isinstance(rows,(list,tuple)) or any(id not in self.units for id in rows):raise UnsupportedCombat('Native attacking-unit list contains an unknown controller')
   self.attack_registrations.attacking_units={id:list(rows) for id,rows in attacking_units.items()}
   self.native_attacking_units=self.attack_registrations.attacking_units
  self.native_death_frame_time=now

 def _start_native_character_death(self,unit,now,evaluation):
  self._death_checkpoint_guard(unit)
  if unit in self.character_deaths:raise UnsupportedCombat('A different character death driver is already active')
  state=self.native_character_schedulers.get(unit)
  if state is not None:
   try:started=state.request(now,on_started=lambda:self._native_death_started(unit),on_finished=lambda:self._native_death_finished(unit,evaluation))
   except (death_scheduler.UnsupportedDeathScheduler,lifecycle.UnsupportedLifecycle,ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
   if not started:self.trace.append(dict(action='native repeated PlayDeath ignored',unit=unit,state=state.state))
   return
  profile=self.native_death_wait_profiles.get(unit)
  if profile is None:raise UnsupportedCombat('Native per-unit death timing/tween profile is not configured')
  state=death_scheduler.CharacterWaitScheduler(profile);self.native_character_schedulers[unit]=state
  try:state.start(now,on_started=lambda:self._native_death_started(unit),on_finished=lambda:self._native_death_finished(unit,evaluation))
  except (death_scheduler.UnsupportedDeathScheduler,lifecycle.UnsupportedLifecycle,ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
  self.trace.append(dict(action='native character death scheduler started',unit=unit,state=state.state,finished=state.finished))

 def start_native_character_death(self,unit,*,now,evaluation=None,decisions=(),native_rolls=False):
  """Execute the actual death start with timed native fallback, atomically."""
  self._require_round_finished();shadow=self._copy()
  shadow._active_tape=shadow._death_decisions(decisions,native_rolls);shadow._event_budget=4096
  shadow._start_native_character_death(unit,now,evaluation)
  shadow._active_tape=None;self.__dict__.update(shadow.__dict__);return self.trace

 def advance_native_character_death(self,unit,*,now,scaled_delta,evaluation,decisions=(),native_rolls=False):
  """Drive native wait/update/transition drain and real finish callbacks.

  No FINISHED or MaterializeFinished event is supplied by the caller. A new
  state's wait does not reuse the preceding state's frame delta.
  """
  self._require_round_finished();shadow=self._copy()
  shadow._advance_native_character_death(unit,now=now,scaled_delta=scaled_delta,evaluation=evaluation,decisions=decisions,native_rolls=native_rolls)
  self.__dict__.update(shadow.__dict__);return self.trace

 def _advance_native_character_death(self,unit,*,now,scaled_delta,evaluation,decisions=(),native_rolls=False):
  """Exact frame operation inside a caller-owned disposable transaction.

  The public entry owns atomic copy/commit. A simultaneous-frame candidate
  already owns that transaction and can execute several actors without
  repeatedly copying the same unrelated battle state.
  """
  self._require_round_finished()
  self._active_tape=self._death_decisions(decisions,native_rolls);self._event_budget=4096
  self._death_checkpoint_guard(unit);state=self.native_character_schedulers.get(unit)
  if state is None:raise UnsupportedCombat('Native character death scheduler has not started')
  try:state.frame(now,scaled_delta,on_finished=lambda:self._native_death_finished(unit,evaluation))
  except (death_scheduler.UnsupportedDeathScheduler,lifecycle.UnsupportedLifecycle,ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
  self.trace.append(dict(action='native character death frame executed',unit=unit,state=state.state,finished=state.finished,completeCallback=death_callbacks.callbacks_complete(self.native_death_units.get(unit))))
  self._active_tape=None;return self.trace

 def replay_death_finished_checkpoint(self,unit,decisions=()):
  """Observed death-finish condition portion; death-start must precede it."""
  return self._replay_death_checkpoints(unit,('finish',),decisions)

 def replay_death_finished_turn_callback(self,unit):
  """Atomically replay the native death-finish turn subscriber."""
  shadow=self._copy();shadow._death_finished_turn_subscriber(unit)
  self.__dict__.update(shadow.__dict__);return self.trace

 def _death_decisions(self,decisions,native_rolls):
  if type(native_rolls)!=bool:raise UnsupportedCombat('Native death-roll mode must be explicit')
  if not native_rolls:return DecisionTape(decisions)
  if decisions or self.native_rng is None or self.native_death_mode is None:raise UnsupportedCombat('Native death draws require configured callbacks/RNG and no supplied outcomes')
  return SeededDecisions(self.native_rng,self.trace,None)

 def _death_finished_turn_subscriber(self,unit):
  """Explicit subscriber checkpoint after own DEATH, before idle evaluation.

  State37 is requested, not executed. Revival/turn restart remains guarded.
  """
  if unit not in self.deaths or not self.deaths[unit].conditions_replayed:raise UnsupportedCombat('Death-finish conditions must precede the turn subscriber')
  if self.turn_machine is None:raise UnsupportedCombat('Native turn machine is not configured')
  shadow=self
  try:decision=lifecycle.death_finished_turn_decision(shadow.turn_machine,unit,shadow.units[unit].health,shadow.action_states[unit].awaiting_opening)
  except lifecycle.UnsupportedLifecycle as error:raise UnsupportedCombat(str(error)) from error
  if decision=='trigger_turn_started':raise UnsupportedCombat('Native revived turn restart is not implemented')
  if decision is not None:
   if shadow.turn_machine.has_quit:raise UnsupportedCombat('Native quit-state filtering is not implemented')
   shadow.turn_machine.next_state=decision
  shadow.trace.append(dict(action='death-finished turn subscriber replayed',unit=unit,nextState=decision,handlerExecuted=False))
  return self.trace

 def continue_death_finished_turn(self,*,evaluation,decisions=(),native_rolls=False):
  """Execute requested native State37 through its real turn evaluator.

  View/module observations remain explicit. Native UI boundaries are recorded
  by the headless adapter; no guessed next state or completed battle is used.
  """
  machine=self.turn_machine
  if machine is None or lifecycle.pending_state(machine)!=37 or machine.current_unit not in self.units:raise UnsupportedCombat('Native dead-opening State37 is not pending')
  if machine.immediate_state is not None or machine.has_quit:raise UnsupportedCombat('Native immediate/quit state must resolve before State37')
  unit=machine.current_unit
  if unit not in self.deaths or not self.deaths[unit].conditions_replayed:raise UnsupportedCombat('Native death-finish conditions must precede State37')
  if not isinstance(evaluation,dict) or 'decisions' in evaluation:raise UnsupportedCombat('Explicit native turn-evaluation observations are required')
  shadow=self._copy();lifecycle.consume_state(shadow.turn_machine)
  def notify_speed(u):shadow.trace.append(dict(action='native speed reset view notification',unit=u.id,fill=u.speed_fill,overflow=u.speed_overflow))
  def hide():shadow.trace.append(dict(action='native current-unit messaging hidden',unit=unit))
  def start_view():shadow.trace.append(dict(action='native ability-start view notification',unit=unit))
  shadow._active_tape=shadow._death_decisions(decisions,native_rolls);shadow._event_budget=4096
  def evaluate():return shadow._evaluate_turn_conditions(**evaluation)
  try:death_turns.continue_dead_opening(shadow.turn_machine,shadow.units[unit],shadow.round_state,shadow.action_states,notify_speed=notify_speed,hide_messaging=hide,start_ability_view=start_view,evaluate=evaluate)
  except death_turns.UnsupportedDeathTurn as error:raise UnsupportedCombat(str(error)) from error
  shadow._active_tape=None
  shadow.trace.append(dict(action='native dead-opening State37 executed',unit=unit,nextState=shadow.turn_machine.next_state,immediateState=shadow.turn_machine.immediate_state,wholeBattleComplete=False))
  self.__dict__.update(shadow.__dict__);return self.trace

 def replay_death_condition_checkpoint(self,unit,decisions=()):
  """Compatibility helper for an observed start/finish pair, in native order.

  The earlier own-DEATH-then-grouped order was incorrect. These are separate
  native callbacks, potentially separated by an animation. This helper does
  not infer their timing or mark the complete death lifecycle executed.
  """
  phases=('finish',) if unit in self.deaths and self.deaths[unit].started_conditions_replayed else ('start','finish')
  return self._replay_death_checkpoints(unit,phases,decisions)

 def _prepare_conditions(self,p):
  if p.expiry_states is None:p.expiry_states=[validate_condition(row) for row in p.expiry]
  if p.trigger_states is None:p.trigger_states=[validate_condition(row) for row in self.data['effect'].get(p.id,{}).get('triggerCondition',[])]

 def _native_pool_admission(self,u):
  if self.native_heal_mode is None:raise UnsupportedCombat('Native healing profile is required for maximum-pool modification')
  admission=self.native_heal_admissions.get(u.id)
  if not isinstance(admission,encounter_recovery.UnitAdmission):raise UnsupportedCombat('Current native pool lifecycle metadata is required')
  if u.health>0 and (u.id in self.deaths or admission.health_state!=0):raise UnsupportedCombat('Positive-HP native DEAD latch requires revival handling')
  try:
   # Reading/changing a pool maximum never revives a dead unit. Preserve its
   # real latch; validate the independent empty-bonus/child/owner fields here.
   replace(admission,health_state=0).validate(u,allow_opponent=True,allow_generated_bonus_shields=True)
  except encounter_recovery.UnsupportedEncounterRecovery as error:raise UnsupportedCombat(str(error)) from error
  return admission

 def _native_pool_hooks(self,u):
  self._native_pool_admission(u)
  def health_percent(target):return final_state.health_percent(target.health,target.stat(1),target.stat(1))
  def max_bonus(target):
   self._native_pool_admission(target);return shields.UnitShieldPool(target).maximum_bonus
  def heal(target,tracker,request):
   if not tracker.source or tracker.source not in self.units:raise UnsupportedCombat('Native stat-pool heal source controller is unavailable')
   return self._apply_native_heal(target.id,tracker.source,request,0,source_effect=tracker.id,track_healing_stat=False,resolve_heal_triggers=False)
  def update(target,tracker,delta):
   def condition(unit,event,**payload):
    unit.alive=unit.health>0;self._emit(event,unit.id,**payload)
   hooks=encounter_recovery.RecoveryHooks(lambda unit,stat:unit.stat(stat),lambda unit,maximum,upper:self._native_health_limit(unit,maximum,upper),condition,lambda *args:None,self._native_pool_admission,shield_depleted=lambda unit,tracker:self._remove_persistent(unit,tracker))
   try:encounter_recovery.update_health_no_ui(target,0,delta,hooks=hooks,trace=self.trace,allow_opponent=True)
   except encounter_recovery.UnsupportedEncounterRecovery as error:raise UnsupportedCombat(str(error)) from error
   target.alive=target.health>0
  return pool_modifiers.PoolHooks(health_percent,lambda target,stat:target.stat(stat),max_bonus,lambda target,maximum:self._native_health_limit(target,maximum,True),heal,update)

 def _snapshot_native_pool(self,u,p):
  if p.kind!=8 or p.stat not in (1,28,61):return None
  if p.stat==61:raise UnsupportedCombat('Native mastery pool contribution must be queried explicitly')
  try:return pool_modifiers.snapshot(u,self._native_pool_hooks(u))
  except (pool_modifiers.UnsupportedPoolModifier,final_state.UnsupportedResult,ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error

 def _resolve_native_pool(self,u,p,before):
  if before is None:return
  try:request=pool_modifiers.resolve_modified_pool(u,p,before,hooks=self._native_pool_hooks(u))
  except (pool_modifiers.UnsupportedPoolModifier,final_state.UnsupportedResult,ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
  self.trace.append(dict(action='native stat pool adjusted',target=u.id,effect=p.id,stat=p.stat,requested=request,health=u.health,protection=u.protection,healingStatisticsTracked=False))

 def _remove_persistent(self,u,p,dispel_source=None):
  pool_before=self._snapshot_native_pool(u,p)
  old=set(u.tags);u.effects[:]=[x for x in u.effects if x is not p];u.refresh_tags()
  last_tags=old-u.tags
  self.trace.append(dict(effect=p.id,action='dispelled' if dispel_source else 'expired',target=u.id))
  definition=self.data['effect'].get(p.id,{})
  if p.kind==42:
   # HandleEffectRemoved1AEEA73..AA8 removes the matching Definition.Id
   # bound before tag callbacks; RemoveBlackboardLimit171E670 does not
   # restore the previously clamped value or emit a changed-value event.
   kind='max' if 'MAX_STAT_LIMIT' in definition['param'] else 'min'
   u.blackboard_limit_trackers.get(definition['blackboardName'],{}).pop((kind,p.id),None)
  order=[r['tag'] for r in definition.get('descriptiveTag',[])] or sorted(p.tags)
  for tag in order:
   # Native HandleEffectRemoved1AEED8D..1AEEE42 dispatches per-instance
   # dispel, removal, final-tag dispel, then final-tag removal, in that order.
   if dispel_source:
    self._emit(85,u.id,tag,associated=dispel_source);self._emit(84,dispel_source,tag,associated=u.id)
   self._emit(51,u.id,tag)
   if tag in last_tags:
    if dispel_source:
     self._emit(86,u.id,tag,associated=dispel_source);self._emit(83,dispel_source,tag,associated=u.id)
    self._emit(29,u.id,tag)
  if p.kind==18:shields.UnitShieldPool(u).remove(p)
  self._resolve_native_pool(u,p,pool_before)

 def _add_persistent(self,target,p,*,log_application=False):
  pool_before=self._snapshot_native_pool(target,p)
  modifier=None
  if p.kind in (29,33):
   module=damage_modifiers if p.kind==29 else recovery_modifiers
   epsilon=self.native_damage_modifier_epsilon if p.kind==29 else self.native_recovery_modifier_epsilon
   if epsilon is None:raise UnsupportedCombat('Native modifier application requires explicit Mathf.Epsilon')
   try:modifier=module.capture(self.data['effect'][p.id],p.context,stacking_line=p.stacking_line or persistent.DEFAULT_LINE,epsilon=epsilon)
   except (ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
   # Native13E2C79 skips before AddPersistentEffect/GetStackingLine, so a
   # zero application must not allocate a distinct stacking-line identity.
   if modifier is None:return False
  # GetStackingLine1AEF760: the current validated 0.41.1 constants have
  # UseUniqueAbilityStackingLine=false. Leaders are still rejected at input.
  # GUID overrides create independent lines without consuming battle RNG.
  if p.stacking_line.lower()==persistent.DISTINCT_LINE:
   self._distinct_line+=1;p.stacking_line=('distinct',self._distinct_line)
  elif not p.stacking_line:p.stacking_line=persistent.DEFAULT_LINE
  if p.kind==8:
   params=set(self.data['effect'][p.id].get('param',[]))
   cm=amount(self.data['effect'][p.id],'contextMultiplierDecimal')
   p.numeric_amount=persistent.contextual_amount(target.stats[str(p.stat)],p.add,p.multiplier,p.context,cm,'CONTEXT_MAX_MULTIPLIER' in params)
   p.is_buff,p.is_debuff=persistent.numeric_flags(p.stat,p.add,p.multiplier,params,cm)
  elif p.kind==29:
   p.numeric_amount=modifier.amount;p.damage_modifier=replace(modifier,stacking_line=p.stacking_line)
   # IsPersistentBuff105719A..10571E1 and IsPersistentDebuff1057304..
   #1057328 both return false for internal28 without explicit force flags.
   # Those force parameters are outside this admitted type29 shape.
   p.is_buff=False;p.is_debuff=False
  elif p.kind==33:
   p.numeric_amount=modifier.amount;p.recovery_modifier=replace(modifier,stacking_line=p.stacking_line)
   # IsPersistentBuff105719A..10571E1 / Debuff1057304..1057328:
   # internal32 reaches false, independently of amount, absent force flags.
   flags=set(self.data['effect'][p.id]['param'])
   p.is_buff='FORCE_BUFF' in flags;p.is_debuff='FORCE_DEBUFF' in flags
  elif p.kind==18:
   params=set(self.data['effect'][p.id].get('param',[]))
   p.numeric_amount=persistent.numeric_amount(target.stat(1 if 'MAX_HEALTH' in params else 28),p.add,p.multiplier)
   p.is_buff=True;p.is_debuff=False
  elif p.kind==20:
   if self.native_health_limit_epsilon is not None:
    if p.context:raise UnsupportedCombat('Native health-limit context resolution is not implemented')
    try:p.numeric_amount=health_limits.encode_amount(p.add,p.multiplier,epsilon=self.native_health_limit_epsilon)
    except (health_limits.UnsupportedHealthLimit,ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
   elif self.native_death_mode is not None or self.native_recovery_mode is not None or self.native_heal_mode is not None:raise UnsupportedCombat('Native health-limit application requires explicit Mathf.Epsilon')
  # PersistentEffectModule13E303B logs after amount/zero qualification and
  # BEFORE ApplyPersistentEffect13E3085, which registers the instance and
  # dispatches applied/tag-gain conditions. Nested callback records must
  # therefore follow this invocation, even when its own row is suppressed.
  if log_application:native_records.invoke(self,'BattleEffectAppliedRecordDO')
  self._prepare_conditions(p);old=set(target.tags);target.effects.append(p)
  if p.kind==18:
   try:shields.UnitShieldPool(target).add(p,encounter_recovery.cvttss2si(p.numeric_amount))
   except shields.UnsupportedShield as error:raise UnsupportedCombat(str(error)) from error
  target.refresh_tags();new_tags=target.tags-old
  self.trace.append(dict(effect=p.id,action='persistent applied',target=target.id))
  for tag in [r['tag'] for r in self.data['effect'].get(p.id,{}).get('descriptiveTag',[])]:
   # 1AE9C32: instance callbacks precede first-tag callbacks. Each callback
   # reports to recipient first, then the applying source (1C4DD80/1C4D590).
   self._emit(50,target.id,tag,associated=p.source or target.id)
   self._emit(60,p.source or target.id,tag,associated=target.id)
   if tag in new_tags:
    self._emit(28,target.id,tag,associated=p.source or target.id)
    self._emit(59,p.source or target.id,tag,associated=target.id)
  self._resolve_native_pool(target,p,pool_before)
  return True

 def configure_native_damage_modifiers(self,*,epsilon):
  try:epsilon=health_limits._epsilon(epsilon)
  except (ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat('Explicit native damage-modifier epsilon is required') from error
  if self.native_damage_modifier_epsilon is not None and epsilon!=self.native_damage_modifier_epsilon:raise UnsupportedCombat('Native damage-modifier epsilon cannot change during an encounter')
  self.native_damage_modifier_epsilon=epsilon

 def configure_native_recovery_modifiers(self,*,epsilon):
  try:epsilon=health_limits._epsilon(epsilon)
  except (ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat('Explicit native recovery-modifier epsilon is required') from error
  if self.native_recovery_modifier_epsilon is not None and epsilon!=self.native_recovery_modifier_epsilon:raise UnsupportedCombat('Native recovery-modifier epsilon cannot change during an encounter')
  self.native_recovery_modifier_epsilon=epsilon

 def configure_native_battle_type_query(self,*,max_deployed_squad_size=None,galactic_challenge_return_state_matches=None,event_id=None):
  """Bind actual auxiliary mode inputs; None remains explicitly unknown.

  Battle type itself comes from the held native input adapter. The GC flag
  represents the exact original ReturnToStateType handle comparison, not an
  inferred event-name prefix. Pure Coliseum queries do not read these fields.
  """
  if max_deployed_squad_size is not None and (type(max_deployed_squad_size) is not int or not 0<=max_deployed_squad_size<=0x7fffffff):raise UnsupportedCombat('Actual native deployed squad maximum is required')
  if galactic_challenge_return_state_matches is not None and type(galactic_challenge_return_state_matches) is not bool:raise UnsupportedCombat('Actual Galactic Challenge return-state comparison is required')
  if event_id is not None and not isinstance(event_id,str):raise UnsupportedCombat('Actual native battle event identity is required')
  self.native_battle_type_query_profile=dict(max_deployed_squad_size=max_deployed_squad_size,galactic_challenge_return_state_matches=galactic_challenge_return_state_matches,event_id=event_id)

 def _native_damage_multiplier(self,source,target,effect):
  if not any(p.kind==29 for u in (source,target) for p in u.effects):return 1.0
  if self.native_damage_modifier_epsilon is None:raise UnsupportedCombat('Native damage-modifier profile is absent')
  if any(p.kind==38 for u in (source,target) for p in u.effects):raise UnsupportedCombat('Native modified category queries for damage are not implemented')
  def active_tags(unit):
   result=set()
   for p in unit.effects:
    native=self.data['effect'].get(p.id)
    if native is None or p.tags!=tags(native):raise UnsupportedCombat('Native active-effect tag provenance is unavailable')
    result.update(p.tags)
   return result
  def trackers(unit):
   rows=[]
   for p in unit.effects:
    if p.kind!=29:continue
    native=self.data['effect'].get(p.id)
    if native is None:raise UnsupportedCombat('Native damage tracker definition is unavailable')
    expected=damage_modifiers.capture(native,p.context,stacking_line=p.stacking_line,epsilon=self.native_damage_modifier_epsilon)
    if expected is None or expected!=p.damage_modifier or p.numeric_amount!=expected.amount:raise UnsupportedCombat('Native damage tracker captured-amount provenance is unavailable')
    rows.append(p.damage_modifier)
   return rows
  try:
   descriptive=tags(effect)
   outgoing=damage_modifiers.reduce(trackers(source),direction='OUTGOING',other_categories=target.categories,other_active_effect_tags=active_tags(target),damage_descriptive_tags=descriptive)
   incoming=damage_modifiers.reduce(trackers(target),direction='INCOMING',other_categories=source.categories,other_active_effect_tags=active_tags(source),damage_descriptive_tags=descriptive)
   value=damage_modifiers.multiplier(outgoing,incoming)
  except (ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
  self.trace.append(dict(action='native damage modifiers queried',source=source.id,target=target.id,effect=effect['id'],outgoing=outgoing,incoming=incoming,multiplier=value))
  return value

 def _native_recovery_multiplier(self,source,target,effect,recovery_type):
  if not any(p.kind==33 for u in (source,target) for p in u.effects):return 1.0
  if self.native_recovery_modifier_epsilon is None:raise UnsupportedCombat('Native recovery modifier profile is absent')
  if any(p.kind==38 for u in (source,target) for p in u.effects):raise UnsupportedCombat('Native modified category queries for recovery are not implemented')
  def active_tags(unit):
   result=set()
   for p in unit.effects:
    native=self.data['effect'].get(p.id)
    if native is None or p.tags!=tags(native):raise UnsupportedCombat('Native active-effect tag provenance is unavailable')
    result.update(p.tags)
   return result
  def trackers(unit):
   rows=[]
   for p in unit.effects:
    if p.kind!=33:continue
    native=self.data['effect'].get(p.id)
    if native is None:raise UnsupportedCombat('Native recovery tracker definition is unavailable')
    expected=recovery_modifiers.capture(native,p.context,stacking_line=p.stacking_line,epsilon=self.native_recovery_modifier_epsilon)
    if expected is None or expected!=p.recovery_modifier or p.numeric_amount!=expected.amount:raise UnsupportedCombat('Native recovery tracker captured-amount provenance is unavailable')
    rows.append(p.recovery_modifier)
   return rows
  try:
   descriptive=tags(effect)
   outgoing=recovery_modifiers.reduce(trackers(source),direction='OUTGOING',recovery_type=recovery_type,other_categories=target.categories,other_active_effect_tags=active_tags(target),recovery_descriptive_tags=descriptive)
   incoming=recovery_modifiers.reduce(trackers(target),direction='INCOMING',recovery_type=recovery_type,other_categories=source.categories,other_active_effect_tags=active_tags(source),recovery_descriptive_tags=descriptive)
   value=recovery_modifiers.multiplier(outgoing,incoming)
  except (ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
  self.trace.append(dict(action='native recovery modifiers queried',source=source.id,target=target.id,effect=effect['id'],recoveryType=recovery_type,outgoing=outgoing,incoming=incoming,multiplier=value))
  return value

 def _selected_ally(self,owner,supplied=_UNSET_SELECTED_ALLY):
  if supplied is not _UNSET_SELECTED_ALLY:return supplied
  return self.native_selected_targets[owner]['ally'] if self.native_selected_targets is not None else _UNKNOWN_SELECTED_ALLY

 def _targets(self,e,owner,selected,*,selected_ally=_UNSET_SELECTED_ALLY):
  if any(t.get('unitSelect') in (3,5,7,8) for t in e.get('target',[])):raise UnsupportedCombat('Seeded-choice effect targeting requires a retained native module selection seed')
  selected_ally=self._selected_ally(owner,selected_ally)
  if selected_ally is not _UNKNOWN_SELECTED_ALLY:
   # Deterministic ALL/SELECTED/SELF/role rules do not read the seed. This
   # component path makes no claim about a native module-selection draw.
   try:
    matched=[unit.id for unit in selected_targets.resolve(self,e.get('target',[]),owner,
      potential=tuple(self.units),selected_enemy=selected,selected_ally=selected_ally,previous_targets=None,seed=0)]
    if len(matched)!=len(set(matched)):raise UnsupportedCombat('Overlapping native target rules require repeated-target execution: '+e['id'])
    return matched
   except ValueError as error:raise UnsupportedCombat(str(error)) from error
  # Without native capture retain the legacy explicit-decision component
  # contract. Seeded qualification guards unknown ally state separately.
  out=[]
  for t in e.get('target',[]):
   simple=deepcopy(t);simple['unitClass']=[];simple['forceAlignment']=[];simple['statValue']=[];simple['activeEffectTagCriteria']=[];simple['requiredActiveEffectTagCriteria']=[]
   role={9:2,10:4}.get(simple.get('unitSelect'))
   if role is not None:simple['unitSelect']=1
   for key in ('category','requiredCategory'):
    if simple.get(key):simple[key]['category']=[]
   try:
    ranges=target_rules.stat_ranges(t.get('statValue',[]))
    classes=target_rules.unit_class_criteria(t.get('unitClass',[]))
   except ValueError as error:raise UnsupportedCombat(str(error)) from error
   for id in self.scripts._targets({'target':[simple]},owner,selected):
    u=self.units[id]
    try:
     if not target_rules.passes_unit_class(u,classes):continue
    except ValueError as error:raise UnsupportedCombat(str(error)) from error
    if t.get('forceAlignment'):
     if type(u.force_alignment) is not int or u.force_alignment not in (0,1,2):raise UnsupportedCombat('Actual native unit alignment is required')
     if u.force_alignment not in {value-1 for value in t['forceAlignment']}:continue
    # EvaluatePotentialTarget1C34D8D/1C34DA7 checks the stored squad role,
    # after the ordinary pool/side filters. Leader ability activation is separate.
    valid=True
    for key in ('category','requiredCategory'):
     rows=(t.get(key) or {}).get('category',[]);positive=[r['categoryId'] for r in rows if not r.get('exclude')]
     missing=(not set(positive)<=u.categories) if key=='requiredCategory' else (bool(positive) and not set(positive)&u.categories)
     if missing or any(r['categoryId'] in u.categories for r in rows if r.get('exclude')):valid=False
    if not valid:continue
    for key in ('activeEffectTagCriteria','requiredActiveEffectTagCriteria'):
     rows=t.get(key,[]);positive={r['tag'] for r in rows if not r.get('exclude')}
     missing=(not positive<=u.tags) if key=='requiredActiveEffectTagCriteria' else (bool(positive) and not positive&u.tags)
     if missing or any(r['tag'] in u.tags for r in rows if r.get('exclude')):valid=False
    if not valid:continue
    try:valid=target_rules.passes_stat_ranges(u,ranges)
    except ValueError as error:raise UnsupportedCombat(str(error)) from error
    if valid and role is not None:
     if type(getattr(u,'squad_role',None)) is not int or u.squad_role not in (1,2,3,4,5):raise UnsupportedCombat('Actual native squad role is required')
     if u.squad_role!=role:continue
    if valid:
     if id not in out:out.append(id)
     if role==2:break
  return out

 def _limits(self,u):
  if self.native_health_limit_epsilon is not None:
   maximum=encounter_recovery.cvttss2si(u.stat(1))
   values=[self._native_health_limit(u,maximum,upper) for upper in (False,True)]
   return tuple(encounter_recovery.cvttss2si(value) if value is not None else None for value in values)
  if self.native_death_mode is not None and any(p.kind==20 for p in u.effects):raise UnsupportedCombat('Native health-limit aggregation requires explicit Mathf.Epsilon')
  minimum=[];maximum=[]
  for p in u.effects:
   if p.kind==20:
    value=int(f32(f32(u.stat(1)*p.multiplier)+p.add))
    (minimum if p.stat==1 else maximum).append(value)
  return max(minimum) if minimum else None,min(maximum) if maximum else None

 def configure_native_health_limit_epsilon(self,epsilon):
  """Capture the applicable native Mathf.Epsilon/FTZ profile explicitly."""
  try:health_limits.query(1,[],upper=True,epsilon=epsilon)
  except (health_limits.UnsupportedHealthLimit,ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
  self.native_health_limit_epsilon=f32(epsilon)

 def configure_native_blackboards(self,bounds,*,epsilon):
  """Bind actual current per-name limits; empty maps admit fresh unbounded units."""
  try:epsilon=health_limits._epsilon(epsilon)
  except (ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat('Explicit native blackboard comparison epsilon is required') from error
  if not isinstance(bounds,dict) or set(bounds)!=set(self.units):raise UnsupportedCombat('Actual blackboard bounds are required for every controller')
  result={}
  for id,rows in bounds.items():
   if not isinstance(rows,dict):raise UnsupportedCombat('Native named blackboard limits are required')
   result[id]={}
   for name,pair in rows.items():
    if not isinstance(name,str) or not name or name not in self.units[id].blackboard or type(pair)!=tuple or len(pair)!=2:raise UnsupportedCombat('Actual existing blackboard name and min/max limits are required')
    lo,hi=tuple(None if v is None else f32(v) for v in pair)
    if any(v is not None and not math.isfinite(v) for v in (lo,hi)) or lo is not None and hi is not None and lo>hi:raise UnsupportedCombat('Invalid native blackboard limit range')
    result[id][name]=(lo,hi)
  self.native_blackboard_epsilon=epsilon;self.native_blackboard_bounds=result

 def _modify_native_blackboard(self,e,source,target,scalar):
  if self.native_blackboard_bounds is None or self.native_blackboard_epsilon is None:raise UnsupportedCombat('Native blackboard limits/comparison profile is not configured')
  name=e['blackboardName'];old=f32(target.blackboard.get(name,0));params=set(e.get('param',[]))
  term=f32(scalar*amount(e,'contextMultiplierDecimal'))
  if 'CONTEXT_MAX_MULTIPLIER' in params:term=f32(term*old)
  delta=f32(f32(amount(e,'additiveAmountDecimal')+f32(old*amount(e,'multiplierAmountDecimal')))+term)
  override='BLACKBOARD_OVERRIDE' in params
  value=delta if override else f32(old+delta)
  default=f32(3.4028234663852886e38)
  def limits():
   lo,hi=self._native_blackboard_limits(target,name)
   return -default if lo is None else lo,default if hi is None else hi
  if name in target.blackboard:
   minimum,maximum=limits();value=max(minimum,min(maximum,value))
  target.blackboard[name]=value;target.blackboard_sources[name]=e['id']
  #13D7939/79D8 captures the stored value before synchronous reactions.
  changed=not health_limits._approximately(old,value,self.native_blackboard_epsilon)
  if changed:
   anchor=old if override else 0.0
   event=100 if delta>anchor else 101 if delta<anchor else None
   if event:self._emit(event,target.id,name,associated=source.id,event_tags=(name,))
  # Limits are queried after the change reaction; max is dispatched before min.
  minimum,maximum=limits()
  if changed and value>=maximum:self._emit(99,target.id,name,associated=source.id,event_tags=(name,))
  if changed and value<=minimum:self._emit(98,target.id,name,associated=source.id,event_tags=(name,))
  self.trace.append(dict(effect=e['id'],action='native blackboard modified',target=target.id,name=name,before=old,storedBeforeReactions=value,after=target.blackboard[name],requested=delta,battleRecordImplemented=False))
  return 1.0

 def _set_speed_recovery_blackboard(self,target,value,effect):
  # SetBlackboardValue1C4F470 clamps an existing key, stores effect identity
  # and emits no generic blackboard change conditions. Recovery emits its
  # own actual-gain/removal condition after this synchronous write.
  name='RECENT_RECOVER_VALUE';before=target.blackboard.get(name);value=f32(value)
  if name in target.blackboard:
   if self.native_blackboard_bounds is not None:minimum,maximum=self._native_blackboard_limits(target,name)
   elif self.native_heal_mode is not None:minimum,maximum=self.native_heal_blackboard_bounds[target.id]
   elif self.native_recovery_mode is not None and target.id in self.native_recovery_blackboard_bounds:minimum,maximum=self.native_recovery_blackboard_bounds[target.id]
   elif target.blackboard_limit_trackers.get(name):raise UnsupportedCombat('Native recent-recovery limits require their current comparison profile')
   else:minimum,maximum=None,None
   if minimum is not None:value=max(f32(minimum),value)
   if maximum is not None:value=min(f32(maximum),value)
  target.blackboard[name]=value;target.blackboard_sources[name]=effect
  self.trace.append(dict(action='native speed recovery blackboard set',unit=target.id,name=name,before=before,after=value,sourceEffect=effect))

 def _native_blackboard_limits(self,target,name):
  """Aggregate named limits as the native max/min getters do."""
  if self.native_blackboard_bounds is None or target.id not in self.native_blackboard_bounds:
   raise UnsupportedCombat('Native blackboard limits/comparison profile is not configured')
  lo,hi=self.native_blackboard_bounds[target.id].get(name,(None,None))
  trackers=target.blackboard_limit_trackers.get(name,{})
  lower=[row['value'] for row in trackers.values() if row['kind']=='min']
  upper=[row['value'] for row in trackers.values() if row['kind']=='max']
  # GetBlackboardValueMaxLimit (0x171E910/0x171EEE0) selects the smallest
  # upper bound; GetBlackboardValueMinLimit (0x171E850/0x171F0B0) selects
  # the largest lower bound.
  if lower:lo=max([v for v in (lo,*lower) if v is not None])
  if upper:hi=min([v for v in (hi,*upper) if v is not None])
  if lo is not None and hi is not None and lo>hi:
   raise UnsupportedCombat('Native blackboard limit trackers produce an empty range: '+name)
  return lo,hi

 def _set_native_blackboard_limit(self,e,owner,target):
  params=set(e.get('param',[]));name=e['blackboardName']
  kind='max' if 'MAX_STAT_LIMIT' in params else 'min'
  value=f32(amount(e,'additiveAmountDecimal'))
  # SetLimit171E5A3/171E619 keys the separate max/min dictionaries by
  # BattleEffectDefinitionDO.Id(+A0), regardless of applying owner identity.
  trackers=target.blackboard_limit_trackers.setdefault(name,{})
  key=(kind,e['id'])
  trackers[key]=dict(kind=kind,value=value)
  if name not in target.blackboard:
   # SetBlackboardLimit171E3D2/171E3D9 creates the missing zero value and
   # sets its most-recent modifying effect. Existing keys retain that source.
   target.blackboard[name]=0.0;target.blackboard_sources[name]=e['id']
  before=f32(target.blackboard[name])
  lo,hi=self._native_blackboard_limits(target,name)
  after=min(before,hi) if kind=='max' else max(before,lo)
  # SetLimit171E5BE/171E639 uses strict float comparisons and reports only
  # an actual value clamp. Registering a nonbinding limit emits no condition.
  changed=after!=before;target.blackboard[name]=after
  self.trace.append(dict(effect=e['id'],action='native blackboard limit set',target=target.id,owner=owner,name=name,kind=kind,value=value,minimum=lo,maximum=hi,before=before,after=after,changed=changed))
  # Internal98/96 and97/95 translate to protocol101/99 and100/98.
  # The source unit is associated with both directed string conditions.
  if changed:
   events=(101,99) if kind=='max' else (100,98)
   for event in events:self._emit(event,target.id,name,associated=owner,event_tags=(name,))
  return 1.0

 def _native_health_limit(self,u,maximum,upper):
  trackers=[]
  for p in u.effects:
   if p.kind!=20:continue
   if self.native_health_limit_epsilon is None:raise UnsupportedCombat('Native health-limit aggregation requires explicit Mathf.Epsilon')
   definition=self.data['effect'].get(p.id)
   if definition is None or definition.get('type')!=20 or p.stat not in (1,2):raise UnsupportedCombat('Native health-limit tracker definition is unavailable')
   validate_effect(self.data['effect'],p.id)
   if p.context or amount(definition,'contextMultiplierDecimal'):raise UnsupportedCombat('Native health-limit context resolution is not implemented')
   try:
    if p.numeric_amount is None:raise UnsupportedCombat('Native health-limit tracker Amount was not captured at application')
    #Amount is stored at application. Do not reinterpret live max health or
    #rebuild the encoded value from definition coefficients on each query.
    trackers.append(health_limits.LimitTracker(p.numeric_amount,1<<(24 if p.stat==1 else 25)))
   except (health_limits.UnsupportedHealthLimit,ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
  if not trackers:return None
  try:return health_limits.health_limit(f32(maximum),trackers,upper=upper,epsilon=self.native_health_limit_epsilon)
  except (health_limits.UnsupportedHealthLimit,ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error

 def update_health(self,u,delta,protection_delta=0):
  old=max(0,min(u.health,int(u.stat(1))))
  if u.bonus_shields:
   try:shields.UnitShieldPool(u).update(protection_delta,int(u.stat(28)),on_depleted=lambda tracker:self._remove_persistent(u,tracker))
   except shields.UnsupportedShield as error:raise UnsupportedCombat(str(error)) from error
  else:u.protection=max(0,min(int(u.stat(28)),u.protection+protection_delta))
  new=max(0,min(int(u.stat(1)),old+delta));minimum,maximum=self._limits(u)
  if delta<0 and minimum is not None:
   if old>minimum and new<minimum:new=minimum
   elif old<=minimum and new>old:new=old
  if delta>0 and maximum is not None:
   if old<maximum and new>maximum:new=maximum
   elif old>=maximum and new>=maximum:new=old
  u.health=new;u.alive=new>0
  if new>0 and old!=new:self._emit(26 if new<old else 27,u.id,before=old,after=new,maximum=int(u.stat(1)))
  return new-old

 def _recover(self,u,value,effect_tags,associated=None):
  if any(p.kind==6 and p.affected&effect_tags for p in u.effects):
   self.trace.append(dict(action='recovery immune',unit=u.id));return 0
  old=u.health;_,maximum=self._limits(u);actual=self.update_health(u,max(0,int(value)))
  if maximum is not None and old<maximum and u.health==maximum:self._emit(62,u.id)
  if int(value)>0:self._emit(14,u.id,associated=associated,event_tags=effect_tags)
  return actual

 def _damage(self,e,source,target,tape,context_value=0.0,*,stat_attacker=None):
  # DamageModule13DA071..13DA0D8 independently selects source(bit35) and
  # stat attacker(bit36). Only the source override is currently admitted.
  stat_attacker=source if stat_attacker is None else stat_attacker
  dtype=e.get('damageType',1);params=set(e.get('param',[]));id=e['id']
  if getattr(self,'native_input_connected',False) is True and getattr(self,'native_input_battle_type',None)==11 and self.native_source_damage_settings is None:raise UnsupportedCombat('Connected Coliseum damage requires actual level/Era/relic source settings')
  closed_counter=isinstance(tape,SeededDecisions) and self.native_ability_context is not None and self.native_ability_context['counterWindowOpen'] is False
  if isinstance(tape,SeededDecisions) and self._counter_frame is None and 'NO_COUNTER_ATTACK' not in params and not closed_counter:raise UnsupportedCombat('Native counter-window state is not configured')
  percent='DAMAGE_HEALTH_PERCENTAGE' in params
  if not percent and not isinstance(tape,SeededDecisions) and not tape.boolean(id,target.id,'hit'):self.trace.append(dict(effect=id,action='dodged',target=target.id));return 0.0
  if self._counter_frame is None and target.stat(58)>0 and 'NO_COUNTER_ATTACK' not in params and not closed_counter:raise UnsupportedCombat('Counterattack phase inputs are required')
  effect_tags=[r['tag'] for r in e.get('descriptiveTag',[])]
  # Native13DA32F dispatches PRE_DAMAGE before querying damage and crit stats.
  self._emit(71,source.id,associated=target.id,event_tags=effect_tags)
  base=stat_attacker.stat(6 if 'ATTACK_DAMAGE' in params else 7)
  if self.native_source_damage_settings is None:
   source_value=persistent.numeric_amount(base,amount(e,'additiveAmountDecimal'),amount(e,'multiplierAmountDecimal'))
  else:
   has_stat=bool(params&{'ATTACK_DAMAGE','ABILITY_POWER'})
   try:source_value=source_damage.process_source_damage(base if has_stat else None,amount(e,'multiplierAmountDecimal'),amount(e,'additiveAmountDecimal'),has_source_stat=has_stat,attacker=self._native_source_damage_inputs(stat_attacker),target=self._native_source_damage_inputs(target),settings=self.native_source_damage_settings,controller_deltas=self.native_source_damage_controller_deltas)
   except (ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
   self.trace.append(dict(action='native source damage calculated',effect=id,source=source.id,target=target.id,isEraUnit=self.native_source_damage_is_era_battle,sourceFactor=source_value))
  # GetContextValue is retained before PRE_DAMAGE (native13DA04F), not
  # reconstructed from effects after a prior dispel or callback.
  value=contextual_source_damage(source_value,target.stat(1),amount(e,'multiplierAmountDecimal'),amount(e,'contextMultiplierDecimal'),context_value,percent)
  if dtype==1 or self.native_allow_chance_mechanics is False:critical=False
  elif self.native_critical_constants is None:critical=tape.boolean(id,target.id,'critical')
  else:
   chance=unit_critical_chance(stat_attacker,target,dtype,self.native_critical_constants['physical' if dtype==2 else 'special'])
   roll=tape.integer(id,target.id,'criticalRoll',100);critical=critical_roll(chance,roll)
   self.trace.append(dict(effect=id,action='native critical roll',target=target.id,chance=chance,roll=roll,critical=critical))
  if critical:
   # Original13DA42A dispatches CRIT before querying its damage multiplier.
   self._emit(8,source.id,associated=target.id,event_tags=effect_tags)
   value=f32(value*critical_multiplier(stat_attacker.stat(16),target.stat(62)))
   if self._damage_critical_stack and target.side=='opponent':
    counter=self._damage_critical_stack[-1];counter[0]=turns.int32(counter[0]+1)
  # Native13DA487 queries current modifiers after CRIT callbacks and before
  # ProcessMitigation13DA49F. PRE_DAMAGE may have installed them just above.
  value=f32(value*self._native_damage_multiplier(stat_attacker,target,e))
  defense=target.stat(8 if dtype==2 else 9);pen=stat_attacker.stat(10 if dtype==2 else 11)
  value=f32(value*mitigation(dtype,stat_attacker.level,defense,pen,stat_attacker.stat(60),combat_type=stat_attacker.combat_type or 1))
  spread=int(f32(value*amount(e,'resultVarianceDecimal')))
  if isinstance(tape,SeededDecisions) and value>0 and not clock.approximately(amount(e,'resultVarianceDecimal'),0):
   if not 0<=spread<1<<30:raise UnsupportedCombat('Native variance range exceeds a positive int32 bound')
   offset=f32(tape.integer(id,target.id,'varianceRoll',(spread*2)|1)-spread);value=f32(value+offset)
  elif spread:
   offset=tape.get(id,target.id,'variance')
   if type(offset)!=int or not -spread<=offset<=spread:raise UnsupportedCombat('Variance decision is outside native bounds')
   value=f32(value+offset)
  value=max(1.0,value);bypass=f32(value*max(0,min(1,stat_attacker.stat(29))))
  current_shield=turns.int32(target.protection+shields.UnitShieldPool(target).bonus)
  shield=min(float(current_shield),f32(value-bypass));hp=f32(value-shield)
  if 'NO_KILL' in params:hp=max(0,min(hp,target.health-1))
  #13DA68A..6F0 captures excess before ApplyAttackDamage's PRE_RECEIVE
  # and health/kill reactions. A later final-HP difference cannot replace it.
  record_health=max(0,min(target.health,int(target.stat(1))))
  record_excess=max(0.0,f32(hp-f32(record_health)))
  self._emit(48,target.id,associated=source.id,event_tags=effect_tags)
  #Native Initialize sets1E9=true; ApplyAttackDamage1C494B2 clears it AFTER
  #PRE_RECEIVE_DAMAGE, even when the later actual pool change is zero.
  if target.id in self.native_unscathed_latches:self.native_unscathed_latches[target.id].attack_damage_started()
  old=target.health;minimum,_=self._limits(target)
  actual=self.update_health(target,-int(hp),-int(shield))
  recent_damage=f32(turns.int32(int(hp)+int(shield)))
  source.blackboard['RECENT_DAMAGE_VALUE']=recent_damage;source.blackboard_sources['RECENT_DAMAGE_VALUE']=id
  if self._counter_frame is None and target.stat(58)>0 and 'NO_COUNTER_ATTACK' not in params and not closed_counter:raise UnsupportedCombat('Counterattack phase inputs are required')
  self._emit(58,source.id,associated=target.id,event_tags=effect_tags)
  if minimum is not None and old>minimum and target.health==minimum:self._emit(63,target.id)
  self.trace.append(dict(effect=id,action='damage',target=target.id,source=source.id,statAttacker=stat_attacker.id,contextValue=context_value,contextMultiplier=amount(e,'contextMultiplierDecimal'),sourceFactor=source_value,damage=value,hpDamage=-actual,protectionDamage=int(shield),critical=critical))
  if self._counter_frame is not None:self._counter_hit(e,source,target,tape)
  # ApplyAttackDamage1C499DD latches the first positive-HP -> zero transition.
  # KILL17 and OnUnitKilled occur inline, not at death-animation completion.
  if old>0 and target.health<=0:
   self.deaths[target.id]=DeathLatch(source.id,id,tuple(effect_tags))
  if target.health<=0:
   self._emit(17,source.id,associated=target.id,event_tags=effect_tags)
   self.criteria.kill(source)
   if self.battle_statistics is not None:self.battle_statistics.unit_killed(self._statistics_unit(source.id))
   self.trace.append(dict(action='kill callback',unit=source.id,victim=target.id,effect=id))
   self.trace.append(dict(action='death completion pending',unit=target.id))
   if self.native_death_wait_profiles:
    if self.native_death_frame_time is None:raise UnsupportedCombat('Native death frame and attacking-unit lists are required')
    if self.attack_registrations.inline_death_request_allowed(target.id):
     #ApplyAttackDamage1C49AF0..1C49B3E requests PlayDeath at count<=1,
     #after KILL/OnUnitKilled and before RECEIVE_CRIT/recent/RECEIVE_DAMAGE.
     self._start_native_character_death(target.id,self.native_death_frame_time,None)
    else:
     # Nested assists retain their parent in attackingUnits270. Native skips
     # this request; ResolveAbility1C4A160 removes each real attacker and
     # requests death only when the last registration has been removed.
     self.trace.append(dict(action='native inline death deferred for active attackers',unit=target.id,
       attackers=tuple(self.attack_registrations.attacking_units[target.id])))
  if critical:self._emit(9,target.id,associated=source.id,event_tags=effect_tags)
  target.blackboard['RECENT_DAMAGE_VALUE']=recent_damage;target.blackboard_sources['RECENT_DAMAGE_VALUE']=id
  self._emit(13,target.id,associated=source.id,event_tags=effect_tags)
  native_records.invoke(self,'BattleDamageRecordDO',source_unit_id=native_records.unit_id(self,stat_attacker.id),
   source_owner=0 if stat_attacker.side=='player' else 1,target_unit_id=native_records.unit_id(self,target.id),
   target_owner=0 if target.side=='player' else 1,damage=value,excess_damage=record_excess,is_crit=critical,
   parent_record=None,target_death_required_for_encounter=target.death_required_for_encounter)
  #DamageApplied13DA838 receives final float damage BEFORE split/truncation,
  #caps/overkill, after ApplyAttackDamage callbacks and before health steal.
  if self.battle_statistics is not None:self.battle_statistics.damage_applied(self._statistics_unit(source.id),self._statistics_unit(target.id),value,critical)
  if 'NO_HEALTH_STEAL' not in params and source.stat(27)>0:
   if self.native_heal_mode is not None:
    immunity=self.native_heal_mode.health_recovery_immunity_tag
    if any(p.kind==6 and immunity in p.affected for p in source.effects):self.trace.append(dict(action='native health steal immune',unit=source.id,tag=immunity))
    else:self._apply_native_heal(source.id,source.id,encounter_recovery.cvttss2si(f32(value*source.stat(27))),0,source_effect=id,track_healing_stat=False,resolve_heal_triggers=True)
   else:self._recover(source,int(f32(value*source.stat(27))),{'health_steal_recovery'})
  # Native13DA925..13DA937 stores final floating damage, not actual HP loss.
  return value

 def _counter_hit(self,e,source,target,tape):
  frame=self._counter_frame
  if not reactions.eligible(window=frame.window,can_counter='NO_COUNTER_ATTACK' not in e.get('param',[]),actor=frame.actor,source=source,target=target):return
  # Native consumes nextInt(100) even when counter rating is zero. Do not
  # infer a missing decision or silently change the later RNG draw order.
  roll=tape.integer(e['id'],target.id,'counterRoll',100);chance=target.stat(58)
  self.trace.append(dict(action='counter roll',unit=target.id,roll=roll,chance=chance))
  if not reactions.passed(chance,roll):return
  candidates=frame.targeting.pool(self.units,target.id) if frame.targeting else frame.pools[target.id]
  pool=reactions.targets(self.units,candidates,source.id,native_pool=frame.targeting is not None)
  if not pool:return
  index=tape.integer(e['id'],target.id,'counterTargetIndex',len(pool));chosen=pool[index]
  frame.queued.setdefault(target.id,[]).append(chosen)
  self.trace.append(dict(action='counter queued',unit=target.id,target=chosen))

 def _effect(self,id,owner,selected,context,indices,tape,source_id=None,condition_target=None,stacking_line=None,effect_reference=None,creator_id=None):
  e=self.data['effect'][id];params=set(e.get('param',[]));indices=indices or e.get('contextIndex',[])
  if source_id is not None and source_id!=owner:raise UnsupportedCombat('Native source/stat override flags are not implemented')
  if any(type(i)!=int or i<0 or i>=len(context) for i in indices):raise UnsupportedCombat('Native result context index is unavailable')
  contexts=[context[i] for i in indices] if indices else context[-1:]
  scalar=0.0
  if e['type']==1 or amount(e,'contextMultiplierDecimal') or GATES&params or 'CONTEXTUAL_FILTER' in params:
   if any(c is None for c in contexts):raise UnsupportedCombat('Native result context unavailable')
   for c in contexts:
    for value in c.values():scalar=f32(scalar+value)
  if GATES&params:
   # CB0ED0 is the native absolute comparison, not relative Approximately.
   if 'CONTEXTUAL_EXECUTE' in params and abs(f32(scalar))<f32(.000001) or 'CONTEXTUAL_SKIP' in params and scalar>0:context.append({});return
  # Local scripted resolution has no unit-target execution. Keep its
  # explicit event-interpreter path independent of module selection seeds.
  native_resolution=e['type']==27 and self.native_scripted_outcome_build is not None
  if native_resolution and not isinstance(tape,SeededDecisions):raise UnsupportedCombat('Native scripted outcomes require actual common seeded scheduling')
  no_target_resolution=e['type']==27 and not e.get('target') and not native_resolution
  selected_ally=(tape.selected_ally if isinstance(tape,SeededAbilityDecisions) and not tape.in_triggered and tape.module_owner==owner
                else self._selected_ally(owner))
  if isinstance(tape,SeededDecisions) and selected_ally is _UNKNOWN_SELECTED_ALLY and any(t.get('battleSide',1)==2 and (t.get('unitSelect',1)==2 or t.get('excludeSelectedTarget')) for t in e.get('target',[])):raise UnsupportedCombat('Actual native selected-ally controller state is unknown')
  seeded_choice=(len(e.get('target',[]))!=1 and not no_target_resolution) or any(t.get('unitSelect') in (3,5,7,8) for t in e.get('target',[]))
  if seeded_choice:
   if not isinstance(tape,SeededDecisions):raise UnsupportedCombat('Choice effects require native seeded module targeting')
   targets=[] if isinstance(tape,SeededAbilityDecisions) and not tape.in_triggered else list((tape.target_checkpoint or {}).get('targets',[]))
  else:targets=self._targets(e,owner,selected,selected_ally=selected_ally)
  kind=e['type'];source=self.units[source_id or owner]
  if creator_id is not None and creator_id not in self.units:raise UnsupportedCombat('Native persistent creator is absent')
  damage_source=self.units[creator_id] if kind==1 and 'SOURCE_OVERRIDE_CREATOR' in params and creator_id is not None else source
  damage_tracking_current=None
  if kind==1 and self.battle_tracking is not None and self.turn_machine is not None and self.turn_machine.current_unit is not None:damage_tracking_current=self._statistics_unit(self.turn_machine.current_unit)
  if isinstance(tape,SeededAbilityDecisions) and not tape.in_triggered:
   root=tape.root_effect
   if type(root) is not tuple or len(root)!=3 or root[:2]!=(owner,id) or type(root[2]) is not int or not 0<=root[2]<len(tape.module_effects) or tape.module_owner!=owner or tape.module_effects[root[2]]!=id or len(tape.selection_seeds)!=len(tape.module_effects) or tape.targets is None:raise UnsupportedCombat('Native ability root-module instance context is absent')
   pool=tape.targets.execution_candidates(e.get('applyType',1),tape.evasion_cache)
   targets=self._native_qualify(id,owner,pool,selected,selection_seed=tape.selection_seeds[root[2]],previous_targets=self._native_previous_targets(context) if any(row.get('unitSelect')==5 for row in e['target']) else None,selected_ally=selected_ally)
   tape.target_checkpoint=dict(effect=id,owner=owner,targets=list(targets))
  # ApplyToValidTargets13DE744..13DE7D6 removes every candidate other
  # than conditionTarget, including all candidates when it is null. Keep
  # side/alive/deployment/category predicates; never replace them with it.
  if 'CONTEXTUAL_FILTER' in params:
   # AggregateContextualValues13E0339..13E03DD sums by controller identity;
   # ApplyToValidTargets13DE638..13DE741 removes absent/near-zero entries.
   values={}
   for c in contexts:
    for key,value in c.items():values[key]=f32(values.get(key,0)+f32(value))
   targets=[t for t in targets if t in values and not abs(values[t])<f32(.000001)]
  if 'CONDITIONAL_FILTER' in params:targets=[t for t in targets if t==condition_target]
  if isinstance(tape,SeededAbilityDecisions) and not tape.in_triggered:
   tape.target_checkpoint['targets']=list(targets)
   self.trace.append(dict(action='native ability module qualified',effect=id,owner=owner,moduleIndex=tape.root_effect[2],selectionRoll=tape.selection_seeds[tape.root_effect[2]],targets=list(targets)))
  failed_chances=None
  if isinstance(tape,SeededDecisions):
   # PARALYSIS3 uses the same native persistent-module chance/resistance
   # envelope as CURSE4; no stun-specific selection draw is introduced.
   # HEALTH_LIMIT20 also uses PersistentEffectModule13E2200's envelope;
   # its admitted amount calculation adds no random draw.
   # BlackboardLimit13D6280 uses that same prepass; admitted type42 is
   # unavoidable and additive-only, so its concrete leaf consumes no draw.
   if kind not in (1,2,3,4,5,6,7,8,9,11,12,18,20,21,22,25,26,27,29,32,33,35,36,41,42,46) or kind==27 and not native_resolution or kind==9 and not e.get('triggerCondition'):raise UnsupportedCombat('Native random scheduling for this module is not verified: '+id)
   checkpoint=tape.target_checkpoint
   if checkpoint['effect']!=id or checkpoint['owner']!=owner or any(t not in targets for t in checkpoint['targets']):raise UnsupportedCombat('Native qualified-target checkpoint does not match this effect')
   targets=list(checkpoint['targets'])
   # All target rolls precede metrics and concrete-module processing. Native
   # FailedChanceRoll consumes a draw even at chance0/100.
   failed_chances={target_id for target_id in targets if tape.integer(id,target_id,'chanceRoll',100)>=e.get('chance',100)}
  elif kind not in (11,27) and not (kind==9 and not e.get('triggerCondition')):
   failed_chances={target_id for target_id in targets if e.get('chance',100)<100 and not tape.boolean(id,target_id,'chance')}
  # Native base module records its qualified target count before invoking
  # ApplyToTargets. Chance-failure flags/resistance do not turn this into a
  # successful-buff count. Keep these local metrics out of account requests.
  if len(targets)>1 and (isinstance(tape,SeededDecisions) or all(self.units[id].squad_position_priority is not None for id in targets)):
   before=list(targets)
   try:targets=effect_order.sort_targets(targets,{id:self.units[id].squad_position_priority for id in targets})
   except effect_order.UnsupportedEffectOrder as error:raise UnsupportedCombat(str(error)) from error
   self.trace.append(dict(effect=id,action='native effect targets sorted',chanceOrder=before,applicationOrder=list(targets)))
  # ApplyToValidTargets13DEE7F logs once after complete qualification/chance
  # flags and before metrics/concrete target application, even for empty pools.
  native_records.invoke(self,'BattleEffectRecordDO')
  try:self.criteria.effect(self.units[owner],e,len(targets),creator_source_verified=kind==1 and 'SOURCE_OVERRIDE_CREATOR' in params)
  except criteria.UnsupportedCriteria as error:raise UnsupportedCombat(str(error)) from error
  if kind==9 and not e.get('triggerCondition'):
   if e.get('descriptiveTag') or e.get('expirationCondition'):raise UnsupportedCombat('Untriggered persistent marker lifetime is not verified: '+id)
   if not targets:context.append({});return
   if targets!=[owner]:raise UnsupportedCombat('ApplyEffect ownership routing needs verification')
   # AutoTriggerEffect1AEDFD6 creates the actual synthetic condition record
   # before its child graph, even when the server filter suppresses that row.
   native_records.invoke(self,'BattleConditionRecordDO')
   for ref in e.get('effectReference',[]):self._effect(ref['id'],owner,selected,context,ref.get('contextIndex',[]),tape,source_id,condition_target,effect_reference=ref,creator_id=creator_id)
   native_records.invoke(self,'BattleEffectAppliedRecordDO')
   return
  if kind==11:
   if failed_chances is None:failed_chances={t for t in targets if e.get('chance',100)<100 and not tape.boolean(id,t,'chance')}
   result={}
   for target_id in targets:
    value=0.0
    if not failed_chances or target_id not in failed_chances:
     if 'COUNT_ACTIVE_EFFECTS' in params:
      wanted=tags(e,'effectedTag')
      # QueryCount13E48C0..13E4A04 enumerates every applied instance's
      # descriptive tags. An instance with two matching tags contributes2.
      for tracker in self.units[target_id].effects:
       definition=self.data['effect'].get(tracker.id)
       if definition is None or tracker.tags!=tags(definition):raise UnsupportedCombat('Active-effect tag provenance is unavailable: '+tracker.id)
       for tag in tracker.tags:
        if not wanted or tag in wanted:value=f32(value+1.0)
     else:value=1.0
    result[target_id]=value
   context.append(result);return
  if kind==27:
   if native_resolution:
    if self.turn_machine is None:raise UnsupportedCombat('Actual native FSM is required for scripted status override')
    try:resolution=scripted_outcome.resolve(victory='VICTORY' in params,defeat='DEFEAT' in params,draw='DRAW' in params,
      additive_amount=amount(e,'additiveAmountDecimal'),qualified_targets=tuple(targets),
      chance_failures=frozenset(failed_chances),native_build=self.native_scripted_outcome_build)
    except scripted_outcome.UnsupportedScriptedOutcome as error:raise UnsupportedCombat(str(error)) from error
    if resolution.override not in self.native_scripted_outcome_allowed:raise UnsupportedCombat('Native scripted resolution outcome is outside the admitted lifecycle')
    recorder=getattr(self,'native_recording',None)
    ordinal=len(recorder.invocations)-1 if isinstance(recorder,native_records.NativeRecorder) else None
    token=recorder.invocations[ordinal] if ordinal is not None else None
    event=scripted_outcome.NativeExecution(id,owner,self.native_scripted_outcome_build,self.data['version'],
      scripted_outcome.effect_digest(e),f32(scalar),tuple(targets),frozenset(failed_chances),resolution,ordinal,token)
    def write_override(status,stars):
     self.turn_machine.override=status;self.turn_machine.victory_star_override=stars
    scripted_outcome.execute(resolution,write_override=write_override,append_result=context.append)
    self.native_scripted_outcome_events.append(event)
    self.trace.append(dict(action='native scripted resolution executed',effect=id,owner=owner,
      override=resolution.override,victoryStarOverride=resolution.victory_star_override,
      statusUnchanged=self.turn_machine.status,targets=tuple(targets),effectRecordOrdinal=ordinal))
    return
   outcome=next(p for p in params if p in ('VICTORY','DEFEAT','DRAW'))
   if self.outcome and self.outcome!=outcome:raise UnsupportedCombat('Conflicting native resolution signals')
   self.outcome=outcome;context.append({});return
  # Native13DEBAC..13DECC7 prepares every target chance flag before the
  # concrete module begins per-target resistance/application. DecisionTape
  # still supplies observed outcomes; 100% native RNG draws are not inferred.
  if failed_chances is None:failed_chances={target_id for target_id in targets if e.get('chance',100)<100 and not tape.boolean(id,target_id,'chance')}
  if kind==7:
   if self.native_bonus_identities is None or self.native_selected_targets is None or self.native_bonus_callbacks is None:raise UnsupportedCombat('Native bonus-move controller bindings are not configured')
   if type(effect_reference) is not dict or effect_reference.get('id')!=id:raise UnsupportedCombat('The actual native bonus effect reference and quota are required')
   retained=self.native_selected_targets[owner];callbacks=self.native_bonus_callbacks
   if retained['enemy'] is None:
    enemy=callbacks['select'](self,owner)
    if enemy is not None and (type(enemy) is not str or enemy not in self.units or self.units[enemy].side==source.side):raise UnsupportedCombat('Native bonus target selector returned an invalid enemy')
    retained['enemy']=enemy
   try:
    instance=self.native_bonus_identities.instance(effect_reference)
    result=bonus_moves.apply(e,instance,counters=source.bonus_moves_given,targets=tuple(targets),context_scalar=scalar,
       chance_failures=failed_chances,enemy_target=retained['enemy'],ally_target=retained['ally'],
       valid_enemy=lambda target:self.units[target].health>0 and not self.units[target].fled,
       paralyzed=lambda target:reactions.stunned(self.units[target]),recently_summoned=lambda target:self.units[target].recently_summoned,
       before_move=lambda target:callbacks['before'](self,target),
       perform_move=lambda actor,enemy,ally:bonus_runtime.perform_bonus_move(self,actor,enemy,ally,parent_tape=tape,finish_evaluate=lambda:callbacks['finish'](self)))
   except (bonus_moves.UnsupportedBonusMove,bonus_runtime.UnsupportedBonusRuntime) as error:raise UnsupportedCombat(str(error)) from error
   self.trace.append(dict(effect=id,action='native bonus-move module executed',owner=owner,result=dict(result)))
   context.append(result);return
  if kind==32:
   mode=getattr(self,'native_input_battle_type',None)
   try:result=battle_type_query.query(e,mode,tuple(targets),failed_chances,**getattr(self,'native_battle_type_query_profile',{}))
   except (ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
   self.trace.append(dict(effect=id,action='native battle-type query',battleType=mode,result=dict(result)))
   context.append(result);return
  if kind in (35,36,41):
   if self.native_squad_blackboards is None:raise UnsupportedCombat('Actual squad blackboard state is not configured')
   try:result=self.native_squad_blackboards.apply(e,owner_id=owner,owner_side=self.units[owner].side,targets=tuple(targets),scalar=scalar,chance_failures=failed_chances,emit=self._emit,on_change=self._squad_blackboard_changed)
   except squad_blackboard.UnsupportedSquadBlackboard as error:raise UnsupportedCombat(str(error)) from error
   self.trace.append(dict(effect=id,action='native squad blackboard applied',type=kind,owner=owner,result=dict(result)))
   context.append(result);return
  if kind==46:
   if self.native_blackboard_epsilon is None:raise UnsupportedCombat('Native blackboard loop requires explicit Mathf.Epsilon')
   result={}
   for target_id in targets:
    try:count=blackboard_loop.count(self.units[target_id].blackboard.get(e['blackboardName'],0),amount(e,'additiveAmountDecimal'),amount(e,'contextMultiplierDecimal'),scalar,epsilon=self.native_blackboard_epsilon)
    except (ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
    # Concrete13D6BC0 never reads chanceRollFailures, although the base
    # module has consumed every chance draw before entering this method.
    for iteration in range(max(0,count)):
     child_context=[]
     origin=blackboard_loop.ChildOrigin(owner,e.get('stackingLineOverride') or stacking_line or '')
     for ref in e.get('effectReference',[]):
      if isinstance(tape,SeededDecisions):self._seeded_triggered_child(ref,self.units[owner],origin,None,child_context,tape,None)
      else:self._effect(ref['id'],owner,None,child_context,ref.get('contextIndex',[]),tape,stacking_line=origin.stacking_line,effect_reference=ref)
    result[target_id]=float(count)
   self.trace.append(dict(effect=id,action='native blackboard loop executed',owner=owner,result=dict(result)))
   context.append(result);return
  result={};damage_criticals=[0]
  for target_id in targets:
   target=self.units[target_id]
   # BlackboardQuery13D7EFF..13D8111 does not read chanceRollFailures.
   # Its base chance draw is still consumed above, including at chance0.
   if target_id in failed_chances and kind not in (21,22):
    if kind in (1,2,5,12,25,26,42):result[target_id]=0
    continue
   if kind==2 and 'SPEED_FILL' in params and e.get('applyType',1)!=1 and 'UNRESISTABLE' not in params:
    # RecoveryModule13E7964..13E7AB2: unavoidable/unresistable bypass;
    # otherwise ProcessResistance, then RESISTED/WAS_RESISTED before return0.
    # Recovery has no persistent IsBuff bypass, even for a positive amount.
    if self.native_resistance_config is None:resisted=tape.boolean(id,target_id,'resisted')
    else:
     config=self.native_resistance_config
     bypass=not self.native_allow_chance_mechanics or source.id in config['allies'][target_id]
     if bypass:resisted=False
     else:
      chance=resistance.unit_resistance_chance(source,target,config['constants'])
      roll=tape.integer(id,target_id,'resistanceRoll',100);resisted=resistance.resisted_roll(chance,roll)
      self.trace.append(dict(effect=id,action='native recovery resistance roll',target=target_id,chance=chance,roll=roll,resisted=resisted))
    if resisted:
     directed=[r['tag'] for r in e.get('descriptiveTag',[])] or None
     self._emit(33,target_id,associated=source.id,event_tags=directed)
     self._emit(34,source.id,associated=target_id,event_tags=directed)
     native_records.invoke(self,'BattleRecoveryRecordDO',source_unit_id=native_records.unit_id(self,source.id),
      source_owner=0 if source.side=='player' else 1,target_unit_id=native_records.unit_id(self,target_id),
      target_owner=0 if target.side=='player' else 1,recovery_type=1,amount=0.0,excess_amount=0.0,parent_record=None)
     result[target_id]=0.0
     continue
   if kind in (3,4,6,8,9,20,29,33) and e.get('applyType',1)!=1 and 'UNRESISTABLE' not in params:
    if self.native_resistance_config is None:resisted=tape.boolean(id,target_id,'resisted')
    else:
     config=self.native_resistance_config
     if 'FORCE_BUFF' in params:is_buff=True
     elif 'FORCE_DEBUFF' in params:is_buff=False
     elif kind==8:
      stat=MOD_STATS[next(p for p in params if p in MOD_STATS)]
      is_buff,_=persistent.numeric_flags(stat,amount(e,'additiveAmountDecimal'),amount(e,'multiplierAmountDecimal'),params,amount(e,'contextMultiplierDecimal'))
     elif kind in (3,4,6,9):is_buff=persistent.fixed_persistent_is_buff(kind,params)
     elif kind in (29,33):is_buff=False # Native105719A..10571E1; force flags handled above.
     else:raise UnsupportedCombat('Native resistance buff classification is not implemented: '+id)
     bypass=is_buff or not self.native_allow_chance_mechanics or source.id in config['allies'][target_id]
     if bypass:resisted=False
     else:
      chance=resistance.unit_resistance_chance(source,target,config['constants'])
      roll=tape.integer(id,target_id,'resistanceRoll',100);resisted=resistance.resisted_roll(chance,roll)
      self.trace.append(dict(effect=id,action='native resistance roll',target=target_id,chance=chance,roll=roll,resisted=resisted))
    if resisted:
     native_records.invoke(self,'BattleEffectAppliedRecordDO')
     continue
   if kind==25:
    contexts=[]
    for ability,available in target.abilities.items():
     if available['kind'] not in ('special','unique'):continue
     definition=self.data['ability'][ability]
     try:maximum,_=turns.cooldown_definition(definition,available['tier'])
     except turns.UnsupportedTurn as error:raise UnsupportedCombat(str(error)) from error
     contexts.append(cooldown_recovery.CooldownContext(ability,available['kind'],maximum,target.cooldowns.get(ability,0),tuple(row['tag'] for row in definition.get('descriptiveTag',[]))))
    try:value=cooldown_recovery.query(tuple(contexts),tuple(row['tag'] for row in e.get('effectedTag',[])))
    except cooldown_recovery.UnsupportedCooldownRecovery as error:raise UnsupportedCombat(str(error)) from error
    result[target_id]=value
    self.trace.append(dict(effect=id,action='native ability cooldown queried',target=target_id,value=value,affectedTags=[row['tag'] for row in e.get('effectedTag',[])],countersChanged=False))
   elif kind==26:
    try:value=unit_values.query(target,params)
    except (unit_values.UnsupportedUnitValue,shields.UnsupportedShield,ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat(str(error)) from error
    result[target_id]=value
    self.trace.append(dict(effect=id,action='native unit value queried',target=target_id,pool=next(iter(params&(unit_values.POOLS|unit_values.LEVELS))),mode=next(iter(params&set(unit_values.MODES)),None),value=value))
   elif kind==12:
    stat=QUERY_STATS[next(p for p in params if p in QUERY_STATS)]
    if str(stat) not in target.stats:raise UnsupportedCombat('Native queried stat input is absent: '+str(stat))
    value=f32(target.stat(stat));result[target_id]=value
    self.trace.append(dict(effect=id,action='native stat queried',target=target_id,stat=stat,value=value))
   elif kind==1:
    self._damage_critical_stack.append(damage_criticals)
    try:result[target_id]=self._damage(e,damage_source,target,tape,scalar,stat_attacker=source)
    finally:self._damage_critical_stack.pop()
   elif kind==5:
    limit=2147483647 if 'DISPELL_ALL' in params else int(amount(e,'additiveAmountDecimal'))
    try:candidates=dispel.select_effects(target.effects,tags(e,'effectedTag'),limit,self.data['effect'])
    except ValueError as error:raise UnsupportedCombat(str(error)) from error
    for p in candidates:
     if any(x is p for x in target.effects):self._remove_persistent(target,p,source.id)
    result[target_id]=len(candidates)
   elif kind==21:
    if isinstance(tape,SeededDecisions) or self.native_blackboard_bounds is not None:
     result[target_id]=self._modify_native_blackboard(e,source,target,scalar);continue
    if amount(e,'contextMultiplierDecimal') or 'CONTEXT_MAX_MULTIPLIER' in params:raise UnsupportedCombat('Contextual blackboard changes require native callbacks and limits')
    # Native13D78C7: amount=old*multiplier+additive(+context, guarded).
    # AddValue1C4F520 adds that amount; BLACKBOARD_OVERRIDE replaces instead.
    # No blackboard-limit operation or resumed blackboard is accepted yet.
    name=e['blackboardName'];old=f32(target.blackboard.get(name,0))
    delta=persistent.numeric_amount(old,amount(e,'additiveAmountDecimal'),amount(e,'multiplierAmountDecimal'))
    value=delta if 'BLACKBOARD_OVERRIDE' in params else f32(old+delta)
    target.blackboard[name]=value;target.blackboard_sources[name]=id
    self.trace.append(dict(effect=id,action='blackboard modified',target=target_id,name=name,before=old,after=value))
    result[target_id]=1
   elif kind==22:
    value=f32(target.blackboard.get(e['blackboardName'],0))
    threshold=f32(f32(scalar*amount(e,'contextMultiplierDecimal'))+amount(e,'additiveAmountDecimal'))
    #13D7F70 tests EQUAL first; NOT_EQUAL follows all exact relational
    # comparisons. Equality uses Mathf.Approximately C78270, not Python ==.
    comparison=next((flag for flag in BLACKBOARD_COMPARISONS if flag in params),None)
    if comparison in ('EQUAL','NOT_EQUAL'):
     if self.native_blackboard_epsilon is None:raise UnsupportedCombat('Native blackboard equality requires explicit Mathf.Epsilon')
     equal=health_limits._approximately(value,threshold,self.native_blackboard_epsilon)
     result[target_id]=float(equal if comparison=='EQUAL' else not equal)
    elif comparison=='GREATER_THAN':result[target_id]=float(value>threshold)
    elif comparison=='LESS_THAN':result[target_id]=float(value<threshold)
    elif comparison=='GREATER_THAN_OR_EQUAL':result[target_id]=float(value>=threshold)
    elif comparison=='LESS_THAN_OR_EQUAL':result[target_id]=float(value<=threshold)
    else:result[target_id]=value
    self.trace.append(dict(effect=id,action='blackboard queried',target=target_id,name=e['blackboardName'],value=value,comparison=comparison,threshold=threshold,result=result[target_id]))
   elif kind==42:
    if any(p.kind==6 and p.affected&tags(e) for p in target.effects):raise UnsupportedCombat('Persistent immunity interaction is not verified: '+id)
    # BlackboardLimit13D6809 logs before ApplyPersistentEffect13D6862,
    # then SetBlackboardValueLimit13D6893 clamps the named current value.
    native_records.invoke(self,'BattleEffectAppliedRecordDO')
    p=Persistent(id,tags(e),tags(e,'effectedTag'),0,amount(e,'additiveAmountDecimal'),0,
       deepcopy(e.get('expirationCondition',[])),kind=42,source=source.id,stacking_line=e.get('stackingLineOverride') or stacking_line or '',context=scalar)
    self._add_persistent(target,p)
    result[target_id]=self._set_native_blackboard_limit(e,source.id,target)
   elif kind==2:
    if 'ABILITY_COOLDOWN' in params:
     if any(p.kind==6 and p.affected&tags(e) for p in target.effects):raise UnsupportedCombat('Native cooldown-recovery immunity is not implemented')
     contexts=[]
     for ability,available in target.abilities.items():
      if available['kind'] not in ('special','unique'):continue
      definition=self.data['ability'][ability]
      maximum,_=turns.cooldown_definition(definition,available['tier'])
      contexts.append(cooldown_recovery.CooldownContext(ability,available['kind'],maximum,target.cooldowns.get(ability,0),tuple(row['tag'] for row in definition.get('descriptiveTag',[]))))
     try:
      values=cooldown_recovery.recover(tuple(contexts),additive=amount(e,'additiveAmountDecimal'),multiplier=amount(e,'multiplierAmountDecimal'),context_value=scalar,context_multiplier=amount(e,'contextMultiplierDecimal'),context_max_multiplier='CONTEXT_MAX_MULTIPLIER' in params,modifier=self._native_recovery_multiplier(source,target,e,2),filter_by_tag='RECOVER_ABILITIES_TAG' in params,affected_tags=tuple(row['tag'] for row in e.get('effectedTag',[])))
     except cooldown_recovery.UnsupportedCooldownRecovery as error:raise UnsupportedCombat(str(error)) from error
     for change in values.changes:target.cooldowns[change.id]=change.after
     self.trace.append(dict(effect=id,action='native ability cooldown recovery',target=target_id,changes=[dict(id=c.id,before=c.before,after=c.after,requested=c.requested) for c in values.changes],actual=values.context_result,decreased=values.decreased,viewUpdated=False,battleRecordImplemented=False))
     # Native13E7935 notifies the ordinary unit module's slot6. The admitted
     # headless player/opponent path has no gameplay callback here.
     result[target_id]=values.context_result
     native_records.invoke(self,'BattleRecoveryRecordDO',source_unit_id=native_records.unit_id(self,source.id),
      source_owner=0 if source.side=='player' else 1,target_unit_id=native_records.unit_id(self,target_id),
      target_owner=0 if target.side=='player' else 1,recovery_type=2,amount=values.context_result,excess_amount=0.0,parent_record=None)
     continue
    if 'SPEED_FILL' in params:
     if any(p.kind==6 and p.affected&tags(e) for p in target.effects):raise UnsupportedCombat('Native speed-recovery immunity is not implemented')
     values=recovery.speed_fill(target.speed_fill,target.speed_overflow,additive=amount(e,'additiveAmountDecimal'),multiplier=amount(e,'multiplierAmountDecimal'),context_value=scalar,context_multiplier=amount(e,'contextMultiplierDecimal'),context_max_multiplier='CONTEXT_MAX_MULTIPLIER' in params,modifier=self._native_recovery_multiplier(source,target,e,1))
     enemy_removal=values.actual<0 and source.side=='player' and target.side=='opponent'
     if enemy_removal and self.move_statistics is None:raise UnsupportedCombat('Native player turn-meter removal requires initialized statistics observers')
     target.speed_fill=values.after
     # Native SetSpeedFill notifies IBattleView here, before writing overflow.
     # This headless component records that boundary; it invents no combat event.
     self.trace.append(dict(effect=id,action='native speed fill set',target=target_id,before=values.before,after=values.after,overflowAtViewNotification=target.speed_overflow,viewCallbackReplayed=False))
     target.speed_overflow=values.after_overflow
     args=dict(associated=source.id,event_tags=[r['tag'] for r in e.get('descriptiveTag',[])])
     if values.intended_condition:self._emit(values.intended_condition,target_id,**args)
     if values.actual:
      if enemy_removal:
       self.move_statistics.removed_turn_meter_from_enemy(-values.actual)
       self.trace.append(dict(effect=id,action='native player turn-meter removal recorded',source=source.id,target=target_id,amount=-values.actual,total=self.move_statistics.turn_meter_removed))
      self._set_speed_recovery_blackboard(target,values.actual,id)
      self._emit(values.actual_condition,target_id,**args)
     if 'PRIORITY' in params:
      # Native13E7D79 grants after fill, notifications and blackboard writes,
      # including a zero actual delta. The clock owns later pruning/selection.
      self.turn_priority=clock.grant_priority(self.turn_priority,target_id)
      self.trace.append(dict(effect=id,action='native turn priority granted',unit=target_id,queue=list(self.turn_priority)))
     result[target_id]=values.actual
     native_records.invoke(self,'BattleRecoveryRecordDO',source_unit_id=native_records.unit_id(self,source.id),
      source_owner=0 if source.side=='player' else 1,target_unit_id=native_records.unit_id(self,target_id),
      target_owner=0 if target.side=='player' else 1,recovery_type=1,amount=values.actual,excess_amount=0.0,parent_record=None)
     continue
    maximum=target.stat(1 if 'HEALTH' in params else 28)
    if self.native_heal_mode is not None:
     if any(p.kind==6 and p.affected&tags(e) for p in target.effects):raise UnsupportedCombat('Native recovery-immunity target qualification is not implemented')
     modifier=self._native_recovery_multiplier(source,target,e,0 if 'HEALTH' in params else 3)
     try:
      value=encounter_recovery.recovery_value(maximum,additive=amount(e,'additiveAmountDecimal'),multiplier=amount(e,'multiplierAmountDecimal'),modifier=modifier,context=scalar,context_multiplier=amount(e,'contextMultiplierDecimal'),context_max_multiplier='CONTEXT_MAX_MULTIPLIER' in params)
      requested=encounter_recovery.recovery_request(value,health='HEALTH' in params,definition_multiplier=amount(e,'multiplierAmountDecimal'))
     except (ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat('Native recovery amount is not supported') from error
     if 'HEALTH' in params:
      record_current=max(0,min(target.health,int(target.stat(1))));record_maximum=int(target.stat(1))
     else:
      pool=shields.UnitShieldPool(target)
      record_current=turns.int32(max(0,target.protection)+pool.bonus)
      record_maximum=turns.int32(int(target.stat(28))+pool.maximum_bonus)
     record_excess=max(0.0,f32(f32(f32(record_current)+value)-f32(record_maximum)))
     healed=self._apply_native_heal(target_id,source.id,requested if 'HEALTH' in params else 0,requested if 'SHIELD' in params else 0,source_effect=id,track_healing_stat=True,resolve_heal_triggers=True)
     native_records.invoke(self,'BattleRecoveryRecordDO',source_unit_id=native_records.unit_id(self,source.id),
      source_owner=0 if source.side=='player' else 1,target_unit_id=native_records.unit_id(self,target_id),
      target_owner=0 if target.side=='player' else 1,recovery_type=0 if 'HEALTH' in params else 3,
      amount=value,excess_amount=record_excess,parent_record=None)
     #RecoveryModule13E81AF returns XMM6, the pre-round calculation. The
     #ApplyHeal actual delta differs when capped, rounded or ineffective.
     result[target_id]=value
     self.trace.append(dict(effect=id,action='native recovery effect',target=target_id,healer=source.id,contextResult=value,requested=requested,actualHealth=healed.actual_health,actualShield=healed.actual_shield))
     continue
    if any(p.kind==33 for u in (source,target) for p in u.effects):raise UnsupportedCombat('Native healing callbacks are required for recovery modifiers')
    if amount(e,'contextMultiplierDecimal') or 'CONTEXT_MAX_MULTIPLIER' in params:raise UnsupportedCombat('Contextual health/shield recovery requires native healing callbacks')
    value=f32(f32(maximum*amount(e,'multiplierAmountDecimal'))+amount(e,'additiveAmountDecimal'))
    if 'HEALTH' in params:actual=self._recover(target,value,tags(e),source.id)
    else:
     old=turns.int32(target.protection+shields.UnitShieldPool(target).bonus)
     if not any(p.kind==6 and p.affected&tags(e) for p in target.effects):self.update_health(target,0,max(0,int(value)))
     actual=turns.int32(target.protection+shields.UnitShieldPool(target).bonus)-old
    result[target_id]=actual
   else:
    if any(p.kind==6 and p.affected&tags(e) for p in target.effects):raise UnsupportedCombat('Persistent immunity interaction is not verified: '+id)
    stat=MOD_STATS[next(p for p in params if p in MOD_STATS)] if kind==8 else 1 if 'MIN_HEALTH_LIMIT' in params else 2 if kind==20 else 0
    p=Persistent(id,tags(e),tags(e,'effectedTag'),stat,amount(e,'additiveAmountDecimal'),amount(e,'multiplierAmountDecimal'),deepcopy(e.get('expirationCondition',[])),kind=kind,source=source.id,stacking_line=e.get('stackingLineOverride') or stacking_line or '',context=scalar)
    if kind==8 and not p.add and not p.multiplier and not persistent.contextual_amount(target.stats[str(stat)],0,0,scalar,amount(e,'contextMultiplierDecimal'),'CONTEXT_MAX_MULTIPLIER' in params):
     result[target_id]=0;continue
    result[target_id]=int(self._add_persistent(target,p,log_application=True))
  context.append(result)
  if kind==1 and self.battle_tracking is not None:
   self.battle_tracking.damage_effect_completed(damage_tracking_current,self._statistics_unit(source.id),damage_criticals[0],tuple(self._statistics_unit(target) for target in targets))

 def _execute_move(self,owner,id,tier,selected,tape,finish_evaluate=None,*,ally_target=_UNSET_SELECTED_ALLY):
  if self.outcome:raise UnsupportedCombat('Offline encounter already has a resolution signal')
  plan=ability_plan(id,tier,self.data,defer_triggered_effects=self.defer_triggered_effects)
  if owner not in self.units or not self.units[owner].alive or self.units[owner].fled or owner in self.deaths:raise UnsupportedCombat('Ability owner is unavailable')
  available=self.units[owner].abilities.get(id)
  if not available or available.get('tier')!=tier or available.get('kind') not in ('basic','special'):raise UnsupportedCombat('Ability/tier is not available to this unit')
  if reactions.stunned(self.units[owner]):raise UnsupportedCombat('Owner is stunned')
  if available['kind']=='special' and any(p.kind==4 for p in self.units[owner].effects):raise UnsupportedCombat('Owner has native CURSE/Ability Block; a normal special is unavailable')
  if self.units[owner].cooldowns.get(id,0)>0:raise UnsupportedCombat('Ability is on cooldown')
  action=self.action_states[owner]
  if action.move_state==1:raise UnsupportedCombat('Native unit is already performing a move')
  actual_ally=self._selected_ally(owner,ally_target)
  # PerformMove1C482DA increments even before effect execution; the finished
  # callback1D7A293 later changes PERFORMING_MOVE to HAS_PERFORMED_MOVE.
  self.action_states[owner]=replace(action,actions=turns.int32(action.actions+1),move_state=1)
  # PerformMove1C482E0/1C482E7 stores both supplied pointers before checking
  # the enemy. A basic's empty AllyTargetingRuleId does not clear its ally.
  if self.native_selected_targets is not None:
   self.native_selected_targets[owner]=dict(enemy=selected,ally=actual_ally)
   if selected is None or selected not in self.units or self.units[selected].health<=0 or self.units[selected].fled:raise UnsupportedCombat('Native invalid-target move continuation is not implemented')
  if selected is not None and (type(selected) is not str or selected not in self.units or self.units[selected].side==self.units[owner].side):raise UnsupportedCombat('Native move enemy target is outside its actual side')
  if actual_ally is not _UNKNOWN_SELECTED_ALLY and actual_ally is not None and (type(actual_ally) is not str or actual_ally not in self.units or self.units[actual_ally].side!=self.units[owner].side):raise UnsupportedCombat('Native move ally target is outside its actual side')
  if available['kind']=='special' and self.native_move_callbacks is not None:self._native_special_started(owner,id)
  if self.move_statistics is not None:self.move_statistics.admitted_move(self._statistics_unit(owner),id,self.native_original_basic_ids[owner])
  start_event,end_event=(36,11) if available['kind']=='basic' else (37,12)
  # PerformMove1C485A6/AttackFinished1C4927B use every descriptive tag and
  # associate the owner when that list is nonempty; the ability ID is not a
  # substitute for an empty/different tag list.
  ability_tags=[row['tag'] for row in self.data['ability'][id].get('descriptiveTag',[])]
  event_args=dict(selected=selected,event_tags=ability_tags,associated=owner if ability_tags else None)
  self._emit(start_event,owner,**event_args);self._emit(35,owner,**event_args)
  # PerformMove1C4863B..1C48672 sets only special cooldowns, after start
  # callbacks and before target/effect execution, not after the ability heals.
  if available['kind']=='special':self.units[owner].cooldowns[id]=turns.set_cooldown(plan['cooldown'],plan['cooldown'],self.units[owner].cooldowns.get(id,0),actual_type=0)
  if isinstance(tape,SeededAbilityDecisions):self._prepare_native_ability(owner,id,plan,selected,tape,selected_ally=actual_ally)
  # UnitMoveStart19BAB70 only resets the native turn timer. The FSM move
  # latch belongs to StartPlayerUnitMove19B1C1E, before this ability graph.
  self._apply_ability_graph(owner,id,plan,selected,tape,ability_tags)
  self._emit(end_event,owner,**event_args);self._emit(10,owner,**event_args)
  if finish_evaluate is None:
   if self.action_states[owner].queued:raise UnsupportedCombat('Queued native moves require the actual move-finish continuation')
   self.action_states[owner]=replace(self.action_states[owner],move_state=2)
   if available['kind']=='special' and self.native_move_callbacks is not None:self._native_special_finished(owner)
  else:
   if self.native_move_callbacks is None or self.native_move_observers is None:raise UnsupportedCombat('Native move-finish callbacks have not been configured')
   def read(actor):
    unit=self.units[actor]
    return replace(self.action_states[actor],health=unit.health,stunned=reactions.stunned(unit),fled=unit.fled)
   try:move_finish.finish_empty_queue_move(owner,0 if available['kind']=='basic' else 1,self.native_move_observers,set_move_state=lambda actor,state:self.action_states.update({actor:replace(self.action_states[actor],move_state=state)}),read_actions=read,special_finished=self._native_special_finished,evaluate=finish_evaluate,continue_queue=lambda actor:bonus_runtime.continue_queued_move(self,actor,parent_tape=tape,finish_evaluate=finish_evaluate))
   except move_finish.UnsupportedMoveFinish as error:raise UnsupportedCombat(str(error)) from error

 def _apply_ability_graph(self,owner,id,plan,selected,tape,ability_tags):
  """Shared ApplyEffects body without basic/special move callbacks."""
  context=[]
  try:self.criteria.ability(self.units[owner],self.data['ability'][id])
  except criteria.UnsupportedCriteria as error:raise UnsupportedCombat(str(error)) from error
  if isinstance(tape,SeededAbilityDecisions):
   #ApplyEffects18D20E3 counts first. Native39/40 translate to protocol38/39,
   #not the evasion events42..45. Owner38 is untagged and undirected.
   self._emit(38,owner)
   affected=self.attack_registrations.affected_targets[owner];snapshot=tuple(affected)
   for target in snapshot:
    self._emit(39,target,associated=owner,event_tags=ability_tags)
    if self.attack_registrations.affected_targets.get(owner) is not affected or tuple(affected)!=snapshot:raise UnsupportedCombat('Native pre-effect target enumeration reentry is not implemented')
   # ApplyEffects18D236E logs after PRE_EFFECT_TARGET callbacks and before
   # the cached evasion notifications. Suppressed records still consume index.
   native_records.invoke(self,'BattleAbilityRecordDO',source_unit_id=native_records.unit_id(self,owner),ability_id=id)
   self._native_cached_evasion_notifications(owner,ability_tags,tape)
  for module_index,ref in enumerate(plan['references']):
   if isinstance(tape,SeededAbilityDecisions):tape.root_effect=(owner,ref['id'],module_index)
   self._effect(ref['id'],owner,selected,context,ref.get('contextIndex',[]),tape,effect_reference=ref)
  if isinstance(tape,SeededAbilityDecisions):self._finish_native_ability(owner,ability_tags)
  return context

 def _finish_native_ability(self,owner,ability_tags):
  """Functional ApplyEffects completion before AttackFinished callbacks."""
  def receive(actor,target):self._emit(41,target,associated=actor,event_tags=ability_tags)
  def death(target):
   if self.native_death_frame_time is None:raise UnsupportedCombat('Native death frame time is required for ability completion')
   self._start_native_character_death(target,self.native_death_frame_time,None)
  try:self.attack_registrations.finish_targets(owner,receive_post_effect=receive,current_hp=lambda target:self.units[target].health,request_death=death)
  except attack_registrations.UnsupportedAttackRegistration as error:raise UnsupportedCombat(str(error)) from error
  self._emit(40,owner,event_tags=ability_tags)
  self.trace.append(dict(action='native ability affected targets resolved',unit=owner,affectedTargets=list(self.attack_registrations.affected_targets[owner])))

 def _native_cached_evasion_notifications(self,owner,ability_tags,tape):
  #ApplyEffects18D2383 walks cached native types0/1/2, then each evading set.
  #No current HP, target predicate or passed-mask test runs again here.
  cache=tape.evasion_cache
  if cache is None:raise UnsupportedCombat('Native evasion cache is absent before effects')
  for kind in (1,2,3):
   rows=cache.evading[kind];snapshot=tuple(rows)
   for target in snapshot:
    self.trace.append(dict(action='native cached evasion view boundary',unit=target,applyType=kind))
    self._emit(30,target,associated=owner,event_tags=ability_tags)
    self._emit(31,owner,associated=target,event_tags=ability_tags)
    if self.units[target].side=='player':
     self.native_player_successful_evasions=turns.int32(self.native_player_successful_evasions+1)
     if self.move_statistics is not None:self.move_statistics.evasion_successful()
    if tape.evasion_cache is not cache or cache.evading.get(kind) is not rows or tuple(rows)!=snapshot:raise UnsupportedCombat('Native evading-set mutation/reentry is not implemented')

 def _turn_tail(self,owner):
  # This entry is reached only after the synchronous normal/deferred-counter
  # component phase. Bonus/assist graphs and lethal phases remain guarded.
  u=self.units[owner]
  if not turns.single_action(u.action_count_min,u.action_count_max):raise UnsupportedCombat('Native single-action turn budget is not established')
  if self.outcome or self._pending_death_lifecycle() or any(x.squad_role==5 for x in self.units.values()):raise UnsupportedCombat('Native encounter/death/reinforcement turn completion is not implemented')
  rows=[replace(self.action_states[x.id],health=x.health,stunned=reactions.stunned(x),fled=x.fled) for x in self.units.values()]
  # Both actual GameConstants branches yield the same result here: no extra
  # actions, no queued moves, all component callbacks complete, move started.
  # Do not assume a setting when its possible values change the result.
  state=self.round_state
  states={turns.tail_state(rows,counter_pending=state.counter_pending,end_reached=state.end_reached,move_started=state.move_started,prevent_before_move=p,check_queues=q) for p in (False,True) for q in (False,True)}
  if states!={38}:raise UnsupportedCombat('Native turn-tail decision is not established')
  self._emit(32,owner)
  if self.outcome or self._pending_death_lifecycle():raise UnsupportedCombat('End-of-turn death/resolution ordering is not implemented')
  state.end_reached=True
  self._process_turn_cooldowns(owner)
  state.pending_owner=owner
  self.trace.append(dict(action='native turn tail replayed',unit=owner,state=38,nextState=39,roundEndExecuted=False))

 def _process_turn_cooldowns(self,owner):
  # ProcessCooldowns19B2430: specials first, then uniques carrying the exact
  # uniqueability_cooldown tag (metadata literal58EA720). Neither collection
  # tests current HP. Basic, leader, granted and ultimate contexts are absent.
  u=self.units[owner]
  for family in ('special','unique'):
   for id,available in u.abilities.items():
    if available['kind']!=family:continue
    definition=self.data['ability'][id]
    if family=='unique' and 'uniqueability_cooldown' not in {r['tag'] for r in definition.get('descriptiveTag',[])}:continue
    try:
     maximum,kind=turns.cooldown_definition(definition,available['tier'])
     if kind==1:
      before=u.cooldowns.get(id,0);u.cooldowns[id]=turns.cooldown(before,maximum,decrement=True)
      self.trace.append(dict(action='turn cooldown processed',unit=owner,ability=id,before=before,after=u.cooldowns[id]))
    except turns.UnsupportedTurn as error:raise UnsupportedCombat(str(error)) from error

 def _begin_turn(self,owner,action_offset):
  state=self.round_state
  if not state.started:raise UnsupportedCombat('Replay native round-start conditions before beginning the unit turn')
  if state.turn_owner is not None or state.move_started:raise UnsupportedCombat('A native unit turn is already in progress')
  if state.selected_owner is not None and state.selected_owner!=owner:raise UnsupportedCombat('Native speed selection belongs to a different unit')
  if owner not in self.units or not self.units[owner].alive or not self.units[owner].deployed or self.units[owner].fled or self.units[owner].squad_role==5:raise UnsupportedCombat('Native turn owner is unavailable')
  if self.outcome or self._pending_death_lifecycle():raise UnsupportedCombat('Turn-start death/resolution ordering is not implemented')
  if any(row.move_state==1 for row in self.action_states.values()):raise UnsupportedCombat('Outstanding native moves prevent unit turn start')
  u=self.units[owner]
  try:ready=turns.ready_state(self.action_states[owner],u.action_count_min,u.action_count_max,action_offset)
  except turns.UnsupportedTurn as error:raise UnsupportedCombat(str(error)) from error
  # StartUnitTurn19B12A4/12AB,19B1420..1477,19B16A9..171D. The
  # bonus-move counters reset for ALL registered units, not just the actor.
  state.end_reached=False;state.counter_pending=True
  for unit in self.units.values():unit.bonus_moves_given.clear()
  if self.native_death_mode is not None:self.death_statistics.turn_started()
  if self.battle_statistics is not None:
   self.battle_statistics.turn_started(self._statistics_unit(owner));self.battle_statistics.finalize_enemy_deaths()
   self.battle_tracking.turn_started(self._statistics_unit(owner))
  self.action_states[owner]=ready
  state.turn_owner=owner
  # StartUnitTurn19B1788: owner-scoped START_OF_TURN, after ready-state
  # initialization and its action-budget draw, before move selection.
  self._emit(25,owner)
  if self._pending_death_lifecycle() and not self._all_pending_deaths_scheduled():raise UnsupportedCombat('Turn-start death ordering is not implemented')
  self.trace.append(dict(action='native turn-start conditions replayed',unit=owner,actionCount=ready.maximum,actionDraw=action_offset,actionDrawBound=turns.action_span(u.action_count_min,u.action_count_max),targetSelectionSupported=False,statTrackingSupported=self.native_death_mode is not None))

 def begin_turn(self,owner,action_offset,decisions=()):
  """Replay source-backed ready state and START_OF_TURN atomically.

  Owner/action draw are explicit inputs; no RNG seed, owner selection, AI,
  battle-stat streak tracking or timed/view callbacks are invented.
  """
  self._require_round_finished()
  shadow=self._copy();shadow._event_budget=4096;shadow._active_tape=DecisionTape(decisions)
  shadow._counter_frame=reactions.CounterFrame('',{},[],window=False)
  shadow._begin_turn(owner,action_offset)
  shadow._active_tape=None;shadow._counter_frame=None
  self.__dict__.update(shadow.__dict__);return self.trace

 def begin_seeded_turn(self,owner):
  """Draw the native action budget from the battle stream and start a selected actor.

  This connects only the verified action-count draw and owner-scoped opening
  conditions. Turn selection, AI action/target choice, and later FSM stages
  remain separate prerequisites.
  """
  self._require_round_finished()
  if self.native_rng is None:raise UnsupportedCombat('Native battle RNG is not configured')
  if owner not in self.units:raise UnsupportedCombat('Native selected turn owner is unavailable')
  if self.round_state.selected_owner!=owner:raise UnsupportedCombat('Select this actor through native State30 before beginning its turn')
  u=self.units[owner]
  try:bound=turns.action_span(u.action_count_min,u.action_count_max)
  except turns.UnsupportedTurn as error:raise UnsupportedCombat(str(error)) from error
  shadow=self._copy();before=shadow.native_rng.seed;offset=shadow.native_rng.next_int(bound)
  shadow.trace.append(dict(action='native random draw',kind='actionCount',bound=bound,roll=offset,stateBefore=before,stateAfter=shadow.native_rng.seed))
  shadow._active_tape=SeededAbilityDecisions(shadow._native_ability_rng(owner),shadow.trace)
  shadow._counter_frame=reactions.CounterFrame('',{},[],window=False)
  shadow._begin_turn(owner,offset)
  shadow._active_tape=None;shadow._counter_frame=None
  self.__dict__.update(shadow.__dict__);return self.trace

 def _advance_time(self,ticks):
  # AdvanceUnitSpeedFill loops ALL controllers, advancing living/nonfled
  # fills, then special and unique SPEED_BASED contexts regardless of HP.
  # GetModifyCooldownAmount only reads MODIFY_COOLDOWN37 trackers. That
  # effect family is not supported yet; reject injected unknown instances
  # instead of pretending an unimplemented modifier contributes zero.
  try:ticks=clock.time_value(ticks)
  except clock.UnsupportedClock as error:raise UnsupportedCombat(str(error)) from error
  for u in self.units.values():
   # Recovery33 and blackboard-limit42 trackers are not MODIFY_COOLDOWN37
   # and do not participate in its native speed-based cooldown query.
   if any(p.kind not in (3,4,6,8,9,18,20,29,33,42) for p in u.effects):raise UnsupportedCombat('Native cooldown modifiers/unknown persistent families are not implemented')
   try:u.speed_fill,u.speed_overflow=clock.advance_fill(u,ticks)
   except clock.UnsupportedClock as error:raise UnsupportedCombat(str(error)) from error
   for kind in ('special','unique'):
    for id,row in u.abilities.items():
     if row.get('kind')!=kind:continue
     definition=self.data['ability'].get(id)
     if definition is None:raise UnsupportedCombat('Native cooldown ability definition is absent')
     try:
      maximum,cooldown_type=turns.cooldown_definition(definition,row['tier'])
      if cooldown_type!=2:continue
      maximum,rate=turns.speed_cooldown_definition(definition,row['tier'])
      before=u.cooldowns.get(id,0);u.cooldowns[id]=turns.speed_cooldown(before,maximum,rate,ticks)
     except turns.UnsupportedTurn as error:raise UnsupportedCombat(str(error)) from error
     self.trace.append(dict(action='native speed cooldown advanced',unit=u.id,ability=id,before=before,after=u.cooldowns[id],rate=rate,ticks=ticks))
   # OnUnitCooldownsChanged1C4A2A0 dispatches module slot6. Verified PvE
   # player is a no-op; opponent updates selected-unit ability UI only.
   self.trace.append(dict(action='native cooldown update boundary replayed',unit=u.id,viewUpdated=False,combatConditionFired=False))

 def advance_time(self,ticks):
  """Explicit native time component; not a full FSM/clock owner decision."""
  self._require_round_finished()
  if self.round_state.turn_owner is not None or self.round_state.move_started or self.round_state.clock_advanced:raise UnsupportedCombat('Native time already advanced or a unit turn is in progress')
  if self.outcome or self.deaths and self._pending_death_lifecycle():raise UnsupportedCombat('Native death/resolution speed progression is not implemented')
  shadow=self._copy();shadow._advance_time(ticks);shadow.round_state.clock_advanced=True
  self.__dict__.update(shadow.__dict__);return self.trace

 def select_turn(self,tie_index=None,*,native_rolls=False):
  """Native normal speed selection plus fill/cooldown advancement.

  Ties remain explicit observed/test draws. Priority/bonus queues, reserves,
  complete native view/timer/status orchestration and seeded RNG are guarded.
  """
  self._require_round_finished();state=self.round_state
  if not state.started:raise UnsupportedCombat('Replay native round-start conditions before selecting a unit')
  if state.clock_advanced or state.turn_owner is not None or state.move_started:raise UnsupportedCombat('Native time already advanced or a unit turn is in progress')
  if self._pending_death_lifecycle() or self.outcome or any(not u.deployed or u.squad_role==5 for u in self.units.values()):raise UnsupportedCombat('Native death/reinforcement speed selection is not implemented')
  if any(row.move_state==1 or row.queued for row in self.action_states.values()):raise UnsupportedCombat('Pending native moves/queues prevent speed selection')
  if type(native_rolls)!=bool or native_rolls and (tie_index is not None or self.native_rng is None):raise UnsupportedCombat('Native speed tie draws require configured RNG and no supplied outcome')
  shadow=self._copy()
  def draw(bound):
   before=shadow.native_rng.seed;value=shadow.native_rng.next_int(bound)
   shadow.trace.append(dict(action='native random draw',kind='turnTieIndex',bound=bound,roll=value,stateBefore=before,stateAfter=shadow.native_rng.seed))
   return value
  try:selection=clock.choose_next(list(shadow.units.values()),tie_index,priority=shadow.turn_priority,next_int=draw if native_rolls else None)
  except clock.UnsupportedClock as error:raise UnsupportedCombat(str(error)) from error
  if 'remainingPriority' in selection:shadow.turn_priority=selection['remainingPriority']
  shadow._advance_time(selection['ticks'])
  shadow.round_state.clock_advanced=True;shadow.round_state.selected_owner=selection['unit']
  shadow.trace.append(dict(action='native normal-speed unit selected',unit=selection['unit'],ticks=selection['ticks'],tieCandidates=selection['tieCandidates'],seededDecision=native_rolls,fullTurnExecution=False))
  self.__dict__.update(shadow.__dict__);return selection

 def _prepare_counter_actions(self,frame):
  # PrepareForCounterAttacks resets move/action state, except for recently
  # summoned units. It ALSO resets each admitted unit's bonus-move counters;
  # StartUnitTurn separately resets that collection for all registered units.
  members=[id for side in ('player','opponent') for id in frame.targeting.members[side]] if frame.targeting else list(self.units)
  for id in members:
   if not self.units[id].recently_summoned:
    self.action_states[id]=replace(self.action_states[id],actions=0,maximum=0,move_state=0)
    self.units[id].bonus_moves_given.clear()

 def skip_stunned_turn(self,decisions=(),*,end_round=False):
  """Native unable-to-move branch for a living, already-stunned actor.

  Death, flee, queued bonus moves, automatic target/action choice and full
  status/view evaluation are not inferred from a successful stun skip.
  """
  self._require_round_finished();owner=self.round_state.turn_owner
  if type(end_round)!=bool:raise UnsupportedCombat('Round replay option must be boolean')
  if owner is None or not self.action_states[owner].awaiting_opening:raise UnsupportedCombat('No native opening turn is awaiting a move')
  if self.native_targeting is None:raise UnsupportedCombat('Native targeting configuration is incomplete')
  if self.outcome or self._pending_death_lifecycle() or any(u.fled for u in self.units.values()):raise UnsupportedCombat('Stunned-turn death/flee ordering is not implemented')
  if not reactions.stunned(self.units[owner]):raise UnsupportedCombat('Native turn owner is not stunned')
  if any(row.move_state==1 or row.queued for row in self.action_states.values()):raise UnsupportedCombat('Outstanding native moves/queues prevent stunned-turn replay')
  shadow=self._copy();shadow._event_budget=4096;shadow._active_tape=DecisionTape(decisions)
  frame=reactions.CounterFrame(owner,{},[],window=False,targeting=shadow.native_targeting);shadow._counter_frame=frame
  # TriggerTurnStarted19BAD30 resets fills. StartPlayerUnitMove sets the move
  # latch BEFORE testing paralysis, then clears AwaitingOpeningMove1E75 and
  # evaluates the normal no-action -> counters -> end-of-turn path.
  shadow.units[owner].speed_fill=0.0;shadow.units[owner].speed_overflow=0.0
  shadow.round_state.move_started=True;shadow.action_states[owner]=replace(shadow.action_states[owner],awaiting_opening=False)
  shadow.trace.append(dict(action='native stunned opening move skipped',unit=owner))
  shadow._prepare_counter_actions(frame);shadow.round_state.counter_pending=False
  try:
   shadow._turn_tail(owner)
   if end_round:shadow._round_end(owner)
  except turns.UnsupportedTurn as error:raise UnsupportedCombat(str(error)) from error
  shadow._active_tape=None;shadow._counter_frame=None
  self.__dict__.update(shadow.__dict__);return self.trace

 def start_round(self,decisions=()):
  """Replay the native priority controller's round-start notification.

  Automatic clock selection, StartUnitTurn and native timed-battle callbacks
  remain separate. This does not assert full encounter execution readiness.
  """
  self._require_round_finished()
  if self.round_state.started or self.round_state.move_started:raise UnsupportedCombat('A native round is already in progress')
  if self.outcome or self._pending_death_lifecycle():raise UnsupportedCombat('Native encounter/death round progression is not implemented')
  shadow=self._copy();shadow._event_budget=4096;shadow._active_tape=DecisionTape(decisions)
  shadow._counter_frame=reactions.CounterFrame('',{},[],window=False)
  shadow._emit(3)
  if shadow._pending_death_lifecycle():raise UnsupportedCombat('Round-start death ordering is not implemented')
  shadow.round_state.started=True;shadow._active_tape=None;shadow._counter_frame=None
  shadow.trace.append(dict(action='native round-start conditions replayed',turnCount=shadow.round_state.turn_count,timerExecuted=False))
  self.__dict__.update(shadow.__dict__);return self.trace

 def _round_cleanup_guard(self):
  if self.native_death_mode is not None:
   main=[self.units[id] for side in ('player','opponent') for id in self.native_targeting.members[side]]
   current=self.units.get(self.turn_machine.current_unit) if self.turn_machine is not None else self.units.get(self.round_state.pending_owner)
   try:operations=death_turns.round_cleanup_operations(self.native_death_mode.combat_type,main,current)
   except death_turns.UnsupportedDeathTurn as error:raise UnsupportedCombat(str(error)) from error
   if operations['unload'] or operations['remove'] is not None:raise UnsupportedCombat('Native round-end unit unloading/removal is not implemented')
   return
  flags=[flag for u in self.units.values() for flag in (u.unload_on_turn_end,u.remove_on_turn_end)]
  if any(type(flag)!=bool for flag in flags):raise UnsupportedCombat('Native round cleanup flags are unknown')
  if any(flags):raise UnsupportedCombat('Native round-end unit unloading/removal is not implemented')

 def _round_end(self,owner):
  if self.round_state.pending_owner!=owner:raise UnsupportedCombat('No completed native turn tail is pending for this owner')
  self._round_cleanup_guard()
  if self._pending_death_lifecycle():raise UnsupportedCombat('Round-end death ordering is not implemented')
  state=self.round_state;started=state.started
  # EndRound19B27A4/19B2823..2833: counters precede RoundEnded subscribers.
  state.increment(self.units[owner].side)
  # OnRoundEnded172F5D0 makes TWO completed grouped dispatches. A handler
  # installed by ENDOFROUND2 must participate in the later ROUNDCOUNT1 pass.
  for event in (2,1):
   self._emit(event)
   if self._pending_death_lifecycle():raise UnsupportedCombat('Round-end death ordering is not implemented')
  self._round_cleanup_guard()
  state.move_started=False;state.started=False;state.pending_owner=None;state.turn_owner=None;state.selected_owner=None;state.clock_advanced=False
  self.trace.append(dict(action='native round end replayed',unit=owner,turnCount=state.turn_count,playerTurnCount=state.player_turn_count,opponentTurnCount=state.opponent_turn_count,roundStartConditionsExecuted=started,roundEndExecuted=True,recordingSupported=False))

 def finish_turn(self,decisions=()):
  """Finish a begun turn whose normal/counter phase was replayed separately."""
  self._require_round_finished()
  owner=self.round_state.turn_owner
  if owner is None or not self.round_state.move_started or self.round_state.counter_pending:raise UnsupportedCombat('No completed native attack phase is pending for this turn')
  shadow=self._copy();shadow._event_budget=4096;shadow._active_tape=DecisionTape(decisions)
  shadow._counter_frame=reactions.CounterFrame(owner,{},[],window=False)
  try:shadow._turn_tail(owner)
  except turns.UnsupportedTurn as error:raise UnsupportedCombat(str(error)) from error
  shadow._active_tape=None;shadow._counter_frame=None
  self.__dict__.update(shadow.__dict__);return self.trace

 def finish_round(self,decisions=()):
  """Continue a committed native turn tail through round notifications.

  An executed native script may leave a local resolution signal. No stage
  transition or win submission is inferred; deaths/cleanup remain guarded.
  """
  owner=self.round_state.pending_owner
  if owner is None or owner not in self.units:raise UnsupportedCombat('No completed native turn tail is pending')
  shadow=self._copy();shadow._event_budget=4096;shadow._active_tape=DecisionTape(decisions)
  shadow._counter_frame=reactions.CounterFrame(owner,{},[],window=False,targeting=shadow.native_targeting)
  try:shadow._round_end(owner)
  except turns.UnsupportedTurn as error:raise UnsupportedCombat(str(error)) from error
  shadow._active_tape=None;shadow._counter_frame=None
  self.__dict__.update(shadow.__dict__);return self.trace

 def advance_native_turn_tail(self,*,decisions=(),native_rolls=False,boundary=None):
  """Execute native cooldown/round-end and admitted synchronous State40/41.

  Encounter-end immediate requests take precedence. Later cutscene/camera
  callbacks require explicit native controller/layout inputs. Asynchronous
  callbacks remain guarded; this method does not manufacture their completion.
  """
  machine=self.turn_machine
  if machine is None or machine.current_unit not in self.units:raise UnsupportedCombat('Native current-unit turn state is absent')
  if machine.has_quit or machine.immediate_state is not None:raise UnsupportedCombat('Native immediate/quit state must run before the turn tail')
  phase=lifecycle.pending_state(machine);owner=machine.current_unit
  if phase not in (38,39,40,41):raise UnsupportedCombat('Native cooldown/round-end state is not pending')
  if self._pending_death_lifecycle():raise UnsupportedCombat('Complete native death callbacks before the turn tail')
  if phase==38 and (not self.round_state.end_reached or self.round_state.pending_owner is not None):raise UnsupportedCombat('Native end-of-turn boundary has not completed')
  shadow=self._copy();shadow._active_tape=shadow._death_decisions(decisions,native_rolls);shadow._event_budget=4096
  if phase==38:
   lifecycle.consume_state(shadow.turn_machine)
   shadow._process_turn_cooldowns(owner);shadow.round_state.pending_owner=owner
   shadow.turn_machine.next_state=39
  elif phase==39:
   lifecycle.consume_state(shadow.turn_machine)
   shadow._round_end(owner);shadow.turn_machine.next_state=40
  else:
   try:death_turns.finish_turn_boundary(shadow.turn_machine,boundary)
   except death_turns.UnsupportedDeathTurn as error:raise UnsupportedCombat(str(error)) from error
  shadow.trace.append(dict(action='native turn-tail state executed',unit=owner,state=phase,nextState=shadow.turn_machine.next_state,wholeBattleComplete=False))
  shadow._active_tape=None;self.__dict__.update(shadow.__dict__);return self.trace

 def execute(self,owner,id,tier=-1,selected=None,decisions=(),*,native_rolls=False):
  # Component replay keeps unknown counter phases guarded. Complete mutable
  # state and script unit identities commit together only after success.
  self._require_round_finished()
  if self.round_state.turn_owner is not None or self.round_state.selected_owner is not None:raise UnsupportedCombat('Replay the active native turn through its attack phase')
  shadow=self._copy();tape=shadow._decision_source(decisions,native_rolls);shadow._active_tape=tape;shadow._event_budget=4096
  try:
   shadow._execute_move(owner,id,tier,selected,tape)
  except (IndexError,KeyError) as error:raise UnsupportedCombat('Unresolved native execution input') from error
  shadow._active_tape=None;self.__dict__.update(shadow.__dict__)
  return self.trace

 def replay_attack_phase(self,owner,id,tier=-1,selected=None,decisions=(),*,target_pools,enemy_order):
  """Offline normal move then native deferred counter phase, atomically.

  Tactic-filtered pools and enemy iteration order are explicit observed/test
  inputs, not guessed AI or a verified seeded battle. Automatic turns, death,
  stages and battle submission are deliberately absent.
  """
  if owner not in self.units:raise UnsupportedCombat('Attack-phase owner is unavailable')
  if not isinstance(target_pools,dict) or set(target_pools)!=set(self.units):raise UnsupportedCombat('Every native tactic target pool is required')
  for unit,pool in target_pools.items():
   if not isinstance(pool,(list,tuple)) or any(type(t)!=str or t not in self.units or self.units[t].side==self.units[unit].side for t in pool):raise UnsupportedCombat('Invalid native enemy tactic pool')
   if len(set(pool))!=len(pool):raise UnsupportedCombat('Duplicate native enemy tactic target')
  expected={u.id for u in self.units.values() if u.side!=self.units[owner].side}
  if not isinstance(enemy_order,(list,tuple)) or any(type(t)!=str for t in enemy_order):raise UnsupportedCombat('Explicit native enemy iteration order is required')
  if len(set(enemy_order))!=len(enemy_order) or set(enemy_order)!=expected:raise UnsupportedCombat('Explicit native enemy iteration order is required')
  frame=reactions.CounterFrame(owner,{k:list(v) for k,v in target_pools.items()},list(enemy_order))
  return self._replay_phase(owner,id,tier,selected,decisions,frame)

 def configure_native_targeting(self,cells_by_side,tactics):
  try:layout=targeting.TargetingLayout.build(self.units,cells_by_side,tactics)
  except targeting.UnsupportedTargeting as error:raise UnsupportedCombat(str(error)) from error
  self.native_targeting=layout

 def configure_native_turn_state(self,state):
  if not isinstance(state,lifecycle.TurnMachine):raise UnsupportedCombat('Explicit native turn machine state is required')
  self.turn_machine=deepcopy(state)

 def configure_native_critical_constants(self,constants,*,allow_chance_mechanics):
  """Use native stat-derived chances with explicit recorded/test integer draws.

  Does not establish complete seeded battle draw order. Configure only with
  the physical/special GameConstants from the applicable client build.
  """
  keys={'rating_mod','level_min','level_max','per_level','base_chance'}
  if type(allow_chance_mechanics)!=bool:raise UnsupportedCombat('Native critical chance-mechanics setting is required')
  if not isinstance(constants,dict) or set(constants)!={'physical','special'}:raise UnsupportedCombat('Both native critical constant families are required')
  clean={}
  try:
   for family,row in constants.items():
    if not isinstance(row,dict) or set(row)!=keys:raise ValueError('Incomplete critical constants')
    clean[family]={key:f32(value) for key,value in row.items()}
    if clean[family]['rating_mod']<=0 or clean[family]['level_min']>clean[family]['level_max']:raise ValueError('Invalid critical constants')
  except (TypeError,ValueError,OverflowError) as error:raise UnsupportedCombat('Invalid native critical constants') from error
  self.native_critical_constants=clean
  self.native_allow_chance_mechanics=allow_chance_mechanics

 def configure_native_random_state(self,state):
  """Resume an explicit internal48-bit JavaRandom state, without seed XOR."""
  if type(state)!=int or not 0<=state<=JavaRandom.MASK:raise UnsupportedCombat('An explicit internal48-bit random state is required')
  rng=JavaRandom(0);rng.seed=state;self.native_rng=rng

 def _native_ability_rng(self,owner):
  if owner not in self.units:raise UnsupportedCombat('Native ability owner is unavailable')
  streams=self.native_random_streams
  if streams is None:return self.native_rng
  # Effect-module selection13DF42D, chance13DF490, evasion18D42FD,
  # resistance1C4F3C4, damage variance13DA509 and crit13DB16B all use
  # BattleContext.BattleRandom160. AbilitySelectionRandom168/170 belong
  # to AI choice only; executing a chosen ability must not advance them.
  rng=streams.battle
  if rng is None or type(getattr(rng,'seed',None))!=int or not callable(getattr(rng,'next_int',None)) or not callable(getattr(rng,'next',None)):raise UnsupportedCombat('Native shared battle RNG stream is unavailable')
  return rng

 def configure_native_character_ability_context(self,constants,*,allow_chance_mechanics,ally_pools,enemy_pools,main_units,bypass_category,counter_window_open):
  """Capture actual character module pools/configuration; ships stay guarded."""
  if type(allow_chance_mechanics)!=bool:raise UnsupportedCombat('Native chance-mechanics setting is required')
  if type(counter_window_open)!=bool or counter_window_open:raise UnsupportedCombat('Seeded ability replay requires an explicitly closed native counter window')
  if not isinstance(bypass_category,str) or not bypass_category:raise UnsupportedCombat('Native evasion bypass category is required')
  if any(u.squad_role==5 for u in self.units.values()):raise UnsupportedCombat('Character ability context does not support reinforcements')
  if any(u.combat_type!=1 for u in self.units.values()):raise UnsupportedCombat('Character ability context requires verified native character combat types')
  if any(u.fled or u.remove_on_turn_end or u.unload_on_turn_end for u in self.units.values()):raise UnsupportedCombat('Native fleeing/removal target qualification is not verified')
  if not isinstance(main_units,(list,tuple)) or any(type(id)!=str for id in main_units) or len(main_units)!=len(self.units) or set(main_units)!=set(self.units):raise UnsupportedCombat('Complete native main-controller order is required')
  if not isinstance(constants,dict) or set(constants)!={'physical','special'}:raise UnsupportedCombat('Both native evasion constant families are required')
  keys={'rating_mod','level_min','level_max','per_level','base_chance'};clean={}
  try:
   for family,row in constants.items():
    if not isinstance(row,dict) or set(row)!=keys:raise ValueError('Incomplete evasion constants')
    clean[family]={key:f32(value) for key,value in row.items()}
    if clean[family]['rating_mod']<=0 or clean[family]['level_min']>clean[family]['level_max']:raise ValueError('Invalid evasion constants')
  except (ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat('Invalid native evasion constants') from error
  pools=[]
  for mapping in (ally_pools,enemy_pools):
   if not isinstance(mapping,dict) or set(mapping)!=set(self.units):raise UnsupportedCombat('Actual module-side pools are required for every unit')
   output={}
   for id,rows in mapping.items():
    if not isinstance(rows,(list,tuple)) or any(type(t)!=str or t not in self.units for t in rows) or len(rows)!=len(set(rows)):raise UnsupportedCombat('Invalid native module-side pool')
    output[id]=list(rows)
   pools.append(output)
  for id in self.units:
   if set(pools[0][id])&set(pools[1][id]) or set(pools[0][id])|set(pools[1][id])!=set(self.units):raise UnsupportedCombat('Native character side pools must partition the main controllers')
  self.native_ability_context=dict(constants=clean,allies=pools[0],enemies=pools[1],main=list(main_units),bypassCategory=bypass_category,counterWindowOpen=counter_window_open)
  self.native_allow_chance_mechanics=allow_chance_mechanics

 def _native_previous_targets(self,context):
  # GetLastEffectResult13D56C0 returns the last dictionary (or static empty),
  # then ApplyToValidTargets13DE5DE..13DE619 passes its KEYS to CanBeApplied.
  if type(context) is not list or context and type(context[-1]) is not dict:raise UnsupportedCombat('Actual native previous effect-result dictionary is required')
  result=context[-1] if context else {}
  if any(type(id) is not str or id not in self.units for id in result):raise UnsupportedCombat('Previous effect-result controller is unavailable')
  return tuple(result)

 def _native_qualify(self,effect,owner,pool,selected,*,selection_seed=None,previous_targets=None,selected_ally=_UNSET_SELECTED_ALLY):
  definition=self.data['effect'][effect]
  target_rules=definition.get('target',[])
  if type(target_rules) is not list:raise UnsupportedCombat('Actual ordered native effect target rules are required')
  target_rule=target_rules[0] if target_rules else None
  if selected is not None and selected not in self.units:raise UnsupportedCombat('Actual native selected controller is unavailable')
  selected_ally=self._selected_ally(owner,selected_ally)
  if selected_ally is _UNKNOWN_SELECTED_ALLY and any(rule.get('battleSide',1)==2 and (rule.get('unitSelect',1)==2 or rule.get('excludeSelectedTarget')) for rule in target_rules):raise UnsupportedCombat('Actual native selected-ally controller state is unknown')
  # CanBeApplied13DF747 filters through IsImmuneToEffect13E0820, which
  # queries each incoming descriptive tag. OnImmuneEffectAdd19A4D3A..
  # 19A4F1B indexes the installed effect's affected tags, not its mere type.
  immune=set();incoming=tags(definition)
  for id in pool:
   for tracker in self.units[id].effects:
    if tracker.kind!=6:continue
    native=self.data['effect'].get(tracker.id)
    if native is None or native.get('type')!=6 or tracker.tags!=tags(native) or tracker.affected!=tags(native,'effectedTag'):raise UnsupportedCombat('Native immunity tracker provenance is unavailable')
    validate_effect(self.data['effect'],tracker.id)
    if incoming&tracker.affected:immune.add(id)
  if any(self.units[id].fled or self.units[id].remove_on_turn_end or self.units[id].unload_on_turn_end for id in pool):raise UnsupportedCombat('Native fleeing/removal target qualification is not verified')
  if not target_rules:return [id for id in pool if id not in immune]
  if selected_ally is not _UNKNOWN_SELECTED_ALLY and selection_seed is not None:
   try:
    matched=[unit.id for unit in selected_targets.resolve(self,target_rules,owner,
      potential=tuple(id for id in pool if id not in immune),selected_enemy=selected,selected_ally=selected_ally,
      previous_targets=previous_targets,seed=selection_seed)]
    if len(matched)!=len(set(matched)):raise UnsupportedCombat('Overlapping native target rules require repeated-target execution: '+effect)
    return matched
   except ValueError as error:raise UnsupportedCombat(str(error)) from error
  if len(target_rules)>1 or target_rule.get('unitSelect') in (3,5,7,8,9,10):
   if previous_targets is not None and (type(previous_targets) is not tuple or any(type(id) is not str or id not in self.units for id in previous_targets)):raise UnsupportedCombat('Actual native previous-target controllers are required')
   # ModuleCanBeApplied13DF675 copies the saved module roll to context38;
   # immunity removes candidates BEFORE Evaluate1034DB0 dispatches the rule.
   from types import SimpleNamespace
   from journey_target_rules import evaluate_preferred_rules
   try:
    matched=[unit.id for unit in evaluate_preferred_rules(self,target_rules,tuple(self.units[id] for id in pool if id not in immune),SimpleNamespace(self_unit=self.units[owner],selected_enemy=self.units[selected] if selected is not None else None,previous_targets=None if previous_targets is None else tuple(self.units[id] for id in previous_targets)),selection_seed)]
    if len(matched)!=len(set(matched)):raise UnsupportedCombat('Overlapping native target rules require repeated-target execution: '+effect)
    return matched
   except ValueError as error:raise UnsupportedCombat(str(error)) from error
  matches=set(self._targets(definition,owner,selected,selected_ally=selected_ally))
  return [id for id in pool if id in matches and id not in immune]

 def _prepare_native_ability(self,owner,id,plan,selected,tape,*,selected_ally=_UNSET_SELECTED_ALLY):
  config=self.native_ability_context
  if config is None or self.native_allow_chance_mechanics is None:raise UnsupportedCombat('Native character ability configuration is absent')
  selected_ally=self._selected_ally(owner,selected_ally)
  if self.data['ability'][id].get('allyTargetingRuleId') and (selected_ally is _UNKNOWN_SELECTED_ALLY or selected_ally is None):raise UnsupportedCombat('Actual native selected-ally choice is required; automatic ally selection is not implemented here')
  if selected is not None and selected not in config['enemies'][owner]:raise UnsupportedCombat('Native selected enemy is outside the actual enemy pool')
  if selected_ally is not _UNKNOWN_SELECTED_ALLY and selected_ally is not None and selected_ally not in config['allies'][owner]:raise UnsupportedCombat('Native selected ally is outside the actual ally pool')
  tape.selected_ally=selected_ally
  modules=[(ref['id'],self.data['effect'][ref['id']].get('applyType',1)) for ref in plan['references']]
  # Initialize18D133B/AddEffect18D1470 append a fresh module for EVERY
  # reference, even repeated definition IDs. Roll18D3BDF walks that list.
  tape.module_effects=tuple(effect for effect,_ in modules);tape.module_owner=owner
  tape.selection_seeds=tuple(tape.selection(effect,owner,'ability',module_index=index) for index,(effect,_) in enumerate(modules))
  indexed=[(index,kind) for index,(_,kind) in enumerate(modules)]
  targets=ability_targets.character_targets(indexed,config['allies'][owner],config['enemies'][owner],lambda index,pool:self._native_qualify(tape.module_effects[index],owner,pool,selected,selection_seed=tape.selection_seeds[index],selected_ally=selected_ally),rule_ordered=lambda index:len(self.data['effect'][tape.module_effects[index]]['target'])>1)
  try:self.attack_registrations.select(owner,targets.ally.affected,targets.enemy.affected)
  except attack_registrations.UnsupportedAttackRegistration as error:raise UnsupportedCombat(str(error)) from error
  self.trace.append(dict(action='native ability attacker registrations selected',unit=owner,affectedTargets=list(self.attack_registrations.affected_targets[owner]),enemyTargets=list(targets.enemy.affected)))
  runtime=self
  class EvasionRng:
   def __init__(self,target,kind):self.target=target;self.kind=kind
   def next_int(self,bound):
    roll=tape.integer(id,self.target,'evasionRoll',bound)
    runtime.trace[-1]=dict(runtime.trace[-1],applyType=self.kind)
    return roll
  def check(target,kind):
   unit=self.units[target]
   return evasion.evasion_decision(self.units[owner],unit,kind,EvasionRng(target,kind),allied=target in config['allies'][owner],bypass_category=config['bypassCategory'] in unit.categories,alive=unit.health>0,stunned=reactions.stunned(unit),fled=unit.fled,constants=config['constants'])
  def emit(kind,recipient,associate,tags):self._emit(kind,recipient,associated=associate,event_tags=tags,selected=selected)
  cache=evasion.evasion_prepass(owner,targets.evasion_result,[kind for _,kind in modules],check=check,allow_chance_mechanics=self.native_allow_chance_mechanics,emit=emit,ability_tags=[r['tag'] for r in self.data['ability'][id].get('descriptiveTag',[])])
  tape.targets=targets;tape.evasion_cache=cache
  self.trace.append(dict(action='native ability targeting and evasion replayed',ability=id,owner=owner,evasionOrder=list(targets.evasion_result.affected),executionCandidates=targets.affected_candidates,evading=deepcopy(cache.evading),fullBattleDrawOrderVerified=False))

 def execute_seeded_character_ability(self,owner,id,tier=-1,selected=None,*,ally_target=_UNSET_SELECTED_ALLY):
  """Replay admitted character ability phases from actual configured pools.

  Start conditions, cooldowns, module selection, targeting, evasion and effect
  draws commit together in an explicitly closed counter window. This does
  not choose a turn/AI target, replay an open counter phase or submit a win.
  """
  self._require_round_finished()
  if self.round_state.turn_owner is not None or self.round_state.selected_owner is not None:raise UnsupportedCombat('Use the native active-turn attack phase')
  rng=self._native_ability_rng(owner)
  if rng is None:raise UnsupportedCombat('Native random state is not configured')
  if self._pending_death_lifecycle():raise UnsupportedCombat('Native death lifecycle continuation is pending')
  shadow=self._copy();tape=SeededAbilityDecisions(shadow._native_ability_rng(owner),shadow.trace);shadow._active_tape=tape;shadow._event_budget=4096
  shadow._execute_move(owner,id,tier,selected,tape,ally_target=ally_target)
  if shadow._pending_death_lifecycle() and not shadow._all_pending_deaths_scheduled():raise UnsupportedCombat('Seeded lethal ability/death lifecycle continuation is not implemented')
  shadow._active_tape=None;self.__dict__.update(shadow.__dict__)
  return self.trace

 def _seeded_triggered_child(self,ref,holder,persistent_effect,selected,context,tape,associate):
  config=self.native_ability_context
  if config is None:raise UnsupportedCombat('Triggered-effect selection/evasion checkpoint requires native character main-controller configuration')
  id=ref['id'];definition=self.data['effect'][id]
  # ApplyToValidTargets13DE5CB/13DE5D2 reads the affected holder's stored
  # EnemyTarget258/AllyTarget260, not the parent move's target or event associate.
  # Known null pointers are valid; an unbound controller remains unknown.
  retained=self.native_selected_targets
  if retained is None:
   if any(target.get('unitSelect',1)==2 or target.get('excludeSelectedTarget') for target in definition.get('target',[])):raise UnsupportedCombat('Triggered selected-target state is not captured')
   selected_enemy=None;selected_ally=_UNKNOWN_SELECTED_ALLY
  else:
   pointers=retained.get(holder.id)
   if type(pointers) is not dict or set(pointers)!={'enemy','ally'}:raise UnsupportedCombat('Actual triggered holder selected-target fields are required')
   for side,identity in pointers.items():
    if identity is not None and (type(identity) is not str or identity not in self.units or (self.units[holder.id].side==self.units[identity].side)!=(side=='ally')):raise UnsupportedCombat('Triggered selected target is outside its actual side')
   selected_enemy=pointers['enemy'];selected_ally=pointers['ally']
  previous=tape.target_checkpoint;was_triggered=getattr(tape,'in_triggered',False)
  selection_seed=tape.selection(id,holder.id,'triggered')
  targets=self._native_qualify(id,holder.id,config['main'],selected_enemy,selection_seed=selection_seed,previous_targets=self._native_previous_targets(context) if any(row.get('unitSelect')==5 for row in definition['target']) else None,selected_ally=selected_ally)
  if 'CONDITIONAL_FILTER' in definition.get('param',[]):targets=[target for target in targets if target==associate]
  tape.target_checkpoint=dict(effect=id,owner=holder.id,targets=targets)
  if isinstance(tape,SeededAbilityDecisions):tape.in_triggered=True
  self.trace.append(dict(action='native triggered module initialized',effect=id,owner=holder.id,creator=persistent_effect.source,moveType=5,abilityEvasionReplayed=False,selectedEnemy=selected_enemy,selectedAlly=selected_ally if selected_ally is not _UNKNOWN_SELECTED_ALLY else None))
  deaths_before=set(self.deaths)
  try:
   self._effect(id,holder.id,selected_enemy,context,ref.get('contextIndex',[]),tape,condition_target=associate,stacking_line=persistent_effect.stacking_line,effect_reference=ref,creator_id=persistent_effect.source)
   if (set(self.deaths)!=deaths_before or any(self.units[unit].health>0 for unit in self.deaths)) and not self._all_pending_deaths_scheduled():raise UnsupportedCombat('Seeded triggered death lifecycle continuation is not implemented')
  finally:
   tape.target_checkpoint=previous
   if isinstance(tape,SeededAbilityDecisions):tape.in_triggered=was_triggered

 def replay_seeded_lifecycle_checkpoint(self,event,recipient=None):
  """Replay one explicit lifecycle boundary, including native triggered draws."""
  self._require_round_finished()
  if event not in (2,3,7,24,25,32,49):raise UnsupportedCombat('Automatic/death lifecycle order is unverified')
  if self.round_state.turn_owner is not None or self.round_state.selected_owner is not None:raise UnsupportedCombat('Use the native active-turn lifecycle')
  if recipient is not None and recipient not in self.units:raise UnsupportedCombat('Unknown lifecycle recipient')
  if self.native_rng is None:raise UnsupportedCombat('Native random state is not configured')
  if self.native_ability_context is None:raise UnsupportedCombat('Native character lifecycle configuration is absent')
  if self._pending_death_lifecycle():raise UnsupportedCombat('Native death lifecycle continuation is pending')
  shadow=self._copy();shadow._active_tape=SeededDecisions(shadow.native_rng,shadow.trace,None);shadow._event_budget=4096
  shadow._emit(event,recipient);shadow._active_tape=None
  self.__dict__.update(shadow.__dict__)
  return self.trace

 def _decision_source(self,decisions,native_rolls,*,module_checkpoint=None):
  if type(native_rolls)!=bool:raise UnsupportedCombat('Native-roll mode must be explicit')
  if not native_rolls:return DecisionTape(decisions)
  if decisions:raise UnsupportedCombat('Native random draws cannot be mixed with supplied outcomes')
  if module_checkpoint is None:raise UnsupportedCombat('Ability selection/evasion random prepass is not implemented')
  if self.native_rng is None:raise UnsupportedCombat('Native random state is not configured')
  return SeededDecisions(self.native_rng,self.trace,module_checkpoint)

 def replay_seeded_effect_checkpoint(self,effect,owner,selected=None,*,qualified_targets,source=None):
  """Resume one effect at its native ApplyToValidTargets random checkpoint.

  Caller must provide the captured internal random state AFTER ability module
  selection/evasion and the actual qualified target list (including exclusions
  from native evasion/immunity). Up to16 targets with known native priorities
  are supported. Triggered children additionally require character context.
  This is an offline component, not a complete seeded ability.
  """
  self._require_round_finished()
  if self.round_state.turn_owner is not None or self.round_state.selected_owner is not None:raise UnsupportedCombat('Active native turn random checkpoint is not supported')
  if owner not in self.units or selected is not None and selected not in self.units:raise UnsupportedCombat('Unknown effect checkpoint unit')
  if source is not None and source not in self.units:raise UnsupportedCombat('Unknown native effect source')
  if source is not None and source!=owner:raise UnsupportedCombat('Native source/stat override flags are not implemented')
  if not isinstance(qualified_targets,(list,tuple)) or len(qualified_targets)>16 or len(qualified_targets)!=len(set(qualified_targets)) or any(type(t)!=str or t not in self.units for t in qualified_targets):raise UnsupportedCombat('An explicit native qualification checkpoint of at most16 targets is required')
  validate_effect(self.data['effect'],effect)
  shadow=self._copy();shadow._event_budget=4096
  checkpoint=dict(effect=effect,owner=owner,targets=list(qualified_targets))
  tape=shadow._decision_source((),True,module_checkpoint=checkpoint);shadow._active_tape=tape
  context=[];shadow._effect(effect,owner,selected,context,[],tape,source_id=source)
  shadow._active_tape=None
  shadow.trace.append(dict(action='native seeded effect checkpoint',effect=effect,componentOnly=True,fullBattleDrawOrderVerified=False))
  self.__dict__.update(shadow.__dict__)
  return context

 def configure_native_resistance(self,constants,*,allow_chance_mechanics,allies_by_unit):
  """Configure captured constants and actual module ally/reinforcement lists.

  A recorded/test resistanceRoll is still required when no native bypass
  applies. This does not infer full battle random-stream consumption order.
  """
  keys={'base_chance','level_min','level_max','per_level'}
  if type(allow_chance_mechanics)!=bool:raise UnsupportedCombat('Native chance-mechanics setting is required')
  if not isinstance(constants,dict) or set(constants)!=keys:raise UnsupportedCombat('Complete native resistance constants are required')
  if not isinstance(allies_by_unit,dict) or set(allies_by_unit)!=set(self.units):raise UnsupportedCombat('Actual native ally lists are required for every unit')
  allies={}
  for unit,rows in allies_by_unit.items():
   if not isinstance(rows,(list,tuple)) or any(type(id)!=str or id not in self.units for id in rows) or len(set(rows))!=len(rows):raise UnsupportedCombat('Invalid native ally membership')
   allies[unit]=list(rows)
  try:
   clean={key:f32(value) for key,value in constants.items()}
   if clean['level_min']>clean['level_max']:raise ValueError('Reversed native level bounds')
  except (ValueError,TypeError,OverflowError) as error:raise UnsupportedCombat('Invalid native resistance constants') from error
  self.native_resistance_config=dict(constants=clean,allies=allies)
  self.native_allow_chance_mechanics=allow_chance_mechanics

 def replay_turn_evaluation(self,*,views,module,time_ran_out,portrait_animating,encounter_over,is_pvp,prevent_before_move,check_queues,shutdown=False,decisions=()):
  """Atomically replay the native evaluator with explicit observations."""
  shadow=self._copy();shadow._active_tape=DecisionTape(decisions);shadow._event_budget=4096
  changed=shadow._evaluate_turn_conditions(views=views,module=module,time_ran_out=time_ran_out,portrait_animating=portrait_animating,encounter_over=encounter_over,is_pvp=is_pvp,prevent_before_move=prevent_before_move,check_queues=check_queues,shutdown=shutdown)
  if not changed:return self.trace
  shadow._active_tape=None;self.__dict__.update(shadow.__dict__);return self.trace

 def _evaluate_turn_conditions(self,*,views,module,time_ran_out,portrait_animating,encounter_over,is_pvp,prevent_before_move,check_queues,shutdown=False):
  """Apply EvaluateTurnConditions inside an existing runtime transaction.

  View observations and native settings are explicit. Conditional END_OF_TURN,
  cooldown mutations and state requests commit atomically. Requested immediate
  encounter-end handlers remain pending, not executed/submitted as a win.
  """
  if self.turn_machine is None:raise UnsupportedCombat('Native turn machine is not configured')
  shadow=self;machine=self.turn_machine
  if machine.immediate_state is not None:raise UnsupportedCombat('Native immediate state handler is pending')
  if machine.has_quit:raise UnsupportedCombat('Native quit-state filtering is not implemented')
  if shadow.outcome:raise UnsupportedCombat('Native scripted status override adapter is not implemented')
  if shadow.native_targeting is None:raise UnsupportedCombat('Native main-squad configuration is incomplete')
  if machine.current_unit is not None and machine.current_unit not in shadow.units:raise UnsupportedCombat('Native current unit is unknown')
  try:
   player=[shadow.units[id] for id in shadow.native_targeting.members['player']]
   opponent=[shadow.units[id] for id in shadow.native_targeting.members['opponent']]
   if not lifecycle.encounter_may_proceed(player,opponent,views,shutdown=shutdown,current_status=machine.status,current_unit=machine.current_unit,portrait_animating=portrait_animating):return False
   was_terminal=lifecycle.status(machine.status) in (2,3,4)
   checkpoint=shadow._encounter_checkpoint_impl(current_status=machine.status,module=module,time_ran_out=time_ran_out)
   machine.status=checkpoint['status'];override=lifecycle.status(machine.override)
   terminal=machine.status not in (0,1) or override not in (0,1)
   if terminal:
    if not was_terminal and (machine.status in (2,3,4) or override in (2,3,4)):
     if type(machine.core_status)!=int or machine.core_status not in (0,1,2,3):raise lifecycle.UnsupportedLifecycle('Native core battle status is absent')
     if machine.core_status==0 and not lifecycle.boolean(encounter_over,'encounter-over flag'):
      if not lifecycle.boolean(is_pvp,'PvP flag'):shadow._process_turn_cooldowns(machine.current_unit)
      machine.immediate_state=42
      shadow.trace.append(dict(action='native immediate state requested',state=42,handlerExecuted=False))
    machine.last_unit=None;machine.unit_timer=0.0
   elif not lifecycle.boolean(prevent_before_move,'prevent-before-move setting') or shadow.round_state.move_started:
    # The native optional diagnostic pass only logs stalled units. Its later
    # decision pass examines ALL registered units, not merely the main lists.
    rows=[replace(shadow.action_states[u.id],health=u.health,stunned=reactions.stunned(u),fled=u.fled) for u in shadow.units.values()]
    if not turns.pending_actions(rows,check_queues=check_queues):
     state=shadow.round_state
     if state.counter_pending:machine.next_state=35
     elif not state.end_reached:
      owner=machine.current_unit;u=shadow.units[owner]
      if lifecycle.boolean(u.remove_on_turn_end,'remove-on-turn-end flag'):
       owner=u.transformed_unit
       if owner not in shadow.units:raise lifecycle.UnsupportedLifecycle('Native transformed-unit controller is absent')
      before=deepcopy(shadow.deaths)
      shadow._emit(32,owner)
      if shadow.deaths!=before or shadow.outcome or any(id in shadow.deaths and u.health>0 for id,u in shadow.units.items()):raise UnsupportedCombat('End-of-turn death/revive/status callbacks need the complete native scheduler')
      state.end_reached=True;machine.next_state=38
      shadow.trace.append(dict(action='native end-of-turn evaluation',unit=owner,nextState=38,cooldownsProcessed=False))
     else:shadow.trace.append(dict(action='native end-of-turn already reached'))
   shadow.trace.append(dict(action='native turn conditions evaluated',status=machine.status,override=int(override),nextState=machine.next_state,immediateState=machine.immediate_state,fullCombatReady=False))
  except (lifecycle.UnsupportedLifecycle,turns.UnsupportedTurn) as error:raise UnsupportedCombat(str(error)) from error
  return True

 def encounter_checkpoint(self,*,current_status,module_status=None,time_ran_out=None,module=None,views=None,shutdown=False,current_unit=None,portrait_animating=None):
  """Native status/readiness checkpoint with atomic Coliseum score refresh.

  A terminal result here does not run death/turn/stage callbacks, mark an
  account win, or remove the lethal attack-phase guard. View readiness is
  available only when observed FSM states are supplied explicitly.
  """
  inputs=dict(current_status=current_status,module_status=module_status,time_ran_out=time_ran_out,module=module,views=views,shutdown=shutdown,current_unit=current_unit,portrait_animating=portrait_animating)
  if module!='coliseum':return self._encounter_checkpoint_impl(**inputs)
  if self._active_tape is not None:raise UnsupportedCombat('Use the current native transaction for a Coliseum encounter checkpoint')
  shadow=self._copy();result=shadow._encounter_checkpoint_impl(**inputs)
  self.__dict__.update(shadow.__dict__)
  return result

 def _encounter_checkpoint_impl(self,*,current_status,module_status=None,time_ran_out=None,module=None,views=None,shutdown=False,current_unit=None,portrait_animating=None):
  """Inside an existing transaction; preserve active tape/machine aliases."""
  if self.native_targeting is None:raise UnsupportedCombat('Native main-squad configuration is incomplete')
  try:
   members={side:[self.units[id] for id in self.native_targeting.members[side]] for side in ('player','opponent')}
   current=lifecycle.status(current_status)
   if current==lifecycle.EncounterStatus.IN_PROGRESS:
    if module=='coliseum':
     if module_status is not None:raise lifecycle.UnsupportedLifecycle('Ambiguous module status inputs')
     if getattr(self,'native_input_connected',False) is not True or type(getattr(self,'native_input_battle_type',None)) is not int or self.native_input_battle_type!=11:raise UnsupportedCombat('Actual connected Coliseum constructor inputs are required')
     encounter=getattr(self,'native_current_encounter_id',getattr(self,'native_battle_data_encounter_id',None))
     coliseum_configuration.validate_bound(getattr(self,'native_coliseum_configuration',None),self.data.get('version'),11,getattr(self,'native_input_mission',None),encounter)
     initialized=self.native_coliseum_points
     if not isinstance(initialized,coliseum_encounter.InitializedPoints) or initialized.score is not self.native_coliseum_score or initialized.squad_blackboards is not self.native_squad_blackboards or initialized.encounter_id!=encounter:raise UnsupportedCombat('Actual initialized Coliseum score/controller binding is unavailable')
     module_status=coliseum_encounter.calculate_status(current,self.native_coliseum_score,members['opponent'],time_ran_out=time_ran_out,initialization=initialized)
    elif module in ('pve','conquest'):
     if getattr(self,'native_input_connected',False) is True and getattr(self,'native_input_battle_type',None)==11:raise UnsupportedCombat('Connected Coliseum input requires its actual encounter-status module')
     if module_status is not None:raise lifecycle.UnsupportedLifecycle('Ambiguous module status inputs')
     module_status=lifecycle.pve_timeout_status(current,members['opponent'],time_ran_out=time_ran_out)
    elif module is not None:raise lifecycle.UnsupportedLifecycle('Native battle-type status module is not implemented')
   result=lifecycle.update_status(current,module_status,members['player'],members['opponent'])
   ready=None
   if views is not None:
    if current_unit is not None and current_unit not in self.units:raise lifecycle.UnsupportedLifecycle('Native current unit is unknown')
    ready=lifecycle.encounter_may_proceed(members['player'],members['opponent'],views,shutdown=shutdown,current_status=result,current_unit=current_unit,portrait_animating=portrait_animating)
   return dict(status=int(result),name=result.name,mayProceed=ready,fullCombatReady=False,stageAdvanced=False)
  except (lifecycle.UnsupportedLifecycle,coliseum_configuration.UnsupportedConfiguration,coliseum_encounter.UnsupportedEncounter) as error:raise UnsupportedCombat(str(error)) from error

 def replay_native_attack_phase(self,owner,id,tier=-1,selected=None,decisions=(),*,end_turn=False,end_round=False):
  """Derive counter pools/order; optionally replay END_OF_TURN/cooldowns.

  end_turn requires native fixed-one-action metadata and the supported idle,
  in-progress phase. Start-turn, EndRound, death and stages remain separate.
  Draws/actions stay explicit; this is never a complete encounter claim.
  """
  if self.native_targeting is None:raise UnsupportedCombat('Native targeting configuration is incomplete')
  try:order=self.native_targeting.enemy_order(self.units,owner)
  except targeting.UnsupportedTargeting as error:raise UnsupportedCombat(str(error)) from error
  frame=reactions.CounterFrame(owner,{},order,targeting=self.native_targeting)
  return self._replay_phase(owner,id,tier,selected,decisions,frame,end_turn=end_turn,end_round=end_round)

 def execute_seeded_native_opponent_move(self,owner,*,current_enemy_target,evaluation,primary=None,specials=None,tree=None,evaluate_rule=None,other_module=None,weight_set=None,weight_queries=None,provider_constants=None,availability_queries=None):
  """Select and execute one opponent opening transactionally at its real checkpoint.

  The current target is an explicit controller checkpoint, never a guessed
  initial target. Actual context capture/order, ready state, source RNG streams,
  targeting callbacks and native opening/finish configuration remain required.
  Later counter/death/FSM stages remain pending, with no account submission.
  """
  from journey_npc_adapter import select_runtime_move
  from journey_npc_moves import UnsupportedNpcMove
  from journey_target_selection import TargetHooks,UnsupportedTargetSelection
  self._require_round_finished()
  if owner not in self.units or self.units[owner].side!='opponent':raise UnsupportedCombat('Actual opponent move owner is required')
  if self.turn_machine is None or self.turn_machine.current_unit!=owner or self.round_state.turn_owner!=owner or not self.round_state.move_started:raise UnsupportedCombat('Actual native opponent opening checkpoint is required')
  if current_enemy_target is not None and (current_enemy_target not in self.units or self.units[current_enemy_target].side!='player'):raise UnsupportedCombat('Actual current opponent enemy target is required')
  if hasattr(self,'native_opening_targets') and (owner not in self.native_opening_targets or self.native_opening_targets[owner]!=current_enemy_target):raise UnsupportedCombat('Actual opening target checkpoint disagrees with current capture')
  shadow=self._copy();current=[shadow.units[current_enemy_target] if current_enemy_target is not None else None]
  def set_target(unit):
   if unit is not None and shadow.units.get(unit.id) is not unit:raise UnsupportedCombat('Target choice substituted another controller')
   current[0]=unit
   if hasattr(shadow,'native_opening_targets'):shadow.native_opening_targets[owner]=None if unit is None else unit.id
  hooks=TargetHooks(lambda unit,stat:unit.stat(stat),lambda:current[0],set_target)
  mode=getattr(shadow,'native_input_battle_type',None)
  if mode is None:
   if getattr(shadow,'native_input_connected',False):raise UnsupportedCombat('Connected native opponent battle type is absent')
   mode=1 # Preserve the pre-constructor ordinary PvE component envelope.
  try:move,trace=select_runtime_move(shadow,owner,primary=primary,specials=specials,battle_type=mode,target_hooks=hooks,tree=tree,evaluate_rule=evaluate_rule,other_module=other_module,weight_set=weight_set,weight_queries=weight_queries,provider_constants=provider_constants,availability_queries=availability_queries)
  except (UnsupportedNpcMove,UnsupportedTargetSelection) as error:raise UnsupportedCombat(str(error)) from error
  ability=move['ability'].definition_id;target=move['enemy'];ally=move['ally']
  if ally is not None and (shadow.units.get(ally.id) is not ally or ally.side!=shadow.units[owner].side):raise UnsupportedCombat('Selected ally is not an actual allied runtime controller')
  if target is not None and shadow.units.get(target.id) is not target:raise UnsupportedCombat('Selected enemy is not an actual runtime controller')
  targets=dict(getattr(shadow,'native_last_opponent_targets',{}));targets[owner]=None if current[0] is None else current[0].id;shadow.native_last_opponent_targets=targets
  shadow.trace.append(dict(action='native opponent move selected',unit=owner,ability=ability,moveType=move['move_type'],specialIndex=move['special_index'],enemy=None if target is None else target.id,ally=None if ally is None else ally.id,selectionTrace=list(trace)))
  shadow.execute_seeded_native_opening_move(owner,ability,shadow.units[owner].abilities[ability]['tier'],None if target is None else target.id,evaluation=evaluation,ally_target=None if ally is None else ally.id)
  self.__dict__.update(shadow.__dict__);return self.trace

 def execute_seeded_native_opening_move(self,owner,id,tier=-1,selected=None,*,evaluation,ally_target=_UNSET_SELECTED_ALLY):
  """Execute one real opening graph and its onFinish/evaluator boundary.

  Unlike combined component replay, this preserves queued counters and timed
  deaths for their genuine later FSM states. It does not invent a terminal
  status, finish a death early or submit an account result.
  """
  self._require_round_finished();machine=self.turn_machine
  if machine is None or machine.current_unit!=owner or machine.immediate_state is not None or machine.has_quit:raise UnsupportedCombat('Actual in-progress native current actor is required')
  if machine.status!=1 or self.round_state.turn_owner!=owner or not self.round_state.move_started:raise UnsupportedCombat('Native StartPlayerUnitMove must precede opening execution')
  if self.native_targeting is None or self.native_ability_context is None or self.native_rng is None or self.native_move_callbacks is None:raise UnsupportedCombat('Native opening move configuration is incomplete')
  if self._pending_death_lifecycle():raise UnsupportedCombat('Previous native death work is still pending')
  frame=self._counter_frame
  if frame is not None and (frame.actor!=owner or not frame.window or frame.targeting is not self.native_targeting or frame.order!=self.native_targeting.enemy_order(self.units,owner)):raise UnsupportedCombat('Previous native attack/counter frame does not match the current opening')
  if not self.action_states[owner].awaiting_opening:raise UnsupportedCombat('Native opening move was already consumed')
  if selected is not None and (selected not in self.units or self.units[selected].health<=0 or self.units[selected].fled):raise UnsupportedCombat('Native invalid-target move continuation is not implemented')
  shadow=self._copy();shadow._event_budget=4096
  shadow._active_tape=SeededAbilityDecisions(shadow._native_ability_rng(owner),shadow.trace)
  if shadow._counter_frame is None:shadow._counter_frame=reactions.CounterFrame(owner,{},shadow.native_targeting.enemy_order(shadow.units,owner),targeting=shadow.native_targeting)
  shadow.native_ability_context['counterWindowOpen']=True
  shadow.action_states[owner]=replace(shadow.action_states[owner],awaiting_opening=False)
  actual_ally=shadow._selected_ally(owner,ally_target)
  if actual_ally is _UNKNOWN_SELECTED_ALLY and getattr(shadow,'native_recording',None) is not None:raise UnsupportedCombat('Native opening record requires actual nullable selected ally')
  # PerformOpeningMove1C48154 logs before PerformMove and its start events.
  native_records.invoke(shadow,'BattleOpeningMoveRecordDO',current_unit_id=native_records.unit_id(shadow,owner),
   turn_owner=0 if shadow.units[owner].side=='player' else 1,
   selected_enemy_id=None if selected is None else native_records.unit_id(shadow,selected),
   selected_ally_id=None if actual_ally in (_UNKNOWN_SELECTED_ALLY,None) else native_records.unit_id(shadow,actual_ally),
   ability_id=id)
  shadow._execute_move(owner,id,tier,selected,shadow._active_tape,finish_evaluate=lambda:shadow._move_evaluation(evaluation),ally_target=ally_target)
  if shadow._pending_death_lifecycle() and not shadow._all_pending_deaths_scheduled():raise UnsupportedCombat('Native opening death callbacks were not scheduled')
  shadow._active_tape=None
  shadow.trace.append(dict(action='native opening move completed',unit=owner,ability=id,nextState=shadow.turn_machine.next_state,deathWorkPending=shadow._pending_death_lifecycle(),wholeBattleComplete=False))
  self.__dict__.update(shadow.__dict__);return self.trace

 def continue_seeded_native_counter_phase(self,*,evaluation):
  """Execute actual pending State35 after normal-move/death readiness.

  Each counter uses its original basic graph and onFinish callback. The
  counter window closes before resetting action state, so counters cannot
  recursively queue more counters. Native per-owner queue copies clear only
  after that owner's enumeration, and timed deaths stay pending.
  """
  self._require_round_finished();machine=self.turn_machine;frame=self._counter_frame
  if machine is None or lifecycle.pending_state(machine)!=35 or machine.immediate_state is not None or machine.has_quit:raise UnsupportedCombat('Native counter State35 is not pending')
  if frame is None or not frame.window or frame.actor!=machine.current_unit or not self.round_state.counter_pending:raise UnsupportedCombat('Native normal attack/counter frame is absent')
  if self._pending_death_lifecycle():raise UnsupportedCombat('Complete native death waits before entering counter State35')
  shadow=self._copy();frame=shadow._counter_frame;shadow._event_budget=4096
  lifecycle.consume_state(shadow.turn_machine);frame.window=False;shadow.round_state.counter_pending=False
  shadow.native_ability_context['counterWindowOpen']=False
  shadow._prepare_counter_actions(frame);shadow._active_tape=None
  for defender in frame.order:
   for target in tuple(frame.queued.get(defender,())):
    unit=shadow.units[defender]
    if not unit.alive or unit.health<=0 or unit.fled or reactions.stunned(unit):
     shadow.trace.append(dict(action='counter skipped',unit=defender,target=target));continue
    if shadow.units[target].health<=0 or shadow.units[target].fled:raise UnsupportedCombat('Native invalid counter-target completion is not implemented')
    basic=[(ability,row) for ability,row in unit.abilities.items() if row['kind']=='basic']
    if len(basic)!=1:raise UnsupportedCombat('Counter basic ability is missing or ambiguous')
    ability,row=basic[0]
    if shadow.data['ability'][ability].get('allyTargetingRuleId'):raise UnsupportedCombat('Counter ally-target state is not implemented')
    if shadow.move_statistics is not None:shadow.move_statistics.admitted_bonus_move(shadow._statistics_unit(defender),current_health=unit.health,paralyzed=reactions.stunned(unit),fled=unit.fled)
    shadow._active_tape=SeededAbilityDecisions(shadow._native_ability_rng(defender),shadow.trace)
    shadow.trace.append(dict(action='counter executed',unit=defender,target=target,ability=ability))
    shadow._execute_move(defender,ability,row['tier'],target,shadow._active_tape,finish_evaluate=lambda:shadow._move_evaluation(evaluation))
   frame.queued.pop(defender,None)
  if shadow._pending_death_lifecycle() and not shadow._all_pending_deaths_scheduled():raise UnsupportedCombat('Native counter death callbacks were not scheduled')
  if shadow.turn_machine.immediate_state is None:shadow._move_evaluation(evaluation)
  shadow._counter_frame=None;shadow._active_tape=None
  shadow.trace.append(dict(action='native counter State35 completed',unit=frame.actor,nextState=shadow.turn_machine.next_state,deathWorkPending=shadow._pending_death_lifecycle(),wholeBattleComplete=False))
  self.__dict__.update(shadow.__dict__);return self.trace

 def execute_seeded_native_attack_phase(self,owner,id,tier=-1,selected=None,*,end_turn=False,end_round=False):
  """Connect native selection/evasion/effect draws to the real counter phase.

  Move/target choices remain explicit. Deferred lethal continuations, bonus
  move queues and whole-battle readiness are not inferred by this phase.
  """
  if self.native_targeting is None or self.native_ability_context is None or self.native_rng is None:raise UnsupportedCombat('Native seeded attack configuration is incomplete')
  if self._pending_death_lifecycle():raise UnsupportedCombat('Native death callbacks must finish before another attack phase')
  try:order=self.native_targeting.enemy_order(self.units,owner)
  except targeting.UnsupportedTargeting as error:raise UnsupportedCombat(str(error)) from error
  frame=reactions.CounterFrame(owner,{},order,targeting=self.native_targeting)
  return self._replay_phase(owner,id,tier,selected,(),frame,end_turn=end_turn,end_round=end_round,native_rolls=True)

 def _replay_phase(self,owner,id,tier,selected,decisions,frame,*,end_turn=False,end_round=False,native_rolls=False):
  self._require_round_finished()
  if self.round_state.selected_owner is not None and self.round_state.turn_owner is None:raise UnsupportedCombat('Begin the selected native unit turn before its attack phase')
  if self.round_state.turn_owner is not None and self.round_state.turn_owner!=owner:raise UnsupportedCombat('Attack phase does not belong to the active native turn owner')
  if self.round_state.turn_owner is not None and not turns.single_action(self.units[owner].action_count_min,self.units[owner].action_count_max):raise UnsupportedCombat('Native multi-action/zero-action opening execution is not implemented')
  if type(end_turn)!=bool or type(end_round)!=bool:raise UnsupportedCombat('Turn/round replay options must be boolean')
  if end_round and not end_turn:raise UnsupportedCombat('Round completion requires the native turn tail')
  if end_turn and not turns.single_action(self.units[owner].action_count_min,self.units[owner].action_count_max):raise UnsupportedCombat('Native single-action turn budget is not established')
  if end_turn and any(row.move_state==1 or row.queued for row in self.action_states.values()):raise UnsupportedCombat('Outstanding native moves/queues prevent turn-tail replay')
  if native_rolls and (decisions or self.native_rng is None):raise UnsupportedCombat('Native phase draws require configured RNG without supplied outcomes')
  shadow=self._copy();tape=SeededAbilityDecisions(shadow._native_ability_rng(owner),shadow.trace) if native_rolls else DecisionTape(decisions);shadow._active_tape=tape;shadow._event_budget=4096
  shadow._counter_frame=frame
  shadow.round_state.counter_pending=True;shadow.round_state.end_reached=False
  if end_turn and shadow.round_state.turn_owner is None:shadow.action_states[owner]=replace(shadow.action_states[owner],actions=0,maximum=1,move_state=0,queued=0)
  if shadow.round_state.turn_owner is not None:
   action=shadow.action_states[owner]
   if not action.awaiting_opening:raise UnsupportedCombat('Native opening move has already been replayed')
   # Both TriggerTurnStarted's nonmanual branch and confirmed manual choices
   # reset the current actor's fill/overflow before StartPlayerUnitMove.
   shadow.units[owner].speed_fill=0.0;shadow.units[owner].speed_overflow=0.0
   # PerformOpeningMove1C47F36 clears this flag before its normal move.
   shadow.action_states[owner]=replace(action,awaiting_opening=False)
  shadow.round_state.move_started=True # StartPlayerUnitMove19B1C1E.
  def guard_boundary():
   if shadow.outcome or shadow._pending_death_lifecycle():raise UnsupportedCombat('Attack-phase death/resolution ordering is not implemented')
  try:
   shadow._execute_move(owner,id,tier,selected,tape);guard_boundary()
   # FSM19B1FEA closes the window before resetting action counters and
   # iterating CurrentUnit.EnemyUnits. Bonus basics cannot chain counters.
   shadow._counter_frame.window=False;shadow.trace.append(dict(action='counter phase started'))
   shadow.round_state.counter_pending=False
   shadow._prepare_counter_actions(frame)
   for defender in shadow._counter_frame.order:
    for target in list(shadow._counter_frame.queued.get(defender,[])):
     unit=shadow.units[defender]
     if not unit.alive or unit.fled or reactions.stunned(unit):
      shadow.trace.append(dict(action='counter skipped',unit=defender,target=target));continue
     basic=[(key,row) for key,row in unit.abilities.items() if row['kind']=='basic']
     if len(basic)!=1:raise UnsupportedCombat('Counter basic ability is missing or ambiguous')
     ability,row=basic[0]
     if shadow.data['ability'][ability].get('allyTargetingRuleId'):raise UnsupportedCombat('Counter ally-target state is not implemented')
     shadow.trace.append(dict(action='counter executed',unit=defender,target=target,ability=ability))
     if shadow.move_statistics is not None:shadow.move_statistics.admitted_bonus_move(shadow._statistics_unit(defender),current_health=unit.health,paralyzed=reactions.stunned(unit),fled=unit.fled)
     shadow._execute_move(defender,ability,row['tier'],target,tape);guard_boundary()
   if end_turn:shadow._turn_tail(owner)
   if end_round:shadow._round_end(owner)
   shadow._counter_frame=None;shadow._active_tape=None
  except targeting.UnsupportedTargeting as error:raise UnsupportedCombat(str(error)) from error
  except turns.UnsupportedTurn as error:raise UnsupportedCombat(str(error)) from error
  except (IndexError,KeyError) as error:raise UnsupportedCombat('Unresolved native counter-phase input') from error
  self.__dict__.update(shadow.__dict__);return self.trace

 def initialize_passives(self,decisions=()):
  """Offline opening unique graphs, atomically; unknown graphs block the set.

  Native battle-start/encounter events and leader order are separate. This
  method never marks an encounter ready or infers that a skipped unique is safe.
  """
  self._require_round_finished()
  pending=[]
  for u in self.units.values():
   for id,row in u.abilities.items():
    if row['kind']!='unique' or (u.id,id) in self.opening_applied:continue
    pending.append((u.id,ability_plan(id,row['tier'],self.data,passive=True,defer_triggered_effects=self.defer_triggered_effects)))
  shadow=self._copy();shadow._active_tape=DecisionTape(decisions);shadow._event_budget=4096
  for owner,plan in pending:
   context=[]
   for ref in plan['references']:shadow._effect(ref['id'],owner,None,context,ref.get('contextIndex',[]),shadow._active_tape)
   shadow.opening_applied.add((owner,plan['id']));shadow.trace.append(dict(action='opening unique applied',owner=owner,ability=plan['id']))
  shadow._active_tape=None;self.__dict__.update(shadow.__dict__)
  return self.trace

 def initialize_seeded_passives(self,owner_order):
  """Apply admitted opening uniques using explicit native controller order.

  This is an offline opening component, not a battle-ready transition. Owner
  order must come from the native ApplyUniqueAbilities caller; no unit/dict
  enumeration is silently promoted to game order. Each owner's random ability
  callbacks use that side's dedicated stream and all state commits atomically.
  """
  self._require_round_finished()
  if self.native_random_streams is None:raise UnsupportedCombat('Fresh native battle RNG streams are required for opening uniques')
  pending=[]
  for unit in self.units.values():
   for id,row in unit.abilities.items():
    if row['kind']=='unique' and (unit.id,id) not in self.opening_applied:
     pending.append((unit.id,id,row['tier']))
  owners=list(dict.fromkeys(owner for owner,_,_ in pending))
  if type(owner_order) not in (tuple,list) or len(owner_order)!=len(set(owner_order)) or set(owner_order)!=set(owners):
   raise UnsupportedCombat('Verified native unique-ability owner order is required')
  plans=[]
  for owner in owner_order:
   for candidate,id,tier in pending:
    if candidate==owner:
     plans.append((owner,ability_plan(id,tier,self.data,passive=True,defer_triggered_effects=True)))
  shadow=self._copy();shadow.defer_triggered_effects=True;shadow._event_budget=4096
  for owner,plan in plans:
   tape=SeededAbilityDecisions(shadow._native_ability_rng(owner),shadow.trace);shadow._active_tape=tape
   shadow._prepare_native_ability(owner,plan['id'],plan,None,tape)
   ability_tags=[row['tag'] for row in shadow.data['ability'][plan['id']].get('descriptiveTag',[])]
   shadow._apply_ability_graph(owner,plan['id'],plan,None,tape,ability_tags)
   shadow.opening_applied.add((owner,plan['id']))
   shadow.trace.append(dict(action='seeded native opening unique applied',owner=owner,ability=plan['id'],ownerOrder=list(owner_order),encounterReady=False))
  shadow._active_tape=None
  self.__dict__.update(shadow.__dict__)
  return self.trace

 def dispatch_lifecycle(self,event,recipient=None,decisions=(),*,native_rolls=False):
  self._require_round_finished()
  if event==25 and (self.round_state.turn_owner is not None or self.round_state.selected_owner is not None):raise UnsupportedCombat('Use native begin_turn for the selected/active unit start conditions')
  if event not in (2,3,7,24,25,32,49):raise UnsupportedCombat('Automatic/death lifecycle order is unverified')
  if recipient is not None and recipient not in self.units:raise UnsupportedCombat('Unknown lifecycle recipient')
  shadow=self._copy();shadow._active_tape=shadow._decision_source(decisions,native_rolls);shadow._event_budget=4096
  shadow._emit(event,recipient);shadow._active_tape=None;self.__dict__.update(shadow.__dict__)

def from_native_inputs(state,initial,data=None,encounter_index=0,*,player_targeting_tactic=None):
 """Connect decoded BattleStart/stat previews to offline replay, without entry.

 No opening passive is silently executed. Its presence is recorded as a blocker
 and full_encounter_ready stays false. Native cooldown resume records, scaled
 pools and unknown active tiers fail rather than resetting their state.
 """
 import journey_stats
 import journey_ability_unlocks as ability_unlocks
 import journey_ability_grants as ability_grants
 from journey_state import signed64
 from journey_target_rules import force_alignment_from_protocol
 from protocol import decode,first,text
 data=data or catalogue();preview=journey_stats.resolve(state,initial)
 if not preview['playerStatsReady'] or not preview['enemyPoolsReady']:raise UnsupportedCombat('Native starting stat/pool derivation is incomplete')
 if type(encounter_index)!=int or encounter_index!=state.get('encounterIndex',0):raise UnsupportedCombat('Encounter resume/transition is not verified')
 if not 0<=encounter_index<len(state['encounters']):raise UnsupportedCombat('Encounter index is unavailable')
 definition_map={**data.get('unit',{}),**{d['id']:d for d in state['definitions']}}
 owned={text(decode(raw),1):decode(raw) for raw in decode(first(initial,5,b'')).get(1,[])}
 encounter=state['encounters'][encounter_index];enemy_rows=[r for r in preview['enemies'] if r['encounter']==encounter['id']]
 cells=[('player',cell,row) for cell,row in zip(state['playerCells'],preview['players'])]+[('opponent',cell,row) for cell,row in zip(encounter['cells'],enemy_rows)]
 if len(cells)!=len(state['playerCells'])+len(encounter['cells']):raise UnsupportedCombat('Ambiguous encounter cell/stat correspondence')
 units=[];unit_do_stats={};input_units={};context_orders={};unscathed={};blockers=['Native opening effects, reactions, RNG draw order and automatic turns/stages remain incomplete']
 try:empty_grants=ability_grants.empty_ordinary_collector(state,definition_map,data)
 except ability_grants.UnsupportedAbilityGrants as error:
  empty_grants=False;blockers.append('Native grant collector unavailable: '+str(error))
 if not empty_grants:blockers.append('Nonempty/unknown native grant membership requires actual AbilityDO object provenance')
 if state.get('grantedAbilities'):blockers.append('Mission additional ability construction remains unimplemented')
 for side,cell,row in cells:
  computed=row['computed'];pools=row['initialState'];definition=definition_map.get(cell['definition'])
  if not definition or len(computed.get('nativeStats',{}))!=62:raise UnsupportedCombat('Full native definition/stat queries are absent')
  resumes=[r['state'] for r in encounter.get('unitStates',[]) if r['id']==cell['id']]
  resume=resumes[0] if resumes else cell.get('state')
  if resume and (resume.get('hasAbilityState') or resume.get('fled') or pools.get('turnPercent')):raise UnsupportedCombat('Resumed cooldown/flee/overflow state is not implemented')
  raw=owned.get(cell['id']);skill_rows=cell.get('skills') or [dict(id=text(decode(r),1),tier=signed64(first(decode(r),2))) for r in (raw or {}).get(16,[])]
  skill_tiers={s['id']:s['tier'] for s in skill_rows}
  if len(skill_tiers)!=len(skill_rows):raise UnsupportedCombat('Duplicate native UnitDO skill IDs')
  unknown=[s['id'] for s in skill_rows if s['id'] not in data['skill']]
  if unknown:raise UnsupportedCombat('Unmapped native skills: '+', '.join(unknown))
  if 'skillReferences' not in definition:raise UnsupportedCombat('Native UnitDefinition skill mapping was not retained')
  mapped_skills={}
  for skill_ref in definition['skillReferences']:
   skill=data['skill'].get(skill_ref['id'])
   if not skill:raise UnsupportedCombat('Native mapped skill definition is absent: '+skill_ref['id'])
   mapped_skills.setdefault(skill['abilityReference'],skill_ref['id'])
  # UnitDO.IsAbilityUnlocked1075730 uses current gear/relic and DEFINITION
  # rarity, plus the mapped UnitDO skill (missing=-1). Constructed contexts
  # later default their own SkillTier to0, independently of this unlock gate.
  current_gear=first(raw,19,1) if raw is not None else cell.get('gear') or 1
  relic_proto=first(decode(first(raw,22,b'')),1,1) if raw is not None else (cell.get('statControls') or {}).get('relicTier')
  if type(current_gear)!=int or not 1<=current_gear<=20:raise UnsupportedCombat('Native current gear tier is unavailable')
  if relic_proto is not None and (type(relic_proto)!=int or not 1<=relic_proto<=52):raise UnsupportedCombat('Native current relic tier is unavailable')
  purchased=tuple(value.decode('utf8') for value in (raw or {}).get(23,[]))
  try:
   unlock_state=ability_unlocks.UnitUnlockState(current_gear-1,None if relic_proto is None else relic_proto-1,ability_unlocks.rarity_from_protocol(definition['rarity']),skill_tiers,purchased)
   unit_class=ability_unlocks.unit_class_from_protocol(definition['unitClass'])
   force_alignment=force_alignment_from_protocol(definition['forceAlignment']) if definition.get('forceAlignment') is not None else None
  except (ability_unlocks.UnsupportedAbilityUnlock,KeyError,ValueError) as error:raise UnsupportedCombat('Native ability-unlock unit metadata is unavailable: '+str(error)) from error
  active={}
  for ref in definition.get('abilityReferences',[]):
   id=ref['id'];ability=data['ability'].get(id)
   if not ability:raise UnsupportedCombat('Native ability definition is absent: '+id)
   if ref.get('inheritMappingId'):raise UnsupportedCombat('Inherited native ability reference mapping is not implemented: '+id)
   try:
    reference=ability_unlocks.AbilityReference.from_protocol(ref)
    if not ability_unlocks.is_unlocked(reference,unlock_state,mapped_skill_id=mapped_skills.get(id)):continue
   except ability_unlocks.UnsupportedAbilityUnlock as error:raise UnsupportedCombat(str(error)) from error
   if ref['kind']=='leader':
    # SetupUnitLeaderAbilities1AE184B..1AE187F admits native LEADER0
    # and SUPPORT1, corresponding to protocol roles2 and4, after unlocks.
    if cell.get('role',1) not in (2,4):continue
    blockers.append(cell['definition']+' pending native leader execution: '+id)
   elif ref['kind'] not in ('basic','special','unique'):raise UnsupportedCombat('Native ability-reference family is unavailable: '+ref['kind'])
   if ref['kind']=='unique':blockers.append(cell['definition']+' pending opening unique: '+id)
   # AbilityContext.ctor0x1717450 leaves its zero-initialized SkillTier at0
   # unless a matching UnitDO skill exists. It selects tier[0] when present,
   # otherwise the baseline graph (0x1717947..0x17179DC). A retained native
   # BB-8 NPC UnitDO has an empty skill dictionary. Do not invent a max tier.
   mapped=mapped_skills.get(id);native_tier=skill_tiers.get(mapped,0)
   if type(native_tier)!=int or native_tier<0:raise UnsupportedCombat('Invalid native constructed context skill tier: '+id)
   tier=native_tier if ability.get('tier') else -1
   if ability.get('tier') and tier>=len(ability['tier']):raise UnsupportedCombat('Native constructed context skill tier is outside its definition: '+id)
   # Initialize replaces this flag only for special contexts. An empty
   # GetAllGrantedAbilitiesForUnit collector is proven across ALL source
   # player/encounter UnitDO definitions, independently of mission grants.
   granted=True if ref['kind']!='special' or empty_grants else None
   active[id]=dict(tier=tier,nativeSkillTier=native_tier,kind=ref['kind'],tierSource='explicit native skill' if mapped in skill_tiers else 'native AbilityContext default',cooldownCounter=0,hasBeenGranted=granted,freshContext=True,unlockVerified=True)
   active[id]['nativeSummonProofTier']=tier
   try:active[id]['nativeSummonEffectAbsent']=ability_grants.native_summon_effect_absent(data,id,tier)
   except ability_grants.UnsupportedAbilityGrants as error:
    active[id]['nativeSummonEffectAbsent']=None;active[id]['nativeSummonProofBlocker']=str(error)
  native_pools={}
  for key in ('currentHealth','currentProtection'):
   value=pools[key]
   if type(value) not in (int,float) or not math.isfinite(value) or int(value)!=value or not -(1<<31)<=value<(1<<31):raise UnsupportedCombat('Actual native integer pool is unavailable: '+key)
   native_pools[key]=int(value)
  u=CombatUnit(id=cell['id'],side=side,categories=set(definition.get('categories',[])),alive=pools['alive'],deployed=pools.get('deployed') is not False,stats=dict(computed['nativeStats']),health=native_pools['currentHealth'],protection=native_pools['currentProtection'],level=cell.get('level') or (first(raw,9) if raw else 1),abilities=active,cooldowns={id:0 for id in active},squad_role=cell.get('role',1),squad_position_priority=definition.get('squadPositionPriority'),combat_type=definition.get('combatType'),unit_class=unit_class,force_alignment=force_alignment,death_required_for_encounter=cell.get('deathRequiredForEncounter'),action_count_min=definition.get('actionCountMin'),action_count_max=definition.get('actionCountMax'))
  u.native_relic_tier=None if relic_proto is None else relic_proto-1
  if u.stats['1']!=pools['maxHealth'] or u.stats['28']!=pools['maxProtection']:raise UnsupportedCombat('Resumed pool modifiers require effect restoration')
  try:
   context_orders[u.id]=ability_grants.ordinary_context_order(definition,active,version=data.get('version'),empty_grants=empty_grants,additional_abilities=state.get('grantedAbilities'),equipped_mods=bool((raw or {}).get(21)) or bool((cell.get('statControls') or {}).get('mods')),inherited_source=bool(cell.get('inheritedSource')),resumed=resume is not None)
  except ability_grants.UnsupportedAbilityGrants as error:blockers.append(cell['definition']+' context order unavailable: '+str(error))
  unit_do_stats[u.id]={key:computed['nativeStats'][str(key)] for key in (1,28)}
  input_units[u.id]=dict(definition=cell['definition'],prefab=definition.get('prefab'),side=side,unitClass=unit_class,forceAlignment=force_alignment,combatType=definition.get('combatType'),resumed=resume is not None,statSource=computed.get('source'),nativeRelicTier=u.native_relic_tier,nativeEraLevel=u.native_era_level)
  if resume is None:unscathed[u.id]=final_state.UnscathedLatch.initialized()
  elif type(resume.get('unscathed')) is bool:unscathed[u.id]=final_state.UnscathedLatch.checkpoint(resume['unscathed'])
  else:blockers.append('Captured resume unscathed flag is unavailable for '+cell['definition'])
  units.append(u)
 # Keep cell/stat correspondence above, then retain native controller creation
 # order for stable priority ties across units. Packet order is not that order.
 try:order=targeting.creation_order(state['playerCells'])+targeting.creation_order(encounter['cells'])
 except targeting.UnsupportedTargeting as error:raise UnsupportedCombat(str(error)) from error
 by_id={u.id:u for u in units};units=[by_id[id] for id in order]
 runtime=CombatRuntime(units,data);runtime.initialization_blockers=blockers;runtime.native_input_connected=True
 runtime.native_input_battle_type=state.get('battleType')
 runtime.native_battle_seed=state.get('seed');runtime.native_battle_data_encounter_id=encounter['id'];runtime.native_ability_context_order=deepcopy(context_orders);runtime.native_unit_do_stats=deepcopy(unit_do_stats);runtime.native_input_units=deepcopy(input_units);runtime.native_unscathed_latches=unscathed
 # AssignSquad1D7F07D sorts role5 cells into the reinforcement list and
 # passes that complete list to SetReinforcements at1D7F1DE (interface11).
 # Retain constructor input separately from current main-side membership.
 runtime.native_initial_reinforcement_membership={u.id:(u.side,u.squad_role) for u in units}
 runtime.native_initial_reinforcements={side:tuple(u.id for u in units if u.side==side and u.squad_role==5) for side in ('player','opponent')}
 runtime.native_reinforcement_input_encounter=encounter['id'] if encounter_index==0 and all(row.get('resumed') is False for row in input_units.values()) else None
 # Only fresh first-encounter input is sufficient to construct RNG state.
 # Replaying a later encounter from the seed would discard previous draws.
 if encounter_index==0 and state.get('seed') is not None:
  try:
   runtime.native_random_streams=BattleRandomStreams.fresh(data.get('version'),state['seed'])
   runtime.native_rng=runtime.native_random_streams.battle
  except ValueError as error:runtime.initialization_blockers.append(str(error))
 else:runtime.initialization_blockers.append('Actual continued native RNG stream states are required')
 try:
  if player_targeting_tactic is None:player_targeting_tactic=targeting.pve_configuration(data.get('version'),state.get('battleType'))['tactic']
  if 'targeting' not in encounter:raise targeting.UnsupportedTargeting('Retained encounter predates native squad targeting capture')
  opponent=targeting.tactic(encounter['targeting']['tactic'],protocol=True)
  runtime.configure_native_targeting(dict(player=state['playerCells'],opponent=encounter['cells']),dict(player=player_targeting_tactic,opponent=opponent))
 except (UnsupportedCombat,targeting.UnsupportedTargeting) as error:runtime.initialization_blockers.append('Native target pool unavailable: '+str(error))
 return runtime

def input_preview(state,initial):
 """Local diagnostics only. Never execute an ability or infer a playable tier."""
 try:
  runtime=from_native_inputs(state,initial,encounter_index=state.get('encounterIndex',0));units=[]
  for u in runtime.units.values():
   abilities=[]
   for id,row in u.abilities.items():
    try:
     ability_plan(id,row['tier'],runtime.data,passive=row['kind']=='unique');support=dict(componentSupported=True,reason='Offline component replay requires explicit observed/test decisions')
    except UnsupportedCombat as error:support=dict(componentSupported=False,reason=str(error))
    abilities.append(dict(id=id,**row,**support))
   units.append(dict(side=u.side,abilities=abilities))
  from journey_runtime_state import input_summary
  return dict(initialized=True,units=units,finalStateInputs=input_summary(runtime),blockers=runtime.initialization_blockers,nativeTargetPoolsReady=runtime.native_targeting is not None,fullCombatReady=False,abilitiesExecuted=0,source='Captured native inputs and current roster; local inspection only')
 except (UnsupportedCombat,ValueError,KeyError) as error:
  return dict(initialized=False,reason=str(error),fullCombatReady=False,abilitiesExecuted=0)
