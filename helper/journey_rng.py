"""Native JavaRandom math and fresh BattleStart stream construction (0.41.1)."""
from dataclasses import dataclass

DATA_VERSION='0.41.1:e3_sd4ruRxmH3SwIiNsItA'

class JavaRandom:
 MASK=(1<<48)-1
 MULTIPLIER=0x5deece66d
 def __init__(self,seed):
  if type(seed)!=int:raise ValueError('An integer native seed is required')
  self.seed=(seed^self.MULTIPLIER)&self.MASK
  self.calls=0
 def next(self,bits):
  if type(bits)!=int or not 1<=bits<=32:raise ValueError('Native random bits must be 1–32')
  self.seed=(self.seed*self.MULTIPLIER+11)&self.MASK;self.calls+=1
  value=self.seed>>(48-bits)
  return value-(1<<32) if bits==32 and value>=1<<31 else value
 def next_int(self,bound):
  if type(bound)!=int or not 1<=bound<1<<31:raise ValueError('Native random bound must be a positive int32')
  if bound&-bound==bound:return (bound*self.next(31))>>31
  while True:
   bits=self.next(31);value=bits%bound
   # Native ecx addition wraps to signed int32 before the negative test.
   if bits-value+bound-1<1<<31:return value


@dataclass
class BattleRandomStreams:
 """Five independent objects, each seeded from the SAME signed BattleSeed.

 SendBattleStartRequest's response closure1ADB9D0 constructs context160,
 168,170,178,180 at1ADBD10..1ADBEBD. Every construction re-reads the
 BattleDataDO.BattleSeed int32; none consumes another stream or uses the
 protocol TargetingSeed. This is fresh initialization, never resumed state.
 """
 battle:JavaRandom
 player_ability:JavaRandom
 opponent_ability:JavaRandom
 player_target:JavaRandom
 opponent_target:JavaRandom

 @classmethod
 def fresh(cls,version,battle_seed):
  if version!=DATA_VERSION:raise ValueError('Native battle random initialization is not verified for this data version')
  if type(battle_seed)!=int or not -(1<<63)<=battle_seed<(1<<64):raise ValueError('Actual protocol BattleSeed is required')
  seed=battle_seed&0xffffffff
  if seed>=1<<31:seed-=1<<32
  return cls(*(JavaRandom(seed) for _ in range(5)))
