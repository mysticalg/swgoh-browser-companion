"""Native0.41.1 turn-tail predicates and turn-based cooldown arithmetic.

EvaluateTurnConditions19B8340; CanPerformAdditionalActions1C46D50;
ProcessCooldowns19B2430 and AbilityContext.SetCooldown1717F70.
No RNG, AI, stage transitions or account operations.
"""
from dataclasses import dataclass

class UnsupportedTurn(ValueError):pass

def int32(value):return (value+(1<<31))%(1<<32)-(1<<31)

def single_action(minimum,maximum):
 return type(minimum)==int and type(maximum)==int and minimum==maximum==1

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
 maximum=selected.get('cooldownMaxOverride') or definition.get('cooldown',0)
 cooldown(0,maximum)
 kind=definition.get('cooldownType',1)
 if type(kind)!=int or kind not in (1,2):raise UnsupportedTurn('Unknown protocol cooldown type')
 return maximum,kind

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

 def additional(self):
  return self.actions<self.maximum and self.health>0 and not self.stunned and not self.fled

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
