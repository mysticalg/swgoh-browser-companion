"""Offline native ability components. No network, account mutation or win reports.

DecisionTape supplies observed/test hit, resistance, critical and variance results.
The verified Java RNG arithmetic does not establish complete native draw order.
Opening passives, automatic turns/stages and death reactions remain guarded.
"""
from dataclasses import dataclass,field
from copy import deepcopy
from builtins import id as id_builtin
from functools import lru_cache
from pathlib import Path
import gzip,json,math
from journey_damage import f32,mitigation,critical_multiplier
import journey_rules as rules

class UnsupportedCombat(ValueError):pass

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

@dataclass
class CombatUnit(rules.UnitState):
 stats:dict=field(default_factory=dict)
 health:int=1
 protection:int=0
 level:int=1
 effects:list=field(default_factory=list)
 abilities:dict=field(default_factory=dict)
 cooldowns:dict=field(default_factory=dict)
 base_tags:set=field(default_factory=set)
 speed_fill:float=0
 speed_overflow:float=0
 def __post_init__(self):self.base_tags=set(self.tags)|set(self.base_tags)
 def stat(self,id):
  base=f32(self.stats.get(str(id),0));value=base
  for effect in self.effects:
   if effect.kind==8 and effect.stat==id:value=f32(f32(base*effect.multiplier)+f32(value+effect.add))
  return value
 def refresh_tags(self):self.tags=self.base_tags|{tag for e in self.effects for tag in e.tags}

class DecisionTape:
 """Explicit external decisions; never treated as verified seeded-battle replay."""
 def __init__(self,rows=()):self.rows=list(rows);self.used=set()
 def get(self,effect,target,key):
  matches=[(i,r) for i,r in enumerate(self.rows) if r.get('effect')==effect and r.get('target')==target and key in r and (i,key) not in self.used]
  if len(matches)!=1:raise UnsupportedCombat(f'Missing or ambiguous {key} decision: {effect} / {target}')
  i,row=matches[0];self.used.add((i,key));return row[key]
 def boolean(self,effect,target,key):
  value=self.get(effect,target,key)
  if type(value)!=bool:raise UnsupportedCombat('Expected an explicit boolean '+key+' decision')
  return value

def amount(e,key):return f32(int(e.get(key,0))/10000)
def tags(e,key='descriptiveTag'):return {r['tag'] for r in e.get(key,[]) if not r.get('exclude')}
MOD_STATS={'TAUNT':59,'COUNTER_ATTACK_RATING':58}
SUPPORTED={1,2,3,6,8,9,11,20,27}
GATES={'CONTEXTUAL_EXECUTE','CONTEXTUAL_SKIP'}
PARAMS={1:{'ATTACK_DAMAGE','ABILITY_POWER','NO_KILL','NO_HEALTH_STEAL','NO_COUNTER_ATTACK'},2:{'HEALTH','SHIELD'},3:{'FORCE_DEBUFF','UNRESISTABLE'},6:{'FORCE_DEBUFF','FORCE_BUFF','UNRESISTABLE'},8:set(MOD_STATS)|{'FORCE_DEBUFF','FORCE_BUFF','UNRESISTABLE'},9:set(),11:set(),20:{'MAX_HEALTH','MIN_HEALTH_LIMIT','MAX_HEALTH_LIMIT'},27:{'VICTORY','DEFEAT','DRAW'}}

