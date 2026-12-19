"""Source-backed ability cooldown recovery and queries, build0.41.1. No account calls.

RecoveryModule.ApplyToTarget13E7407..7956 copies specials then only uniques
tagged uniqueability_cooldown, filters using actual affected tags, applies
rounded/clamped deltas and returns the accumulated ACTUAL counter changes.
"""
from dataclasses import dataclass
import math
from journey_damage import f32
import journey_turns as turns


class UnsupportedCooldownRecovery(ValueError):pass


@dataclass(frozen=True)
class CooldownContext:
 id:str
 kind:str
 maximum:int
 counter:int
 tags:tuple

 def validate(self):
  if type(self.id)!=str or not self.id or self.kind not in ('special','unique'):raise UnsupportedCooldownRecovery('Actual special/unique context identity is required')
  if type(self.tags)!=tuple or any(type(tag)!=str or not tag for tag in self.tags):raise UnsupportedCooldownRecovery('Actual ordered ability descriptive tags are required')
  try:turns.cooldown(self.counter,self.maximum)
  except turns.UnsupportedTurn as error:raise UnsupportedCooldownRecovery(str(error)) from error


@dataclass(frozen=True)
class CooldownChange:
 id:str
 before:int
 after:int
 requested:int


@dataclass(frozen=True)
class CooldownResult:
 changes:tuple
 context_result:float
 decreased:bool


def _single(value):
 try:value=f32(value)
 except (ValueError,TypeError,OverflowError) as error:raise UnsupportedCooldownRecovery('Actual finite recovery coefficient is required') from error
 if not math.isfinite(value):raise UnsupportedCooldownRecovery('Nonfinite cooldown recovery is not admitted')
 return value


def round_away_int(value):
 #13E77C2 -> CB1B30 -> CBF1A0 -> Math.Round(double,0,mode1).
 value=_single(value)
 rounded=math.floor(value+.5) if value>=0 else math.ceil(value-.5)
 return rounded if -(1<<31)<=rounded<(1<<31) else -(1<<31)


def recover(contexts,*,additive,multiplier,context_value,context_multiplier,
            context_max_multiplier,modifier,filter_by_tag,affected_tags):
 if type(contexts)!=tuple:raise UnsupportedCooldownRecovery('Actual ordered ability contexts are required')
 if any(type(flag)!=bool for flag in (context_max_multiplier,filter_by_tag)):raise UnsupportedCooldownRecovery('Actual native recovery flags are required')
 if type(affected_tags)!=tuple or any(type(tag)!=str or not tag for tag in affected_tags):raise UnsupportedCooldownRecovery('Actual affected-tag list is required')
 for row in contexts:
  if not isinstance(row,CooldownContext):raise UnsupportedCooldownRecovery('Actual native cooldown context is required')
  row.validate()
 # Native list starts with every special; only tagged uniques are appended.
 candidates=[row for kind in ('special','unique') for row in contexts if row.kind==kind and (kind=='special' or 'uniqueability_cooldown' in row.tags)]
 additive,multiplier,context_value,context_multiplier,modifier=map(_single,(additive,multiplier,context_value,context_multiplier,modifier))
 contextual=_single(context_value*context_multiplier);total=0.0;decreased=True;changes=[]
 for row in candidates:
  if filter_by_tag and not any(tag in row.tags for tag in affected_tags):continue
  term=_single(contextual*row.maximum) if context_max_multiplier else contextual
  requested=round_away_int(_single(_single(_single(row.maximum*multiplier)+additive)+term)*modifier)
  after=turns.cooldown(turns.int32(row.counter+requested),row.maximum)
  total=_single(total+_single(_single(after)-_single(row.counter)))
  decreased=requested<0
  changes.append(CooldownChange(row.id,row.counter,after,requested))
 return CooldownResult(tuple(changes),total,decreased)


def query(contexts,affected_tags):
 """QueryCooldown13E3FB0 + GetAbilityCooldownByDescriptiveTag1C52A00.

 Each affected tag independently sums signed32 counters across ALL specials
 then ALL uniques (no uniqueability_cooldown filter). Each per-tag integer is
 converted to float32 and accumulated in tag order by the query module.
 Excluded-tag metadata is not inspected by this native string lookup.
 """
 if type(contexts)!=tuple or type(affected_tags)!=tuple:raise UnsupportedCooldownRecovery('Actual ordered cooldown contexts and affected tags are required')
 if any(type(tag)!=str or not tag for tag in affected_tags):raise UnsupportedCooldownRecovery('Actual nonempty affected tag strings are required')
 for row in contexts:
  if not isinstance(row,CooldownContext):raise UnsupportedCooldownRecovery('Actual special/unique cooldown context is required')
  row.validate()
 result=0.0
 for tag in affected_tags:
  total=0
  for kind in ('special','unique'):
   for row in contexts:
    if row.kind==kind and tag in row.tags:total=turns.int32(total+row.counter)
  result=f32(result+f32(total))
 return result
