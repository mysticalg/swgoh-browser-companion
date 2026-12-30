"""Native daily energy windows, evaluated in the player's own timezone."""
import math
from protocol import decode,first

NAMES={1:'Regular',3:'Fleet',5:'Cantina',6:'Mod'}


def seconds(value):
 return int(value)/1000 if int(value)>10**12 else int(value)


def player(initial):
 return decode(first(initial,2,b''))


def claims(initial):
 return {first(decode(raw),1,1):seconds(first(decode(raw),2)) for raw in player(initial).get(34,[])}


def requirement_met(requirement,level):
 if requirement is None:return True
 if not isinstance(requirement,dict) or requirement.get('evalType')!=1:return False
 items=requirement.get('requirementItem')
 if not isinstance(items,list) or not items:return False
 for item in items:
  if not isinstance(item,dict) or item.get('type') not in (20,33):return False
  if item.get('id') or item.get('negate') or item.get('rosterUnitType',0)!=0 or str(item.get('dateParam','0'))!='0':return False
  value=item.get('value')
  if type(value) is not int or value<0:return False
  if item['type']==20 and level<value or item['type']==33 and level>value:return False
 return True


def windows(initial,definitions,now):
 """Unclaimed current and next-day windows; no RPCs or host-timezone guesses."""
 p=player(initial);offset=first(p,23);offset=(offset>>1)^-(offset&1)
 if not -24*60<offset<24*60:return []
 day=math.floor((now+offset*60)/86400)*86400-offset*60
 owned={first(decode(raw),1,1) for raw in p.get(4,[])};last=claims(initial);rows=[]
 for definition in definitions:
  kind=definition.get('energyType')
  if kind not in NAMES or kind not in owned or not requirement_met(definition.get('showRequirement'),first(p,3)):continue
  for instance in definition.get('instance',[]):
   if instance.get('type')!=1:continue
   hour=instance.get('start');duration=instance.get('duration');amount=instance.get('amount')
   if any(type(v) not in (int,float) or not math.isfinite(v) for v in (hour,duration)) or not 0<=hour<24 or not 0<duration<=24 or type(amount) is not int or amount<=0:continue
   # Include yesterday to handle a native window spanning local midnight.
   for shift in (-86400,0,86400):
    start=int(day+shift+hour*3600);end=int(start+duration*3600)
    if end<=now or last.get(kind,0)>=start:continue
    rows.append(dict(key=f'energy:{kind}:{start}',type=kind,start=start,end=end,amount=amount,name=NAMES[kind]))
 return sorted(rows,key=lambda row:(max(now,row['start']),row['start'],row['type']))


def confirmed(initial,key):
 try:
  prefix,kind,start=key.split(':');kind=int(kind);start=int(start)
 except (ValueError,AttributeError):return False
 return prefix=='energy' and claims(initial).get(kind,0)>=start
