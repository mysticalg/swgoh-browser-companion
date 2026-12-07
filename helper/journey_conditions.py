"""Native0.41.1 condition state: count, typed tag/category and full-turn events.

ConditionStatus ctor1847B00, IsMatch1847B70, IsMet1848290, Reset18482C0.
Protocol enums throughout. Full battle dispatch/priority integration is separate.
"""
from dataclasses import dataclass,field
import re
from journey_damage import f32

DEFAULT_PRIORITY=100000 # GameConstants5B0/5B4, original client read
VALID_TYPES=(set(range(1,81))|set(range(83,106)))-{6}
class UnsupportedCondition(ValueError):pass

def int32(text):
 value=text.strip()
 if not re.fullmatch(r'[+-]?[0-9]+',value):return None
 number=int(value)
 return number if -(1<<31)<=number<1<<31 else None

@dataclass(frozen=True)
class Event:
 kind:int
 tags:tuple|None=None
 categories:frozenset=field(default_factory=frozenset)
 before:int|None=None
 after:int|None=None
 maximum:int|None=None
 directed:bool=False

@dataclass
class Status:
 row:dict
 count:int=0
 reported:bool=False
 start_armed:bool=False
 chance_met:bool|None=None
 def __post_init__(self):
  if type(self.row.get('conditionType'))!=int or self.row['conditionType'] not in VALID_TYPES:raise UnsupportedCondition('Unknown native condition type')
  self.kind=self.row['conditionType'];self.value=self.row.get('conditionValue','')
  if not isinstance(self.value,str):raise UnsupportedCondition('Native condition value must be text')
  self.threshold=int32(self.value);self.is_count=self.threshold is not None
  if self.threshold is None:self.threshold=1
  priority=self.row.get('priority',0)
  if type(priority)!=int or not -(1<<31)<=priority<1<<31:raise UnsupportedCondition('Invalid native condition priority')
  self.priority=priority or DEFAULT_PRIORITY
 def reset(self,chance_roll=None):
  self.reported=False;self.count=0
  # Native Reset does not clear the full-turn start latch.
  if self.kind==5:
   if type(chance_roll)!=int or not 0<=chance_roll<100:raise UnsupportedCondition('Chance condition needs its native RNG roll')
   chance=int32(self.value)
   if chance is None:raise UnsupportedCondition('Invalid chance-condition integer')
   self.chance_met=chance>chance_roll
 def matches(self,event):
  if self.kind==49:
   if event.kind==25:self.start_armed=True
   elif event.kind==32 and self.start_armed:self.start_armed=False;return True
  if self.kind!=event.kind:return False
  if self.is_count or not self.value:return True
  if event.directed and self.value in event.categories:return True
  if event.tags is not None:return self.value in event.tags
  if event.kind in (26,27):
   if None in (event.before,event.after,event.maximum) or event.maximum<=0:raise UnsupportedCondition('Health crossing needs explicit before/after/max pools')
   try:value=f32(self.value)
   except (ValueError,OverflowError):return False
   before=f32(f32(event.before)/f32(event.maximum));after=f32(f32(event.after)/f32(event.maximum))
   return before<value<after if event.kind==27 else after<value<before
  return self.value in event.categories
 def met(self):
  if self.kind==5:
   if self.chance_met is None:raise UnsupportedCondition('Chance condition was not rolled')
   return self.chance_met
  return self.count>=self.threshold
 def consume(self,event):
  if not self.matches(event):return False
  self.count=((self.count+1+(1<<31))%(1<<32))-(1<<31)
  if not self.reported and self.met():self.reported=True;return True
  return False
