"""Native JavaRandom math (0.41.1); battle-stream consumption remains separate."""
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
