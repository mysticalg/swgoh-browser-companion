"""Offline native event/query/resolution interpreter. Never sends battle outcomes.

This is a component for a future turn engine, not an encounter simulator. Events
and unit states must come from that engine. Unsupported mechanics raise rather
than silently producing a successful encounter. Numbers are Protos enums, not
the differently numbered internal ConditionTypeEnum.
"""
from dataclasses import dataclass,field

class UnsupportedRule(ValueError):pass

@dataclass
class UnitState:
 id:str
 side:str
 categories:set=field(default_factory=set)
 alive:bool=True
 deployed:bool=True
 tags:set=field(default_factory=set)

@dataclass
class Binding:
 effect:str
 owner:str
 indices:tuple=()

GLOBAL_EVENTS={1,2,3,4,7,24} # round count/boundaries, battle/encounter boundaries
MOVE_EVENTS={10,11,12,35,36,37}
SUPPORTED_TYPES={9:'ApplyEffect',11:'QueryCount',27:'BattleResolution'}
PARAMS={9:{'CONTEXTUAL_EXECUTE','CONTEXTUAL_SKIP'},11:{'CONTEXTUAL_EXECUTE','CONTEXTUAL_SKIP'},27:{'CONTEXTUAL_EXECUTE','CONTEXTUAL_SKIP','VICTORY','DEFEAT','DRAW'}}

def validate_target(target):
 if target.get('unitSelect',1) not in (1,2,4):raise UnsupportedRule('Target selection '+str(target.get('unitSelect')))
 if target.get('battleSide',1) not in (1,2,3,4,5):raise UnsupportedRule('Unknown battle side')
 if target.get('healthState',1) not in (1,2,3) or target.get('battleDeploymentState',1) not in (1,2,3):raise UnsupportedRule('Unknown target state')
 if any(target.get(k) for k in ('unitClass','forceAlignment','statValue','id')):raise UnsupportedRule('Unit/stat target predicate')
 for key in ('category','requiredCategory'):
  category=target.get(key) or {}
  if category.get('exclude') or category.get('categoryId') or len(category.get('category',[]))>1:raise UnsupportedRule('Compound/legacy category predicate')
  if any(not c.get('categoryId') for c in category.get('category',[])):raise UnsupportedRule('Missing category identifier')
 for key in ('activeEffectTagCriteria','requiredActiveEffectTagCriteria'):
  if len(target.get(key,[]))>1:raise UnsupportedRule('Compound buff predicate')
  if any(not c.get('tag') for c in target.get(key,[])):raise UnsupportedRule('Missing buff identifier')