def validate_effect(effects,id,path=()):
 if id in path or len(path)>64:raise UnsupportedCombat('Cyclic/deep effect graph: '+id)
 e=effects.get(id)
 if not e:raise UnsupportedCombat('Missing native effect: '+id)
 kind=e['type'];params=set(e.get('param',[]))
 if kind not in SUPPORTED:raise UnsupportedCombat(f'Effect type {kind}: {id}')
 if params-PARAMS[kind]-GATES:raise UnsupportedCombat('Effect parameters: '+id)
 if GATES<=params:raise UnsupportedCombat('Conflicting context gates: '+id)
 if e.get('applyType',1) not in (1,2,3):raise UnsupportedCombat('Unknown application type: '+id)
 if not 0<=e.get('chance',100)<=100:raise UnsupportedCombat('Invalid chance: '+id)
 if e.get('triggerCondition') or e.get('triggerOnApplication') or e.get('expireOnApplication'):raise UnsupportedCombat('Triggered effect lifecycle: '+id)
 if any(e.get(k) for k in ('effectDefinition','summonEffect','infiniteCycleEffect','replaceTableId','blackboardName','blackboardCompareName','applyEffectEnabled')):raise UnsupportedCombat('Inline/summoned/replacement graph: '+id)
 if any(type(i)!=int or i<0 for i in e.get('contextIndex',[])):raise UnsupportedCombat('Invalid effect context: '+id)
 if amount(e,'contextMultiplierDecimal'):raise UnsupportedCombat('Numeric result context: '+id)
 if kind!=1 and amount(e,'resultVarianceDecimal'):raise UnsupportedCombat('Nondamage variance: '+id)
 if kind not in (3,6,8,20) and e.get('expirationCondition'):raise UnsupportedCombat('Unexpected persistent lifetime: '+id)
 for c in e.get('expirationCondition',[]):
  event=c['conditionType'];value=c.get('conditionValue','')
  if event not in (21,24,49) or event in (21,24) and value not in ('','1') or event==49 and (not value.isdigit() or int(value)<1):raise UnsupportedCombat('Unsupported expiration event: '+id)
 if any(r.get('exclude') for r in e.get('descriptiveTag',[])+e.get('effectedTag',[])):raise UnsupportedCombat('Excluded persistent tag: '+id)
 if kind==1 and len(params&{'ATTACK_DAMAGE','ABILITY_POWER'})!=1:raise UnsupportedCombat('Ambiguous source damage: '+id)
 if kind==1 and (e.get('damageType',1) not in (1,2,3) or amount(e,'resultVarianceDecimal')<0):raise UnsupportedCombat('Unknown damage/variance: '+id)
 if kind not in (1,2,8,20) and any(amount(e,k) for k in ('additiveAmountDecimal','multiplierAmountDecimal')):raise UnsupportedCombat('Unexpected numeric modifier: '+id)
 if kind==2 and len(params&{'HEALTH','SHIELD'})!=1:raise UnsupportedCombat('Ambiguous recovery: '+id)
 if kind==8 and len(params&set(MOD_STATS))!=1:raise UnsupportedCombat('Unsupported stat modification: '+id)
 if kind==20 and ('MAX_HEALTH' not in params or len(params&{'MIN_HEALTH_LIMIT','MAX_HEALTH_LIMIT'})!=1):raise UnsupportedCombat('Unsupported health limit: '+id)
 if kind==27 and len(params&{'VICTORY','DEFEAT','DRAW'})!=1:raise UnsupportedCombat('Ambiguous scripted resolution: '+id)
 if kind!=9 and e.get('effectReference'):raise UnsupportedCombat('Leaf effect has children: '+id)
 for target in e.get('target',[]):
  copy=deepcopy(target);copy['statValue']=[]
  for key in ('activeEffectTagCriteria','requiredActiveEffectTagCriteria'):
   if sum(not r.get('exclude') for r in target.get(key,[]))>1:raise UnsupportedCombat('Compound positive buff predicate: '+id)
   copy[key]=[]
  try:rules.validate_target(copy)
  except rules.UnsupportedRule as error:raise UnsupportedCombat(str(error))
  for constraint in target.get('statValue',[]):
   if constraint.get('battleStat')!=3:raise UnsupportedCombat('Unsupported target stat predicate: '+id)
   for bound in ('min','max'):
    if constraint.get(bound) and not isinstance(constraint[bound].get('value'),int):raise UnsupportedCombat('Unknown target stat bound: '+id)
 for ref in e.get('effectReference',[]):
  if any(type(i)!=int or i<0 for i in ref.get('contextIndex',[])):raise UnsupportedCombat('Invalid reference context: '+id)
  validate_effect(effects,ref['id'],path+(id,))

def ability_plan(id,tier=-1,data=None):
 data=data or catalogue();ability=data['ability'].get(id)
 if not ability:raise UnsupportedCombat('Unknown native ability: '+id)
 if type(tier)!=int or tier< -1 or tier>=len(ability.get('tier',[])):raise UnsupportedCombat('Unknown native ability tier')
 if ability.get('triggerCondition') or ability.get('ultimateChargeRequired') or ability.get('blockingEffectId'):raise UnsupportedCombat('Ability activation/charge handler: '+id)
 if ability.get('abilityType',7) not in (7,10) or ability.get('cooldownType',1)!=1:raise UnsupportedCombat('Passive/reinforcement/speed cooldown activation: '+id)
 selected=ability['tier'][tier] if tier>=0 else ability
 if selected.get('blockingEffectId'):raise UnsupportedCombat('Tier blocking effect: '+id)
 refs=selected.get('effectReference',[])
 if not refs:raise UnsupportedCombat('No native ability effects: '+id)
 for ref in refs:
  if any(type(i)!=int or i<0 for i in ref.get('contextIndex',[])):raise UnsupportedCombat('Invalid ability context: '+id)
  validate_effect(data['effect'],ref['id'])
 return dict(id=id,tier=tier,references=refs,cooldown=selected.get('cooldownMaxOverride') or ability.get('cooldown',0),cooldownType=ability.get('cooldownType',1))

