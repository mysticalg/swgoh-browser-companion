"""Restricted 0.41.1 numeric persistent-effect rules, independent of combat IO.

Native GetAffectedAmount 1AEBD30/callback1AF1D90 and taunt reducer1AEC1C0.
Amounts are captured on application; instances retain separate lifetimes.
"""
from journey_damage import f32
from journey_native_stats import ALIASES,PERCENT,_round

DEFAULT_LINE='ability-stacking-line'
UNIQUE_LINE='unique-stacking-line'
DISTINCT_LINE='distinct-stacking-line'

def fixed_persistent_is_buff(kind,params):
 """IsPersistentBuff1057150: admitted fixed persistent native cases.

 Protocol kinds3/4/9 default false; immunity6 defaults true. FORCE_BUFF wins when both flags exist;
 this is the buff flag for resistance bypass, not an inferred debuff flag.
 """
 if type(kind) is not int or kind not in (3,4,6,9):raise ValueError('Native fixed persistent buff classification is unavailable')
 if 'FORCE_BUFF' in params:return True
 if 'FORCE_DEBUFF' in params:return False
 return kind==6

def numeric_flags(stat,add,multiplier,params,context_multiplier=0):
 """Factory1057150/10572D0, restricted to supported MODIFY_STAT inputs.

 Definition amounts are decimal integers scaled by1e4: a nonzero amount is
 outside native Approximately(value,0)'s tiny zero neighborhood. Classification
 uses definition coefficients in order, not the resulting contextual amount.
 """
 if 'FORCE_BUFF' in params:return True,False
 if 'FORCE_DEBUFF' in params:return False,True
 positive=stat==59 or (multiplier if multiplier else context_multiplier if context_multiplier else add)>0
 return positive,not positive

def numeric_amount(base,add,multiplier):
 return f32(f32(f32(base)*f32(multiplier))+f32(add))

def contextual_amount(base,add,multiplier,context,context_multiplier,scale_initial=False):
 value=f32(f32(context)*f32(context_multiplier))
 if scale_initial:value=f32(value*f32(base))
 return f32(numeric_amount(base,add,multiplier)+value)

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

def query(initial,effects,stat):
 """Cached pre-effect query plus current contributions (native103D310).

 Armor8 and suppression9 use the cached defensive rating plus their active
 direct/alias/percentage contributions. Active core/mastery modifiers remain
 outside the admitted effect parameters. Initial aliases/percent modifiers are already in the cache;
 adding their initial values again would double-count roster modifiers.
 """
 direct=contribution(effects,stat);alias=contribution(effects,ALIASES[stat]) if stat in ALIASES else 0.0
 percent=0.0
 if stat in PERCENT:
  key=PERCENT[stat];percent=contribution(effects,key)
  if key in ALIASES:percent=f32(percent+contribution(effects,ALIASES[key]))
 base=f32(initial.get(str(stat),0))
 if not (direct or alias or percent):return base
 value=f32(f32(base+direct)+alias)
 value=f32(value*f32(f32(1)+percent))
 # Native103DD1E..103DD90 clamps health/offense to1 and protection to0
 # after contributions and compounding, before integer/decimal rounding.
 if stat in (1,6,7):value=max(1.0,value)
 if stat==28:value=max(0.0,value)
 return _round(stat,value)