def validate_effect(effects,id,path=()):
 if id in path:raise UnsupportedRule('Cyclic native effect reference: '+id)
 if len(path)>64:raise UnsupportedRule('Native effect nesting limit')
 e=effects.get(id)
 if not e:raise UnsupportedRule('Missing effect: '+id)
 kind=e.get('type')
 if kind not in SUPPORTED_TYPES:raise UnsupportedRule('Effect type '+str(kind)+': '+id)
 if set(e.get('param',[]))-PARAMS[kind]:raise UnsupportedRule('Effect parameters: '+id)
 if {'CONTEXTUAL_EXECUTE','CONTEXTUAL_SKIP'}<=set(e.get('param',[])):raise UnsupportedRule('Conflicting context gates: '+id)
 if e.get('chance',100)!=100 or e.get('applyType',1)!=1:raise UnsupportedRule('Chance/resistance: '+id)
 if any(e.get(k) for k in ('effectDefinition','summonEffect','infiniteCycleEffect','contextMultiplierDecimal','additiveAmountDecimal','multiplierAmountDecimal','resultVarianceDecimal')):
  # Zero decimals can be encoded as strings in native data.
  for k in ('effectDefinition','summonEffect','infiniteCycleEffect'):
   if e.get(k):raise UnsupportedRule('Inline/summoned effect graph: '+id)
  if any(float(e.get(k,0))!=0 for k in ('contextMultiplierDecimal','additiveAmountDecimal','multiplierAmountDecimal','resultVarianceDecimal')):raise UnsupportedRule('Numeric effect modifier: '+id)
 if e.get('triggerOnApplication') or e.get('expireOnApplication'):raise UnsupportedRule('Application-triggered lifetime: '+id)
 triggers=e.get('triggerCondition',[])
 if len(triggers)>1:raise UnsupportedRule('Compound trigger: '+id)
 for c in triggers+e.get('expirationCondition',[]):
  if c.get('conditionType') not in GLOBAL_EVENTS|MOVE_EVENTS|{25,32,63}:raise UnsupportedRule('Unimplemented event semantics: '+id)
  if c.get('conditionValue') and c['conditionType'] not in MOVE_EVENTS|{63}:raise UnsupportedRule('Unimplemented event-value predicate: '+id)
 for t in e.get('target',[]):validate_target(t)
 if kind==9:
  if len(e.get('target',[]))!=1 or e['target'][0].get('unitSelect')!=4 or e['target'][0].get('battleSide')!=2:raise UnsupportedRule('ApplyEffect needs verified self targeting: '+id)
  if e.get('descriptiveTag'):raise UnsupportedRule('Persistent ApplyEffect tag lifetime: '+id)
 if kind!=9 and e.get('effectReference'):raise UnsupportedRule('Leaf effect has children: '+id)
 if kind==27 and len(set(e.get('param',[]))&{'VICTORY','DEFEAT','DRAW'})!=1:raise UnsupportedRule('Ambiguous battle resolution: '+id)
 if kind==27 and 'CONTEXTUAL_EXECUTE' not in e.get('param',[]) and 'CONTEXTUAL_SKIP' not in e.get('param',[]) and e.get('contextIndex'):raise UnsupportedRule('Ungated contextual resolution: '+id)
 for ref in e.get('effectReference',[]):
  if any(type(i)!=int or i<0 for i in ref.get('contextIndex',[])):raise UnsupportedRule('Invalid reference context: '+id)
  validate_effect(effects,ref['id'],path+(id,))

def handler_support(handler,effects):
 try:
  refs=handler.get('effectReferences') or [dict(id=id) for id in handler.get('effectRefs',[])]
  if not refs:raise UnsupportedRule('No handler effect graph')
  for ref in refs:
   if any(type(i)!=int or i<0 for i in ref.get('contextIndex',[])):raise UnsupportedRule('Invalid root context')
   validate_effect(effects,ref['id'])
  return dict(supported=True,component='offline event/query/resolution',error=None)
 except (UnsupportedRule,KeyError,ValueError,TypeError) as error:return dict(supported=False,component='offline event/query/resolution',error=str(error))