class CombatRuntime:
 """Transactional, externally driven ability replay; deliberately no run/submit."""
 def __init__(self,units,data=None):
  self.data=data or catalogue();self.units={u.id:u for u in units};self.trace=[];self.outcome=None
  if len(self.units)!=len(units):raise ValueError('Duplicate combat unit IDs')
  for u in units:
   if not set(map(str,range(1,63)))<=set(u.stats):raise UnsupportedCombat('Complete native query values are required')
   for value in u.stats.values():f32(value)
   if u.stat(1)<=0 or u.stat(28)<0 or u.alive!=(u.health>0):raise UnsupportedCombat('Native health/protection state is inconsistent')
   if type(u.level)!=int or not 1<=u.level<=85:raise UnsupportedCombat('Native unit level is unknown')
   for value,maximum in ((u.health,u.stat(1)),(u.protection,u.stat(28))):
    if not math.isfinite(value) or value!=int(value) or not 0<=value<=maximum:raise UnsupportedCombat('Native survival pool is invalid')
  self.scripts=rules.RuleRuntime(self.data['effect'],units)
  self.full_encounter_ready=False;self.native_draw_order_verified=False

 def install_script(self,handler,owner):
  pending=[r['id'] for r in handler.get('effectReferences',[])] or list(handler.get('effectRefs',[]));seen=set()
  while pending:
   id=pending.pop()
   if id in seen:continue
   seen.add(id)
   e=self.data['effect'].get(id,{})
   if any(c.get('conditionValue') and c['conditionType'] not in rules.MOVE_EVENTS for c in e.get('triggerCondition',[])+e.get('expirationCondition',[])):raise UnsupportedCombat('Script occurrence counter needs native verification: '+id)
   pending.extend(r['id'] for r in e.get('effectReference',[]))
  shadow=deepcopy(self.scripts,{id_builtin(self.data['effect']):self.data['effect'],id_builtin(self.scripts.units):self.scripts.units})
  shadow.install(handler,owner);self.scripts=shadow

 def _emit(self,event,recipient=None,value=''):
  self.trace.append(dict(event=event,recipient=recipient,value=value))
  self.scripts.dispatch(event,recipient,value)
  if self.scripts.outcome:self.outcome=self.scripts.outcome

 def _targets(self,e,owner,selected):
  out=[]
  for t in e.get('target',[]):
   simple=deepcopy(t);simple['statValue']=[];simple['activeEffectTagCriteria']=[];simple['requiredActiveEffectTagCriteria']=[]
   for id in self.scripts._targets({'target':[simple]},owner,selected):
    u=self.units[id]
    if any((r['tag'] in u.tags)==bool(r.get('exclude')) for key in ('activeEffectTagCriteria','requiredActiveEffectTagCriteria') for r in t.get(key,[])):continue
    percent=f32(f32(u.health/max(1,u.stat(1)))*100)
    valid=True
    for constraint in t.get('statValue',[]):
     for name in ('min','max'):
      bound=constraint.get(name)
      if not bound:continue
      limit=f32(bound['value']/10000);inclusive=bound.get('inclusive',False)
      if name=='min' and (percent<limit or percent==limit and not inclusive) or name=='max' and (percent>limit or percent==limit and not inclusive):valid=False
    if valid and id not in out:out.append(id)
  return out

 def _limits(self,u):
  minimum=[];maximum=[]
  for p in u.effects:
   if p.kind==20:
    value=int(f32(f32(u.stat(1)*p.multiplier)+p.add))
    (minimum if p.stat==1 else maximum).append(value)
  return max(minimum) if minimum else None,min(maximum) if maximum else None

 def update_health(self,u,delta,protection_delta=0):
  old=max(0,min(u.health,int(u.stat(1))));u.protection=max(0,min(int(u.stat(28)),u.protection+protection_delta))
  new=max(0,min(int(u.stat(1)),old+delta));minimum,maximum=self._limits(u)
  if delta<0 and minimum is not None:
   if old>minimum and new<minimum:new=minimum
   elif old<=minimum and new>old:new=old
  if delta>0 and maximum is not None:
   if old<maximum and new>maximum:new=maximum
   elif old>=maximum and new>=maximum:new=old
  u.health=new;u.alive=new>0
  if new>0 and old!=new:self._emit(26 if new<old else 27,u.id)
  return new-old

 def _recover(self,u,value,effect_tags):
  if any(p.kind==6 and p.affected&effect_tags for p in u.effects):
   self.trace.append(dict(action='recovery immune',unit=u.id));return 0
  old=u.health;_,maximum=self._limits(u);actual=self.update_health(u,max(0,int(value)))
  if maximum is not None and old<maximum and u.health==maximum:self._emit(62,u.id)
  if int(value)>0:self._emit(14,u.id)
  return actual

 def _damage(self,e,source,target,tape):
  dtype=e.get('damageType',1);params=set(e.get('param',[]));id=e['id']
  if not tape.boolean(id,target.id,'hit'):self.trace.append(dict(effect=id,action='dodged',target=target.id));return None
  critical=tape.boolean(id,target.id,'critical')
  if target.stat(58)>0 and 'NO_COUNTER_ATTACK' not in params:raise UnsupportedCombat('Counterattack reaction is not implemented')
  self._emit(71,source.id)
  value=f32(f32(source.stat(6 if 'ATTACK_DAMAGE' in params else 7)*amount(e,'multiplierAmountDecimal'))+amount(e,'additiveAmountDecimal'))
  if critical:value=f32(value*critical_multiplier(source.stat(16),target.stat(62)))
  defense=target.stat(8 if dtype==2 else 9);pen=source.stat(10 if dtype==2 else 11)
  value=f32(value*mitigation(dtype,source.level,defense,pen,source.stat(60)))
  spread=int(f32(value*amount(e,'resultVarianceDecimal')))
  if spread:
   offset=tape.get(id,target.id,'variance')
   if type(offset)!=int or not -spread<=offset<=spread:raise UnsupportedCombat('Variance decision is outside native bounds')
   value=f32(value+offset)
  value=max(1.0,value);bypass=f32(value*max(0,min(1,source.stat(29))))
  shield=min(float(target.protection),f32(value-bypass));hp=f32(value-shield)
  if 'NO_KILL' in params:hp=max(0,min(hp,target.health-1))
  old=target.health;minimum,_=self._limits(target)
  actual=self.update_health(target,-int(hp),-int(shield))
  self._emit(58,source.id)
  if minimum is not None and old>minimum and target.health==minimum:self._emit(63,target.id)
  self.trace.append(dict(effect=id,action='damage',target=target.id,damage=value,hpDamage=-actual,protectionDamage=int(shield),critical=critical))
  if not target.alive:self.trace.append(dict(action='death reactions unavailable',unit=target.id))
  self._emit(13,target.id)
  if 'NO_HEALTH_STEAL' not in params and source.stat(27)>0:self._recover(source,int(f32(value*source.stat(27))),{'health_steal_recovery'})
  return None # Native damage-result contexts are not verified; never invent them.

 def _effect(self,id,owner,selected,context,indices,tape):
  e=self.data['effect'][id];params=set(e.get('param',[]));indices=indices or e.get('contextIndex',[])
  if any(type(i)!=int or i<0 or i>=len(context) for i in indices):raise UnsupportedCombat('Native result context index is unavailable')
  contexts=[context[i] for i in indices] if indices else context[-1:]
  if GATES&params:
   if any(c is None for c in contexts):raise UnsupportedCombat('Native result context unavailable')
   value=sum(sum(c.values()) for c in contexts)
   if 'CONTEXTUAL_EXECUTE' in params and value==0 or 'CONTEXTUAL_SKIP' in params and value>0:context.append({});return
  targets=self._targets(e,owner,selected);kind=e['type'];source=self.units[owner]
  if kind==9:
   if not targets:context.append({});return
   if targets!=[owner]:raise UnsupportedCombat('ApplyEffect ownership routing needs verification')
   for ref in e.get('effectReference',[]):self._effect(ref['id'],owner,selected,context,ref.get('contextIndex',[]),tape)
   return
  if kind==11:context.append({t:1 for t in targets});return
  if kind==27:
   self.outcome=next(p for p in params if p in ('VICTORY','DEFEAT','DRAW'));context.append({});return
  result={}
  for target_id in targets:
   target=self.units[target_id]
   if e.get('chance',100)<100 and not tape.boolean(id,target_id,'chance'):continue
   if kind in (3,6,8,20) and e.get('applyType',1)!=1 and 'UNRESISTABLE' not in params and tape.boolean(id,target_id,'resisted'):continue
   if kind==1:self._damage(e,source,target,tape);result=None
   elif kind==2:
    maximum=target.stat(1 if 'HEALTH' in params else 28);value=f32(f32(maximum*amount(e,'multiplierAmountDecimal'))+amount(e,'additiveAmountDecimal'))
    if 'HEALTH' in params:actual=self._recover(target,value,tags(e))
    else:
     old=target.protection
     if not any(p.kind==6 and p.affected&tags(e) for p in target.effects):self.update_health(target,0,max(0,int(value)))
     actual=target.protection-old
    result[target_id]=actual
   else:
    if any(p.id==id for p in target.effects):raise UnsupportedCombat('Persistent refresh/stacking is not verified: '+id)
    if any(p.kind==6 and p.affected&tags(e) for p in target.effects):raise UnsupportedCombat('Persistent immunity interaction is not verified: '+id)
    stat=MOD_STATS[next(p for p in params if p in MOD_STATS)] if kind==8 else 1 if 'MIN_HEALTH_LIMIT' in params else 2 if kind==20 else 0
    p=Persistent(id,tags(e),tags(e,'effectedTag'),stat,amount(e,'additiveAmountDecimal'),amount(e,'multiplierAmountDecimal'),deepcopy(e.get('expirationCondition',[])),kind=kind)
    target.effects.append(p);target.refresh_tags();self.trace.append(dict(effect=id,action='persistent applied',target=target_id));result[target_id]=1
  context.append(result)

 def execute(self,owner,id,tier=-1,selected=None,decisions=()):
  plan=ability_plan(id,tier,self.data)
  if owner not in self.units or not self.units[owner].alive:raise UnsupportedCombat('Ability owner is unavailable')
  available=self.units[owner].abilities.get(id)
  if not available or available.get('tier')!=tier or available.get('kind') not in ('basic','special'):raise UnsupportedCombat('Ability/tier is not available to this unit')
  if 'paralysis_debuff' in self.units[owner].tags:raise UnsupportedCombat('Owner is stunned')
  if self.units[owner].cooldowns.get(id,0)>0:raise UnsupportedCombat('Ability is on cooldown')
  # Catalogue definitions are immutable during replay; do not copy 100 MB of
  # static tables for each action. Mutable unit/script state still shares one
  # deepcopy memo, so scripts observe the same unit objects as the executor.
  shadow=deepcopy(self,{id_builtin(self.data):self.data,id_builtin(self.data['effect']):self.data['effect']});tape=DecisionTape(decisions);context=[]
  start_event,end_event=(36,11) if available['kind']=='basic' else (37,12)
  try:
   shadow._emit(start_event,owner,id);shadow._emit(35,owner,id)
   for ref in plan['references']:shadow._effect(ref['id'],owner,selected,context,ref.get('contextIndex',[]),tape)
   shadow.units[owner].cooldowns[id]=plan['cooldown'];shadow._emit(end_event,owner,id);shadow._emit(10,owner,id)
  except (IndexError,KeyError) as error:raise UnsupportedCombat('Unresolved native execution input') from error
  self.__dict__.update(shadow.__dict__)
  return self.trace

 def dispatch_lifecycle(self,event,recipient=None):
  if event not in (2,3,7,24,25,32,49):raise UnsupportedCombat('Automatic/death lifecycle order is unverified')
  self._emit(event,recipient)
  for u in self.units.values():
   if recipient is not None and recipient!=u.id:continue
   for p in list(u.effects):
    expire=False
    for c in p.expiry:
     if c['conditionType']!=event:continue
     p.counts[event]=p.counts.get(event,0)+1
     if not c.get('conditionValue') or p.counts[event]>=int(c['conditionValue']):expire=True
    if expire:u.effects.remove(p);u.refresh_tags();self.trace.append(dict(effect=p.id,action='expired',target=u.id))

