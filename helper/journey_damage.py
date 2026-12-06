"""Offline native damage scalars, not an ability executor or win reporter.

0.41.1 BattleEffectControllerDamageModule.ProcessMitigation 0x13DB330 and
ProcessCritDamage 0x13DB210. Constants read from the signed-in native client.
Inputs are explicit native query values, not UI values with base chances added.
"""
import math,struct

def f32(value):
 value=float(value)
 if not math.isfinite(value):raise ValueError('A finite native damage input is required')
 return struct.unpack('<f',struct.pack('<f',value))[0]

def mitigation(damage_type,attacker_level,defense_rating=0,flat_penetration=0,target_percent_penetration=0,combat_type=1):
 """Return the remaining fraction; both enums are PROTOCOL values.

 Damage type1=unmitigable,2=physical,3=special; combat type1=character,2=ship.

 Native uses attacker level, and ships use level+60 and rating multiplier5.
 Characters use rating multiplier7.5. Target-percent penetration is combined
 with flat penetration before clamping; it is not a damage bonus.
 """
 if damage_type not in (1,2,3) or combat_type not in (1,2):raise ValueError('Unknown protocol damage/combat type')
 if type(attacker_level)!=int or not 1<=attacker_level<=85:raise ValueError('Unknown attacker level')
 armor=f32(defense_rating);flat=f32(flat_penetration);percent=f32(target_percent_penetration)
 if damage_type==1:return 1.0
 penetration=max(0.0,f32(f32(percent*armor)+flat))
 effective=max(0.0,f32(armor-penetration))
 level=attacker_level+(60 if combat_type==2 else 0)
 denominator=f32(f32(level*(5 if combat_type==2 else 7.5))+effective)
 reduction=min(f32(effective/denominator),f32(.9))
 return f32(1-reduction)

def critical_multiplier(attacker_bonus=0,defender_negate=0):
 """Native stat16 bonus minus stat17 negate + base1.5, clamped at1.

 Internal negate17 is protocol62; protocol17 is potency. Passing the displayed
 150% as attacker_bonus would apply the native base twice.
 """
 bonus=f32(attacker_bonus);negate=f32(defender_negate)
 return max(1.0,f32(f32(f32(bonus-negate)+f32(1.5))-f32(0)))
