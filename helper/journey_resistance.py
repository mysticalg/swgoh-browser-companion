"""Native0.41.1 effect chance/resistance math with explicit random stream.

This module does not select targets, run an encounter or submit quest results.
The caller must preserve native graph order: all effect chance draws precede
the persistent module's per-passed-target resistance/application loop.
"""
from journey_damage import f32

# Read-only GameConstants capture, validated against the original native fields.
BUILD_0411=dict(base_chance=f32(.15),level_min=0.0,level_max=f32(.3),per_level=f32(.05))


def resistance_chance(tenacity,potency,target_level,attacker_level,*,base_chance,level_min,level_max,per_level):
 """Unit.ProcessResistance1C4F2D8..1C4F3D4, before nextInt(100).

 Native adds base resistance AFTER clamping the stat/level term to zero;
 there is no final upper cap. Inputs are native query stats, not UI totals.
 """
 for level in (target_level,attacker_level):
  if type(level)!=int or not 1<=level<=85:raise ValueError('Native unit levels must be integers in1..85')
 lower=f32(level_min);upper=f32(level_max)
 if lower>upper:raise ValueError('Native level resistance bounds are reversed')
 level=f32(f32(target_level-attacker_level)*f32(per_level))
 level=min(upper,max(lower,level))
 value=f32(f32(f32(tenacity)-f32(potency))+level)
 return f32(max(0.0,value)+f32(base_chance))


def resisted_roll(chance,roll):
 """Strict source comparison1C4F428..1C4F43F."""
 if type(roll)!=int or not 0<=roll<100:raise ValueError('Expected native nextInt(100) result')
 return f32(f32(chance)*100.0)>roll


def failed_chance_roll(chance,rng):
 """FailedChanceRoll13DF480 always draws, including chance0 and chance100."""
 if type(chance)!=int or not 0<=chance<=100:raise ValueError('Expected native effect chance0..100')
 return rng.next_int(100)>=chance


def unit_resistance_chance(attacker,target,constants):
 return resistance_chance(target.stat(18),attacker.stat(17),target.level,attacker.level,**constants)


def resistance_decision(attacker,target,rng,*,allow_chance_mechanics,allied,is_buff,unresistable,constants):
 """Verified bypasses consume no resistance draw.

 'allied' means membership in the target controller's actual ally/main and
 ally-reinforcement lists, not an inferred ownership label. Call only after
 this target passed its already-drawn effect chance flag.
 """
 for value in (allow_chance_mechanics,allied,is_buff,unresistable):
  if type(value)!=bool:raise ValueError('Native resistance gate must be an explicit boolean')
 if is_buff or unresistable or not allow_chance_mechanics or allied:return False
 return resisted_roll(unit_resistance_chance(attacker,target,constants),rng.next_int(100))
