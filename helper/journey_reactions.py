"""Native counter gating/target priority; derived or supplied pools/decisions.

ApplyAttackDamage1C497D6..1C499D8, GetValidTargets1C32BF0, counter FSM19B1F70.
No network or RNG ownership. Pool validity is separate from automatic AI.
"""
from dataclasses import dataclass,field
from journey_damage import f32
from journey_clock import approximately
from journey_target_selection import highest_priority

def stunned(unit):return any(p.kind==3 for p in unit.effects) or 'paralysis_debuff' in unit.tags

def eligible(*,window,can_counter,actor,source,target):
 return bool(window and can_counter and source.id==actor and target.alive and not target.fled and not stunned(target) and not (source.stat(59)<0 and not approximately(source.stat(59),0)))

def passed(chance,roll):
 if type(roll)!=int or not 0<=roll<100:raise ValueError('Counter roll must be a native integer from0 to99')
 return f32(f32(chance)*f32(100))>roll

def targets(units,pool,preferred,*,native_pool=False):
 # The input is already filtered by the native targeting tactic. Preserve its
 # order and approximately-equal highest taunt values, including negative
 # stealth values when every eligible target is stealthed.
 rows=[units[id] for id in pool if native_pool or units[id].alive and not units[id].fled and units[id].deployed]
 #GetValidTargets1C32BF0 uses absolute CB0ED0 tolerance, not Mathf's
 #relative Approximately used by the distinct counter-eligibility leaf.
 output=[u.id for u in highest_priority(rows,lambda u,stat:u.stat(stat))]
 return [preferred] if preferred in output else output

@dataclass
class CounterFrame:
 actor:str
 pools:dict
 order:list
 window:bool=True
 queued:dict=field(default_factory=dict)
 targeting:object|None=None
