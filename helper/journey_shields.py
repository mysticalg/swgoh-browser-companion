"""Native ordinary shield pools from build0.41.1, without battle transport.

BattleUnitShieldController AddShield1D7B9B0, RemoveShield1D7BA90,
UpdateShield1D7BD40 and UpdateBonusShields1D7BDF0. Trackers retain object
identity. Depletion removes a pool before invoking the tracker callback.
"""
from dataclasses import dataclass,field

class UnsupportedShield(ValueError):pass

def i32(value):return (value+(1<<31))%(1<<32)-(1<<31)

def integer(value):
 if type(value)!=int or not -(1<<31)<=value<1<<31:raise UnsupportedShield('Native signed32 shield value is required')
 return value

def validate_generated_pools(unit):
 """Admit only bonus pools created by executed persistent-effect grants."""
 pools=getattr(unit,'bonus_shields',[])
 if type(pools)!=list:raise UnsupportedShield('Actual generated bonus-shield list is required')
 for shield in pools:
  if not isinstance(shield,Shield):raise UnsupportedShield('Unknown native bonus-shield entry')
  integer(shield.amount);integer(shield.maximum)
  if not 0<=shield.amount<=shield.maximum:raise UnsupportedShield('Native bonus-shield balance is inconsistent')
  tracker=shield.tracker
  if getattr(tracker,'kind',None)!=18 or not any(effect is tracker for effect in getattr(unit,'effects',[])):
   raise UnsupportedShield('Bonus-shield tracker is absent from the executed persistent state')

@dataclass
class Shield:
 tracker:object
 amount:int
 maximum:int

@dataclass
class ShieldPool:
 permanent:int=0
 shields:list=field(default_factory=list)

 def add(self,tracker,amount):
  integer(amount)
  if tracker is None or amount<0:raise UnsupportedShield('A tracker and nonnegative native shield grant are required')
  self.shields.append(Shield(tracker,amount,amount))

 def remove(self,tracker):
  # The native loop removes the first reference-identical tracker only.
  for index,shield in enumerate(self.shields):
   if shield.tracker is tracker:
    self.shields.pop(index);return

 @property
 def bonus(self):
  result=0
  for shield in self.shields:result=i32(result+shield.amount)
  return result

 @property
 def maximum_bonus(self):
  result=0
  for shield in self.shields:result=i32(result+shield.maximum)
  return result

 def update_bonus(self,delta,on_depleted):
  integer(delta);index=0;steps=0
  while delta and index<len(self.shields):
   steps+=1
   if steps>4096:raise UnsupportedShield('Shield depletion callback did not settle')
   shield=self.shields[index];before=shield.amount
   shield.amount=max(0,min(shield.maximum,i32(before+delta)))
   if shield.amount:index+=1
   else:
    self.shields.pop(index)
    on_depleted(shield.tracker)
   delta=i32(delta+i32(before-shield.amount))
  return delta

 def update(self,delta,maximum_permanent,*,skip_bonus_on_loss=False,on_depleted=lambda tracker:None):
  integer(delta);integer(maximum_permanent);integer(self.permanent)
  if maximum_permanent<0 or type(skip_bonus_on_loss)!=bool:raise UnsupportedShield('Invalid native shield update profile')
  if delta<0:
   if not skip_bonus_on_loss:delta=self.update_bonus(delta,on_depleted)
   self.permanent=max(0,i32(self.permanent+delta))
  elif delta>0:
   after=max(0,min(maximum_permanent,i32(self.permanent+delta)))
   remainder=i32(delta-i32(after-self.permanent))
   self.permanent=after
   self.update_bonus(remainder,on_depleted)

class UnitShieldPool(ShieldPool):
 """Bind native shield writes to the current combat unit during callbacks."""
 def __init__(self,unit):self.unit=unit
 @property
 def permanent(self):return self.unit.protection
 @permanent.setter
 def permanent(self,value):self.unit.protection=value
 @property
 def shields(self):return self.unit.bonus_shields
