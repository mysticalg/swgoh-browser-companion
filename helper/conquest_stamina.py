"""ConquestUnitStaminaDO recovery from held timestamps and native settings.

GetInitialData/GetUnitStamina return stored values, not the currently recovered
percentage. The current native metadata supplies 1 point per 1800 seconds.
Positive pass reductions are conservatively left at the unboosted interval;
this may wait longer, but cannot invent additional stamina or spend beyond it.
"""
from protocol import decode,first,text
from free_rewards import seconds
from coliseum_settings import field_name,_int32
from conquest_loadout import DATA

def settings(initial):
 recovery=DATA.get('recovery') or {};amount=recovery.get('amount');duration=recovery.get('seconds')
 if type(amount) is not int or type(duration) is not int:return None
 values=dict(ConquestStaminaRecoveryAmount=amount,ConquestStaminaRecoveryDurationInSeconds=duration)
 for raw in initial.get(4,[]):
  entry=decode(raw);name=field_name(text(entry,1))
  if name in values:values[name]=_int32(text(entry,2),name)
 amount=values['ConquestStaminaRecoveryAmount'];duration=values['ConquestStaminaRecoveryDurationInSeconds']
 return (amount,duration) if 0<amount<=100 and 0<duration<86400 else None

def remaining(row,now,recovery):
 value=first(row,2);updated=seconds(first(row,4))
 if type(value) is not int or not 0<=value<=100:raise ValueError('Native Conquest stamina is outside its supported range')
 if not recovery or type(now) not in (int,float) or updated<=0 or now<=updated:return value
 amount,duration=recovery;steps=int((now-updated)//duration)
 return min(100,value+steps*amount)

def current(initial,now):
 c=decode(first(initial,71,b''))
 if not c.get(14):return {}
 recovery=settings(initial)
 return {text(row,1):remaining(row,now,recovery) for raw in c.get(14,[]) for row in [decode(raw)] if text(row,1)}
