"""Native0.41.1 ready-state, turn-tail and cooldown arithmetic.

EvaluateTurnConditions19B8340; CanPerformAdditionalActions1C46D50;
ProcessCooldowns19B2430 and AbilityContext.SetCooldown1717F70.
SetReadyToMove1C46C30 uses a supplied native/test action draw, not seeded RNG.
No AI, stage transitions or account operations.
"""
from dataclasses import dataclass,replace
import math,struct
from journey_damage import f32

class UnsupportedTurn(ValueError):pass

def int32(value):return (value+(1<<31))%(1<<32)-(1<<31)

def single_action(minimum,maximum):
 return type(minimum)==int and type(maximum)==int and minimum==maximum==1

def action_span(minimum,maximum):
 """Original signed32 SetReadyToMove bound passed to JavaRandom.nextInt."""
 if any(type(v)!=int or not -(1<<31)<=v<(1<<31) for v in (minimum,maximum)):raise UnsupportedTurn('Native action range is unavailable')
 span=int32(maximum-minimum+1)
 if span<=0:raise UnsupportedTurn('Native action random bound is not positive')
 return span

def action_count(minimum,maximum,offset):
 span=action_span(minimum,maximum)
 # A fixed action range still consumes nextInt(1). Require its observed/test
 # result instead of silently bypassing that native draw.
 if type(offset)!=int or not 0<=offset<span:raise UnsupportedTurn('An explicit bounded native action draw is required')
 return int32(minimum+offset)

def cooldown(value,maximum,*,decrement=False):
 if type(value)!=int or not -(1<<31)<=value<(1<<31):raise UnsupportedTurn('Native cooldown counter must be a signed32 integer')
 if type(maximum)!=int or not 0<=maximum<=32767:raise UnsupportedTurn('Native cooldown maximum is not a supported nonnegative short')
 return max(0,min(maximum,int32(value-1) if decrement else value))

def set_cooldown(value,maximum,previous,*,actual_type,requested_type=255):
 # Native internal enum bytes: TURN_BASED0, SPEED_BASED1, UNDEFINED255.
 # A mismatched explicit type returns without touching the current counter.
 if any(type(v)!=int or not 0<=v<=255 for v in (actual_type,requested_type)):raise UnsupportedTurn('Native cooldown type must be a byte')
 if type(previous)!=int or not -(1<<31)<=previous<(1<<31):raise UnsupportedTurn('Invalid previous native cooldown counter')
 if requested_type!=255 and actual_type!=requested_type:return previous
 return cooldown(value,maximum)

def cooldown_definition(definition,tier):
 if type(tier)!=int or tier< -1 or tier>=len(definition.get('tier',[])):raise UnsupportedTurn('Native cooldown skill tier is unavailable')
 selected=definition['tier'][tier] if tier>=0 else definition
 kind=definition.get('cooldownType',1)
 if type(kind)!=int or kind not in (1,2):raise UnsupportedTurn('Unknown protocol cooldown type')
 if kind==2:
  # AbilityDefinition.Factory1053C05..2F: protocol Cooldown is the signed
  # short RATE, while its max is UnitSpeedFillMax (verified1000).
  if selected.get('cooldownMaxOverride'):raise UnsupportedTurn('Native speed-cooldown tier override is not verified')
  maximum=1000
 else:maximum=selected.get('cooldownMaxOverride') or definition.get('cooldown',0)
 cooldown(0,maximum)
 return maximum,kind

def speed_cooldown_definition(definition,tier):
 maximum,kind=cooldown_definition(definition,tier)
 if kind!=2:raise UnsupportedTurn('Native speed cooldown requires its speed-based definition')
 rate=definition.get('cooldown',0)
 if type(rate)!=int or not -(1<<31)<=rate<(1<<31):raise UnsupportedTurn('Native cooldown-rate source is not a protocol integer')
 rate=(rate+(1<<15))%(1<<16)-(1<<15)
 return maximum,rate

