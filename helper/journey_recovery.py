"""Native speed-fill recovery arithmetic, without battle dispatch or RPCs.

Build0.41.1 RecoveryModule.ApplyToTarget13E6FA0, SPEED_FILL branch
13E7AEE..13E7D59. Native UnitSpeedFillMax1000 was read from GameConstants.
Resistance, modifier aggregation and condition/callback dispatch are separate.
"""
from dataclasses import dataclass
from journey_damage import f32

@dataclass(frozen=True)
class SpeedRecovery:
 before:float
 before_overflow:float
 requested:float
 after:float
 after_overflow:float
 actual:float
 intended_condition:int|None
 actual_condition:int|None

def speed_fill(current,overflow,*,additive=0,multiplier=0,context_value=0,context_multiplier=0,context_max_multiplier=False,modifier=1,maximum=1000):
 """Return native recovery values and protocol condition IDs.

 Integrators must call the SetSpeedFill callback after assigning ``after``
 but BEFORE assigning ``after_overflow``. Intended gain/remove conditions
 follow the overflow assignment. If actual is nonzero, the recent-recovery
 blackboard is updated before its actual gain/remove condition.

 The result-context value is actual. Intended gain may be positive when a
 full meter gains only overflow and actual is zero. Recovery at less than
 maximum replaces overflow with new fill; recovery at maximum adds only
 positive requested recovery to the old overflow.
 """
 if type(context_max_multiplier)!=bool:raise ValueError('Expected native context-max flag')
 current=f32(current);overflow=f32(overflow);maximum=f32(maximum)
 if maximum<=0:raise ValueError('Native speed-fill maximum must be positive')
 context=f32(f32(context_value)*f32(context_multiplier))
 if context_max_multiplier:context=f32(context*maximum)
 amount=f32(f32(f32(additive)+context)+f32(maximum*f32(multiplier)))
 requested=f32(f32(modifier)*amount)
 after=min(maximum,max(0.,f32(current+requested)))
 after_overflow=after if after<maximum else f32(overflow+max(0.,requested))
 actual=f32(after-current)
 intended_condition=65 if requested>0 else 66 if requested<0 else None
 actual_condition=68 if actual>0 else 69 if actual<0 else None
 return SpeedRecovery(current,overflow,requested,after,after_overflow,actual,intended_condition,actual_condition)