def from_native_inputs(state,initial,data=None,encounter_index=0):
 """Connect decoded BattleStart/stat previews to offline replay, without entry.

 No opening passive is silently executed. Its presence is recorded as a blocker
 and full_encounter_ready stays false. Native cooldown resume records, scaled
 pools and unknown active tiers fail rather than resetting their state.
 """
 import journey_stats
 from journey_state import signed64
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
 units=[];blockers=['Native opening effects, reactions, RNG draw order and automatic turns/stages remain incomplete']
 for side,cell,row in cells:
  computed=row['computed'];pools=row['initialState'];definition=definition_map.get(cell['definition'])
  if not definition or len(computed.get('nativeStats',{}))!=62:raise UnsupportedCombat('Full native definition/stat queries are absent')
  resumes=[r['state'] for r in encounter.get('unitStates',[]) if r['id']==cell['id']]
  resume=resumes[0] if resumes else cell.get('state')
  if resume and (resume.get('hasAbilityState') or resume.get('fled') or pools.get('turnPercent')):raise UnsupportedCombat('Resumed cooldown/flee/overflow state is not implemented')
  raw=owned.get(cell['id']);skill_rows=cell.get('skills') or [dict(id=text(decode(r),1),tier=signed64(first(decode(r),2))) for r in (raw or {}).get(16,[])]
  tiers={data['skill'][s['id']]['abilityReference']:s['tier'] for s in skill_rows if s['id'] in data['skill']}
  unknown=[s['id'] for s in skill_rows if s['id'] not in data['skill']]
  if unknown:raise UnsupportedCombat('Unmapped native skills: '+', '.join(unknown))
  active={}
  for ref in definition.get('abilityReferences',[]):
   id=ref['id'];ability=data['ability'].get(id)
   if not ability:raise UnsupportedCombat('Native ability definition is absent: '+id)
   if ref['kind'] not in ('basic','special'):
    blockers.append(cell['definition']+' opening '+ref['kind']+': '+id);continue
   if id not in tiers and ability.get('tier') and side=='player':raise UnsupportedCombat('Native active skill tier is absent: '+id)
   # AbilityContext.ctor0x1717450 leaves its zero-initialized SkillTier at0
   # unless a matching UnitDO skill exists. It selects tier[0] when present,
   # otherwise the baseline graph (0x1717947..0x17179DC). A retained native
   # BB-8 NPC UnitDO has an empty skill dictionary. Do not invent a max tier.
   tier=tiers.get(id,0 if ability.get('tier') else -1)
   if type(tier)!=int or tier< -1:raise UnsupportedCombat('Invalid native skill tier: '+id)
   if tier<ref.get('requiredSkillTier',-1):continue
   active[id]=dict(tier=tier,kind=ref['kind'],tierSource='explicit native skill' if id in tiers else 'native AbilityContext default')
  u=CombatUnit(id=cell['id'],side=side,categories=set(definition.get('categories',[])),alive=pools['alive'],deployed=pools.get('deployed') is not False,stats=dict(computed['nativeStats']),health=pools['currentHealth'],protection=pools['currentProtection'],level=cell.get('level') or (first(raw,9) if raw else 1),abilities=active)
  if u.stats['1']!=pools['maxHealth'] or u.stats['28']!=pools['maxProtection']:raise UnsupportedCombat('Resumed pool modifiers require effect restoration')
  units.append(u)
 runtime=CombatRuntime(units,data);runtime.initialization_blockers=blockers;runtime.native_input_connected=True
 return runtime

def input_preview(state,initial):
 """Local diagnostics only. Never execute an ability or infer a playable tier."""
 try:
  runtime=from_native_inputs(state,initial,encounter_index=state.get('encounterIndex',0));units=[]
  for u in runtime.units.values():
   abilities=[]
   for id,row in u.abilities.items():
    try:
     ability_plan(id,row['tier'],runtime.data);support=dict(componentSupported=True,reason='Offline component replay requires explicit observed/test decisions')
    except UnsupportedCombat as error:support=dict(componentSupported=False,reason=str(error))
    abilities.append(dict(id=id,**row,**support))
   units.append(dict(side=u.side,abilities=abilities))
  return dict(initialized=True,units=units,blockers=runtime.initialization_blockers,fullCombatReady=False,abilitiesExecuted=0,source='Captured native inputs and current roster; local inspection only')
 except (UnsupportedCombat,ValueError,KeyError) as error:
  return dict(initialized=False,reason=str(error),fullCombatReady=False,abilitiesExecuted=0)
