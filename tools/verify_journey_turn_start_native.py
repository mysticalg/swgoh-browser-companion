"""Original ready-state writes/action arithmetic, against local dummy memory.

Never opens the game process. Does not verify RNG scheduling, all StartUnitTurn
callbacks, target choice, battle-stat tracking or complete encounter execution.
"""
import ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
import pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_turns import ActionState,UnsupportedTurn,action_span,action_count,ready_state

def main():
 if sys.platform!='win32':raise SystemExit('Windows x64 is required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':raise SystemExit('Native build differs; no fixed offsets were executed')
 pe=pefile.PE(str(source),fast_load=True);k=c.WinDLL('kernel32',use_last_error=True);allocated=[]
 k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 def executable(body):
  mem=k.VirtualAlloc(None,len(body),0x3000,4)
  if not mem:raise OSError('Local harness allocation failed')
  allocated.append(mem);c.memmove(mem,body,len(body));old=c.c_uint()
  if not k.VirtualProtect(mem,len(body),0x20,c.byref(old)):raise OSError('Local harness protection failed')
  return mem
 def original(rva,hex):
  expected=bytes.fromhex(hex);body=pe.get_data(rva,len(expected))
  if body!=expected:raise AssertionError('Native turn-start bytes changed')
  return body
 try:
  # Original blocks have no calls or external branches. Shims preserve the
  # nonvolatile register used by the block and supply its original live inputs.
  body=original(0x1c46c6b,'488b8f4001000033c0898750020000c6871002000001898738010000')
  ready=c.WINFUNCTYPE(None,c.c_void_p)(executable(bytes.fromhex('57488bf9')+body+bytes.fromhex('5fc3')))
  body=original(0x19b1703,'8b9aec0000008b92f00000002bd3ffc2')
  span=c.WINFUNCTYPE(c.c_int,c.c_void_p)(executable(bytes.fromhex('53488bd1')+body+bytes.fromhex('8bc25bc3')))
  body=original(0x19b171b,'03c3')
  add=c.WINFUNCTYPE(c.c_int,c.c_int,c.c_int)(executable(bytes.fromhex('538bc18bda')+body+bytes.fromhex('5bc3')))
  body=original(0x1c47f36,'c6861002000000')
  opening=c.WINFUNCTYPE(None,c.c_void_p)(executable(bytes.fromhex('56488bf1')+body+bytes.fromhex('5ec3')))
  definition=c.create_string_buffer(0x100);unit=c.create_string_buffer(0x280);rng=random.Random(194716)
  edges=(-2147483648,-1,0,1,2,3,2147483647)
  ranges=[(a,b) for a in edges for b in edges]+[(rng.randrange(-(1<<31),1<<31),rng.randrange(-(1<<31),1<<31)) for _ in range(10000)]
  bounds=results=ready_cases=opening_cases=0
  for minimum,maximum in ranges:
   struct.pack_into('<ii',definition,0xec,minimum,maximum);native_span=span(definition);bounds+=1
   if native_span<=0:
    try:action_span(minimum,maximum)
    except UnsupportedTurn:continue
    raise AssertionError('Invalid native random bound was accepted')
   if native_span!=action_span(minimum,maximum):raise AssertionError('Action range arithmetic differs')
   for offset in {0,native_span-1,rng.randrange(native_span)}:
    native_count=add(offset,minimum)
    if native_count!=action_count(minimum,maximum,offset):raise AssertionError('Action budget addition differs')
    results+=1
    prior=ActionState('unit',actions=17,maximum=19,move_state=2,queued=3,awaiting_opening=False)
    struct.pack_into('<ii',unit,0x138,prior.actions,prior.maximum);struct.pack_into('<i',unit,0x250,prior.move_state);unit[0x210]=prior.awaiting_opening
    # The copied write block fetches the queue pointer without dereferencing it.
    ready(unit);struct.pack_into('<i',unit,0x13c,native_count)
    expected=ready_state(prior,minimum,maximum,offset)
    actual=(struct.unpack_from('<i',unit,0x138)[0],struct.unpack_from('<i',unit,0x13c)[0],struct.unpack_from('<i',unit,0x250)[0],bool(unit.raw[0x210]))
    if actual!=(expected.actions,expected.maximum,expected.move_state,expected.awaiting_opening):raise AssertionError('Ready-state writes differ')
    ready_cases+=1;opening(unit)
    if unit.raw[0x210]!=0:raise AssertionError('Opening move did not clear its latch')
    opening_cases+=1
  print(json.dumps(dict(boundCases=bounds,actionResultCases=results,readyWriteCases=ready_cases,openingLatchCases=opening_cases,mismatches=0,gameProcessAccess=False,scope='Original ready field writes, signed action-bound/addition blocks and opening latch write only; no RNG draw scheduling or complete-turn validation')))
 finally:
  for mem in allocated:k.VirtualFree(mem,0,0x8000)
  pe.close()

if __name__=='__main__':main()
