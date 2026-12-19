"""Offline native speed selection math, not turn/encounter execution.

Build0.41.1: DetermineTicksToNextAttack1D831C0, candidate selection1D839B0,
ProcessUnitsSpeed1D82620, AdvanceUnitSpeedFill1D83E90, SetSpeedFill1C51FF0.
UnitSpeedFillMax=1000 was read from a verified GameConstants instance.

Priority source spans from the same pinned GameAssembly:
GiveUnitTurnPriority1D822C0..1D82413 SHA256
d58eee0c11e0e5133654425be1387181e37a2354e004ba0f4ab92cc5e80781e0.
PopulateCandidates1D839B0..1D83E81 SHA256
7a153e2859c6b004ff8c099831af55610117410c07f35e12c7a35255dafa80be.
"""
from journey_damage import f32
import math

class UnsupportedClock(ValueError):pass

def time_value(ticks):
 if type(ticks) not in (int,float):raise UnsupportedClock('Native time must be a finite nonnegative float')
 try:
  ticks=f32(ticks)
  if not math.isfinite(ticks) or ticks<0:raise ValueError()
  return ticks
 except (ValueError,OverflowError):raise UnsupportedClock('Native time must be a finite nonnegative float') from None

def approximately(a,b):
 a=f32(a);b=f32(b)
 return abs(f32(a-b))<max(f32(f32(.000001)*max(abs(a),abs(b))),f32(8*2**-149))

def _highest(rows,value):
 output=[];highest=0.0
 for row in rows:
  v=value(row)
  if v>highest:output=[row];highest=v
  elif approximately(v,highest):output.append(row)
 return output

def grant_priority(priority,unit):
 """Native GiveUnitTurnPriority removes ALL identity matches then appends.

 This does not fill a meter, filter a dead unit or choose its next move.
 The runtime owns controller-identity binding and transactional installation.
 """
 if not isinstance(priority,(list,tuple)) or any(type(id)!=str or not id for id in priority) or type(unit)!=str or not unit:raise UnsupportedClock('Explicit native priority identities are required')
 return [id for id in priority if id!=unit]+[unit]

def choose_next(units,tie_index=None,priority=(),*,next_int=None):
 """Predict a candidate from explicit current fills and post-effect speeds.

 Native ties use JavaRandom.nextInt only after overflow and speed comparisons.
 The caller supplies that observed/test tie index; no battle seed is invented.
 A priority entry only competes when it is also a normal minimum-tick
 candidate. Stale entries are pruned in native reverse order. The returned
 remainingPriority must be installed atomically by the owning runtime.
 """
 if next_int is not None and (not callable(next_int) or tie_index is not None):raise UnsupportedClock('Supply a native tie stream or an observed tie, not both')
 if priority and (not isinstance(priority,(list,tuple)) or any(type(id)!=str or not id for id in priority) or len(priority)!=len(set(priority))):raise UnsupportedClock('Actual unique native priority identities are required')
 rows=[]
 for u in units:
  if not u.alive or not u.deployed or u.health<=0 or getattr(u,'fled',False):continue
  speed=max(0,f32(u.stat(5)))
  if speed<=0:continue
  fill=f32(u.speed_fill);overflow=f32(u.speed_overflow)
  if fill<0 or overflow<0:raise UnsupportedClock('Negative native speed fill')
  rows.append(dict(id=u.id,speed=speed,fill=fill,overflow=overflow,ticks=f32(max(0,f32(1000-fill))/speed)))
 if not rows:raise UnsupportedClock('No living deployed unit has positive speed')
 ticks=min(r['ticks'] for r in rows)
 candidates=[r for r in rows if approximately(r['ticks'],ticks)]
 projected=lambda r:f32(r['overflow']+f32(r['speed']*ticks))
 remaining=None;priority_selected=False
 if priority:
  # PopulateNextUnitCandidateList1D83CA5..1D83E0E visits the grant list
  # backwards. It removes entries absent from the ordinary min-tick list,
  # then takes highest projected overflow among the remaining memberships.
  by_id={row['id']:row for row in candidates};remaining=list(priority)
  eligible=[]
  for id in reversed(priority):
   if id not in by_id:remaining.remove(id)
   else:eligible.append(by_id[id])
  if eligible:
   candidates=eligible;priority_selected=True
  # ProcessUnitsSpeed1D82B5A falls through to ordinary candidates when the
  # priority candidate list is empty. It performs no priority tie draw.
 candidates=_highest(candidates,projected);candidates=_highest(candidates,lambda r:r['speed'])
 if len(candidates)>1:
  if next_int is not None:tie_index=next_int(len(candidates))
  if type(tie_index)!=int or not 0<=tie_index<len(candidates):raise UnsupportedClock('An explicit native/test turn tie decision is required')
  chosen=candidates[tie_index]
 else:
  if tie_index is not None:raise UnsupportedClock('Native unique candidate consumes no tie draw')
  chosen=candidates[0]
 result=dict(unit=chosen['id'],ticks=ticks,tieCandidates=[r['id'] for r in candidates],projectedFill={r['id']:f32(r['fill']+f32(r['speed']*ticks)) for r in rows},projectedOverflow={r['id']:projected(r) for r in rows},fullTurnExecution=False)
 if remaining is not None:
  if priority_selected:remaining.remove(chosen['id'])
  result.update(remainingPriority=remaining,prioritySelected=priority_selected)
 return result

def advance_fill(unit,ticks):
 """Native all-controller loop: dead/fled fills stay; cooldowns are separate.

 There is no deployed/speed-positive filter here. A living zero-speed unit
 still passes through the native fill setter and later cooldown callback.
 """
 try:
  ticks=time_value(ticks)
  fill=f32(unit.speed_fill);overflow=f32(unit.speed_overflow)
  if unit.health<=0 or unit.fled:return fill,overflow
  speed=max(0,f32(unit.stat(5)));delta=f32(speed*ticks)
  result=(f32(fill+delta),f32(overflow+delta))
  if not all(math.isfinite(v) for v in result):raise ValueError()
  return result
 except (ValueError,OverflowError,TypeError):raise UnsupportedClock('Native fill advance is not a finite nonnegative time input') from None

def advance(units,selection):
 """Explicit offline clock advance; does not begin/end a turn or reset a meter."""
 for u in units:
  if u.id in selection['projectedFill']:
   u.speed_fill=selection['projectedFill'][u.id];u.speed_overflow=selection['projectedOverflow'][u.id]
