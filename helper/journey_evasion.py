"""Native ability evasion math, module-selection draws and ordered cache pass.

Target qualification is an input, not reconstructed here. Callbacks are required
to let the owning combat runtime execute native pre/post conditions. This does
not establish complete ability, turn or encounter random-stream alignment.
"""
from dataclasses import dataclass,field
from journey_damage import f32

BUILD_0411={family:dict(rating_mod=1200.0,level_min=0.0,level_max=0.0,per_level=0.0,base_chance=f32(.02)) for family in ('physical','special')}
BYPASS_CATEGORY_0411='cannot_evade'


def evasion_chance(rating,negate,percent,negate_percent,target_level,attacker_level,*,rating_mod,level_min,level_max,per_level,base_chance):
 """CheckTargetEvasion18D40B7..18D4312, using native query values."""
 if any(type(n)!=int or not 1<=n<=85 for n in (target_level,attacker_level)):raise ValueError('Unknown native unit level')
 divisor=f32(rating_mod)
 if divisor<=0:raise ValueError('Native evasion rating divisor must be positive')
 lower=f32(level_min);upper=f32(level_max)
 if lower>upper:raise ValueError('Native evasion level bounds are reversed')
 level=min(upper,max(lower,f32(f32(target_level-attacker_level)*f32(per_level))))
 value=f32(f32(f32(rating)-f32(negate))/divisor)
 value=f32(value+f32(f32(percent)-f32(negate_percent)))
 return f32(f32(value+level)+f32(base_chance))


def evasion_roll(chance,roll):
 if type(roll)!=int or not 0<=roll<100:raise ValueError('Expected native nextInt(100) result')
 return f32(f32(chance)*100.0)>roll


def unit_evasion_chance(attacker,target,apply_type,constants):
 """Protocol apply types1=unavoidable,2=physical,3=special."""
 if apply_type==1:return None
 if apply_type not in (2,3):raise ValueError('Unknown protocol application type')
 rating,negate,percent,negate_percent=(12,37,19,33) if apply_type==2 else (13,38,20,34)
 family='physical' if apply_type==2 else 'special'
 return evasion_chance(target.stat(rating),attacker.stat(negate),target.stat(percent),attacker.stat(negate_percent),target.level,attacker.level,**constants[family])


def evasion_decision(attacker,target,apply_type,rng,*,allied,bypass_category,alive,stunned,fled,constants):
 for flag in (allied,bypass_category,alive,stunned,fled):
  if type(flag)!=bool:raise ValueError('Native evasion gate must be an explicit boolean')
 if apply_type not in (1,2,3):raise ValueError('Unknown protocol application type')
 if allied or bypass_category or not alive or stunned or fled or apply_type==1:return False
 return evasion_roll(unit_evasion_chance(attacker,target,apply_type,constants),rng.next_int(100))


def module_selection_rolls(module_ids,rng):
 """Ability18D3AD0 list order; module13DF420 always consumes next(32)."""
 return [(id,rng.next(32)) for id in module_ids]


@dataclass
class TargetingResult:
 affected:list=field(default_factory=list)
 by_type:dict=field(default_factory=dict)
 type_order:list=field(default_factory=list)
 def __post_init__(self):
  if not self.type_order:self.type_order=list(self.by_type)
 def add(self,targets,apply_type):
  if apply_type not in (1,2,3):raise ValueError('Unknown application type in native targeting result')
  if apply_type not in self.by_type:
   self.by_type[apply_type]=[];self.type_order.append(apply_type)
  for target in targets:
   if target not in self.affected:self.affected.append(target)
   if target not in self.by_type[apply_type]:self.by_type[apply_type].append(target)
 @classmethod
 def combine(cls,first,second):
  """CombineResultsF99E50 visits first result's typed lists, then second's.

  Reconstructs the union from typed lists, not from either input's global
  affected order. Empty apply-type keys retain their insertion position.
  """
  result=cls()
  for source in (first,second):
   if set(source.type_order)!=set(source.by_type) or len(source.type_order)!=len(source.by_type):raise ValueError('Native apply-type key order is unknown')
   for kind in source.type_order:result.add(source.by_type[kind],kind)
  return result


@dataclass
class EvasionCache:
 passed:dict
 evading:dict


def evasion_prepass(owner,result,module_types,*,check,allow_chance_mechanics,emit,ability_tags=()):
 """RollTargetEvasion18D3060 list/phase ordering with native callbacks.

 check(target_id,protocol_apply_type) executes the actual decision and RNG.
 emit(kind,recipient,associate,tags) executes condition callbacks synchronously.
 Passed masks use native bit positions0..2. Evasion caches are rebuilt for
 every pass; repeated modules do not reroll or repeat DODGEDPOST for a target.
 """
 if type(allow_chance_mechanics)!=bool:raise ValueError('Native chance-mechanics gate is unknown')
 if len(result.affected)!=len(set(result.affected)):raise ValueError('Native affected-unit list must be unique')
 if any(t not in result.affected for rows in result.by_type.values() for t in rows):raise ValueError('Native apply-type target is missing from affected union')
 if any(kind not in (1,2,3) for kind in module_types):raise ValueError('Unknown native module application type')
 emit(42,owner,None,())
 passed={}
 for target in result.affected:
  emit(43,target,owner,tuple(ability_tags));mask=0
  for kind in (1,2,3):
   if not allow_chance_mechanics or not check(target,kind):mask|=1<<(kind-1)
  passed[target]=mask
  emit(45,target,owner,tuple(ability_tags))
 evading={1:[],2:[],3:[]};reported=set()
 for kind in module_types:
  for target in result.by_type.get(kind,()):
   if passed[target]&(1<<(kind-1)):continue
   if target not in evading[kind]:evading[kind].append(target)
   if target not in reported:
    reported.add(target);emit(61,target,None,tuple(ability_tags))
 emit(44,owner,None,tuple(ability_tags))
 return EvasionCache(passed,evading)