class RuleRuntime:
 def __init__(self,effects,units):
  self.effects=effects;self.units={u.id:u for u in units};self.bindings=[];self.outcome=None;self.trace=[];self._remaining=0
  if len(self.units)!=len(units):raise ValueError('Duplicate battle unit identifiers')
  if any(u.side not in ('player','opponent') for u in units):raise ValueError('Unknown battle side')

 def install(self,handler,owner):
  support=handler_support(handler,self.effects)
  if not support['supported']:raise UnsupportedRule(support['error'])
  if owner not in self.units:raise ValueError('Missing handler owner')
  self._remaining=1000;context=[]
  for ref in handler.get('effectReferences') or [dict(id=id) for id in handler['effectRefs']]:self._apply(ref['id'],owner,context,tuple(ref.get('contextIndex',[])))

 def dispatch(self,event_type,recipient=None,value='',selected=None):
  if recipient is None and event_type not in GLOBAL_EVENTS:raise ValueError('Unit event needs its native recipient')
  if recipient is not None and recipient not in self.units:raise ValueError('Unknown event recipient')
  self._remaining=1000
  # Snapshot prevents an effect registered during a dispatch firing immediately.
  for binding in list(self.bindings):
   if binding not in self.bindings or recipient is not None and binding.owner!=recipient:continue
   e=self.effects[binding.effect]
   if any(self._matches(c,event_type,value) for c in e.get('expirationCondition',[])):
    self.bindings.remove(binding);self.trace.append(dict(effect=binding.effect,action='expired',owner=binding.owner));continue
   if self.units[binding.owner].alive and any(self._matches(c,event_type,value) for c in e.get('triggerCondition',[])):
    self._apply(binding.effect,binding.owner,[],binding.indices,triggered=True,selected=selected)
  return self.outcome

 @staticmethod
 def _matches(condition,event_type,value):
  return condition['conditionType']==event_type and (not condition.get('conditionValue') or condition['conditionValue']==value)

 def _targets(self,e,owner,selected):
  output=[];source=self.units[owner]
  for t in e.get('target',[]):
   if t.get('unitSelect',1)==2 and selected not in self.units:raise UnsupportedRule('Selected target is required')
   if t.get('excludeSelectedTarget') and selected not in self.units:raise UnsupportedRule('Selected-target exclusion needs a target')
   pool=[source] if t.get('unitSelect',1)==4 else [self.units[selected]] if t.get('unitSelect',1)==2 else self.units.values()
   for u in pool:
    side=t.get('battleSide',1)
    if side==2 and u.side!=source.side or side==3 and u.side==source.side or side==4 and u.side!='player' or side==5 and u.side!='opponent':continue
    health=t.get('healthState',1);deployed=t.get('battleDeploymentState',1)
    if health==2 and not u.alive or health==3 and u.alive or deployed==2 and not u.deployed or deployed==3 and u.deployed:continue
    if t.get('excludeSelf') and u.id==owner or t.get('excludeSelectedTarget') and u.id==selected:continue
    criteria=[(c['categoryId'],bool(c.get('exclude'))) for key in ('category','requiredCategory') for c in (t.get(key) or {}).get('category',[])]
    if any((tag in u.categories)==exclude for tag,exclude in criteria):continue
    buffs=[(c['tag'],bool(c.get('exclude'))) for key in ('activeEffectTagCriteria','requiredActiveEffectTagCriteria') for c in t.get(key,[])]
    if any((tag in u.tags)==exclude for tag,exclude in buffs):continue
    if u.id not in output:output.append(u.id)
  return output

 def _apply(self,id,owner,context,indices=(),triggered=False,selected=None):
  self._remaining-=1
  if self._remaining<0:raise UnsupportedRule('Native effect dispatch limit')
  e=self.effects[id];indices=indices or tuple(e.get('contextIndex',[]));params=set(e.get('param',[]))
  if e.get('triggerCondition') and not triggered:
   binding=Binding(id,owner,indices)
   if binding not in self.bindings:self.bindings.append(binding)
   self.trace.append(dict(effect=id,action='registered',owner=owner));return
  if indices and any(i>=len(context) for i in indices):raise UnsupportedRule('Context result is not available: '+id)
  contribution=sum(sum(context[i].values()) for i in indices) if indices else sum(context[-1].values()) if context else 0
  if 'CONTEXTUAL_EXECUTE' in params and contribution==0 or 'CONTEXTUAL_SKIP' in params and contribution>0:
   context.append({});self.trace.append(dict(effect=id,action='context skipped',value=contribution));return
  kind=e['type']
  if kind==9:
   if owner not in self._targets(e,owner,selected):
    context.append({});self.trace.append(dict(effect=id,action='target predicate not met'));return
   for ref in e.get('effectReference',[]):self._apply(ref['id'],owner,context,tuple(ref.get('contextIndex',[])),selected=selected)
  elif kind==11:
   targets=self._targets(e,owner,selected);context.append({id:1 for id in targets});self.trace.append(dict(effect=id,action='count',value=len(targets),targets=targets))
  elif kind==27:
   outcome=next(p for p in params if p in ('VICTORY','DEFEAT','DRAW'))
   if self.outcome and self.outcome!=outcome:raise UnsupportedRule('Conflicting native battle outcomes')
   self.outcome=outcome;context.append({});self.trace.append(dict(effect=id,action='resolution',outcome=outcome))
