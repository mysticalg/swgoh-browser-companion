"""Restricted 0.41.1 numeric persistent-effect rules, independent of combat IO.

Native GetAffectedAmount 1AEBD30/callback1AF1D90 and taunt reducer1AEC1C0.
Amounts are captured on application; instances retain separate lifetimes.
"""
from journey_damage import f32

DEFAULT_LINE='ability-stacking-line'
UNIQUE_LINE='unique-stacking-line'
DISTINCT_LINE='distinct-stacking-line'

def numeric_flags(stat,add,multiplier,params):
 """Factory1057150/10572D0, restricted to supported MODIFY_STAT inputs.

 Definition amounts are decimal integers scaled by1e4: a nonzero amount is
 outside native Approximately(value,0)'s tiny zero neighborhood. Contextual
 modifiers are not accepted by the combat preflight yet.
 """
 if 'FORCE_BUFF' in params:return True,False
 if 'FORCE_DEBUFF' in params:return False,True
 positive=stat==59 or (multiplier if multiplier else add)>0
 return positive,not positive

def numeric_amount(base,add,multiplier):
 return f32(f32(f32(base)*f32(multiplier))+f32(add))

def _taunt(current,value):
 # A positive taunt wins over negative suppression; otherwise keep the most
 # negative value. This differs from ordinary additive stat contributions.
 if value>0:return max(current,value)
 return current if current>0 else min(current,value)

def contribution(effects,stat):
 buffs={};debuffs={}
 for p in effects:
  if p.kind!=8 or p.stat!=stat:continue
  if p.numeric_amount is None or p.is_buff is None or p.is_debuff is None:raise ValueError('Uninitialized native numeric effect')
  value=f32(p.numeric_amount);table=buffs if p.is_buff else debuffs if p.is_debuff else None
  if table is None:continue
  if p.stacking_line not in table:table[p.stacking_line]=value
  elif p.is_buff:table[p.stacking_line]=_taunt(table[p.stacking_line],value) if stat==59 else max(table[p.stacking_line],value)
  else:table[p.stacking_line]=min(table[p.stacking_line],value)
 if stat==59:
  # Native's taunt branch is entered only when its buff dictionary is nonempty.
  if not buffs:return 0.0
  value=0.0
  for v in (*buffs.values(),*debuffs.values()):value=_taunt(value,v)
  return value
 value=0.0
 for v in (*buffs.values(),*debuffs.values()):value=f32(value+v)
 return value