def speed_cooldown(value,maximum,rate,ticks,modifier=0):
 """AdvanceUnitSpeedFill1D8414D..19F: float32 then CVTTSS2SI/int32."""
 cooldown(value,maximum)
 if type(rate)!=int or not -32768<=rate<=32767:raise UnsupportedTurn('Native speed cooldown rate must be a signed short')
 try:
  ticks=f32(ticks);modifier=f32(modifier)
  if ticks<0:raise ValueError()
  effective=f32(f32(rate)+modifier)
 except (ValueError,OverflowError,TypeError):raise UnsupportedTurn('Native speed cooldown inputs must be finite; time must be nonnegative') from None
 product=effective*ticks
 try:product=struct.unpack('<f',struct.pack('<f',product))[0]
 except OverflowError:product=math.copysign(math.inf,product)
 # CVTTSS2SI returns INT_MIN for an out-of-range/invalid conversion.
 delta=int(product) if math.isfinite(product) and -(1<<31)<=product<(1<<31) else -(1<<31)
 return cooldown(int32(value-delta),maximum)

@dataclass(frozen=True)
class ActionState:
 id:str
 actions:int=0
 maximum:int=0
 health:int=1
 stunned:bool=False
 fled:bool=False
 move_state:int=0
 queued:int=0
 awaiting_opening:bool=False

 def additional(self):
  return self.actions<self.maximum and self.health>0 and not self.stunned and not self.fled

def ready_state(row,minimum,maximum,offset):
 return replace(row,actions=0,maximum=action_count(minimum,maximum,offset),move_state=0,queued=0,awaiting_opening=True)

@dataclass
class RoundState:
 turn_count:int=0
 player_turn_count:int=0
 opponent_turn_count:int=0
 started:bool=False
 move_started:bool=False
 counter_pending:bool=False
 end_reached:bool=False
 pending_owner:str|None=None
 turn_owner:str|None=None
 selected_owner:str|None=None
 clock_advanced:bool=False

 def increment(self,side):
  if side not in ('player','opponent'):raise UnsupportedTurn('Native round actor side is unavailable')
  for value in (self.turn_count,self.player_turn_count,self.opponent_turn_count):
   if type(value)!=int or not -(1<<31)<=value<(1<<31):raise UnsupportedTurn('Invalid native round counter')
  self.turn_count=int32(self.turn_count+1)
  if side=='player':self.player_turn_count=int32(self.player_turn_count+1)
  else:self.opponent_turn_count=int32(self.opponent_turn_count+1)

def pending_actions(rows,*,check_queues):
 if type(check_queues)!=bool:raise UnsupportedTurn('Native queued-move check setting is unknown')
 pending=[]
 for u in rows:
  if any(type(v)!=int or not -(1<<31)<=v<(1<<31) for v in (u.actions,u.maximum,u.health,u.move_state,u.queued)) or u.queued<0 or u.move_state not in (0,1,2) or any(type(v)!=bool for v in (u.stunned,u.fled)):raise UnsupportedTurn('Invalid native action-state input')
  if u.additional() or u.move_state==1 or check_queues and u.queued>0:pending.append(u.id)
 return pending

def tail_state(rows,*,counter_pending,end_reached,move_started,prevent_before_move,check_queues):
 """The in-progress, idle-view branch of EvaluateTurnConditions only.

 Shutdown, encounter status/overrides, view idleness/destruction and pending
 animation checks belong to the caller. This does not invent an encounter win.
 """
 if any(type(v)!=bool for v in (counter_pending,end_reached,move_started,prevent_before_move,check_queues)):raise UnsupportedTurn('Native turn-tail flags must be explicit booleans')
 if prevent_before_move and not move_started:return None
 if pending_actions(rows,check_queues=check_queues):return None
 if counter_pending:return 35 # Attack_ProcessCounterAttacks
 return None if end_reached else 38 # Fire END_OF_TURN, then ProcessCooldowns
