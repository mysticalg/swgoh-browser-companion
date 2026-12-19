"""Project an explicit EnergyBonus receipt onto an existing native Energy.

There is no assumed player-level award table. Callers must decide whether the
receipt is additional to a returned Player record before applying it. Below
capacity, shifting the native full-at timestamp preserves the next regen tick;
only an actual excess above capacity becomes native overflow.
"""
import math
from protocol import decode,first,field,energy_snapshot


def _encode(record):return b''.join(field(tag,value) for tag,values in record.items() for value in values)


def disposition(before_player,returned_player,kind,amount,debit,before_time,now):
 """Reconcile two supplied receipt shapes; never guess an unreceipted grant.

 This is only used when the native Player explicitly advanced in level. A
 returned energy record may uniquely describe the known post-debit baseline
 or that baseline plus the explicit EnergyBonus. The overlap is ambiguous and
 must end the local run for its existing final snapshot.
 """
 if any(type(value) is not int or value<0 for value in (amount,debit)) or amount==0:raise ValueError('Invalid level-up energy receipt')
 if any(type(value) not in (int,float) or not math.isfinite(value) or value<0 for value in (before_time,now)) or now<before_time:
  raise ValueError('Invalid level-up energy receipt time')
 def record(player,at):
  matches=[raw for raw in player.get(4,[]) if first(decode(raw),1,1)==kind]
  if len(matches)!=1:raise ValueError('Missing or ambiguous level-up energy record')
  values=energy_snapshot(matches[0],at)
  if any(type(values[key]) is not int or values[key]<0 for key in ('maximum','overflow','fullAt','regenSeconds')) or values['maximum']<=0:
   raise ValueError('Malformed level-up energy record')
  return values
 before,returned=record(before_player,before_time),record(returned_player,now)
 if before['regenSeconds']!=returned['regenSeconds']:raise ValueError('Level-up energy regen rate changed')
 maximum_delta=returned['maximum']-before['maximum']
 baseline=before['current']-debit
 if maximum_delta<0 or baseline<0:raise ValueError('Level-up energy baseline is unavailable')
 regen=math.ceil((now-before_time)/before['regenSeconds']) if before['regenSeconds'] else 0
 # Only the explicit max increase and the elapsed native regen interval widen
 # the baseline; the receipt amount itself is never used as a tolerance.
 # Native current is maximum + overflow - missing: an explicit max increase
 # can raise an already-over-cap balance, while regeneration still cannot.
 high=max(baseline+maximum_delta,min(returned['maximum'],baseline+maximum_delta+regen))
 pre=baseline<=returned['current']<=high
 post=baseline+amount<=returned['current']<=high+amount
 if pre==post:raise ValueError('Level-up energy receipt is ambiguous' if pre else 'Level-up energy receipt does not match returned player energy')
 return 'apply' if pre else 'included'


def credit(player,kind,amount,now):
 """Add a validated receipted credit in-place; malformed inputs stay untouched."""
 if type(kind) is not int or kind<=0 or type(amount) is not int or not 0<=amount<=100000:
  raise ValueError('Invalid native energy credit')
 if type(now) not in (int,float) or not math.isfinite(now) or now<0:raise ValueError('Invalid native energy credit time')
 if amount==0:return
 rows=player.get(4,[]);matches=[(index,decode(raw)) for index,raw in enumerate(rows) if first(decode(raw),1,1)==kind]
 if len(matches)!=1:raise ValueError('Missing or ambiguous native energy record')
 index,energy=matches[0];maximum=first(energy,3);overflow=first(energy,6);full_at=first(energy,2);rate=first(energy,4)
 if any(type(value) is not int or value<0 for value in (maximum,overflow,full_at,rate)) or maximum<=0:
  raise ValueError('Malformed native energy credit record')
 if full_at>now and rate==0:raise ValueError('Native energy regen rate is unavailable')
 missing=math.ceil(max(0,full_at-now)/rate) if rate else 0
 current=maximum+overflow-missing
 if current<0:raise ValueError('Native energy credit baseline is negative')
 total=current+amount
 if total>=maximum:
  energy[6]=[total-maximum]
  energy[2]=[min(full_at,int(now))]
 else:
  energy[6]=[0]
  energy[2]=[full_at-(overflow+amount)*rate]
  if energy[2][0]<=now:raise ValueError('Native energy credit regen phase is unavailable')
 changed=list(rows);changed[index]=_encode(energy);player[4]=changed
