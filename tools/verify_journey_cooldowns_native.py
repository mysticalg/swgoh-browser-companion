"""Source-checked native cooldown leaves against local dummy memory, x64.

Never opens the game process or sends account calls. This verifies arithmetic
and cooldown-type filtering, not complete battle callback/FSM scheduling.
"""
import ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
import pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_turns import cooldown,set_cooldown

def main():
 if sys.platform!='win32':raise SystemExit('Windows x64 is required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':raise SystemExit('Native build differs; fixed offsets were not executed')
 pe=pefile.PE(str(source),fast_load=True);k=c.WinDLL('kernel32',use_last_error=True);allocated=[]
 k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 def executable(body):
  mem=k.VirtualAlloc(None,len(body),0x3000,4)
  if not mem:raise OSError('Local harness allocation failed')
  allocated.append(mem);c.memmove(mem,body,len(body));old=c.c_uint()
  if not k.VirtualProtect(mem,len(body),0x20,c.byref(old)):raise OSError('Local harness protection failed')
  return mem
 try:
  body=pe.get_data(0x1717f70,0x4a)
  if body!=bytes.fromhex('4883ec284180f8ff7418488b41384885c074374c8b48704d85c9742e453841137523488b41384885c0741f85d278080fbf40183bd07f0b4533c08bc285d2410f48c08941144883c428c3'):raise AssertionError('Native cooldown setter changed')
  # Only non-null objects are provided. Trap instead of relocating the native
  # runtime's null-error call, which starts immediately after the copied RET.
  setter=c.WINFUNCTYPE(None,c.c_void_p,c.c_int,c.c_ubyte)(executable(body+bytes.fromhex('0f0b')))
  body=pe.get_data(0x19b2558,0x24)
  if body!=bytes.fromhex('448b4a144183e901780a440fbf4018453bc87f0c33c0458bc14585c9440f48c044894214'):raise AssertionError('Native turn-cooldown decrement changed')
  # Original block expects RAX=AbilityDO, RDX=AbilityContext. Supply the first
  # through RCX, copy it into volatile RAX, preserve all internal branches and
  # append RET at the original block's fallthrough boundary. No external calls.
  decrement=c.WINFUNCTYPE(None,c.c_void_p,c.c_void_p)(executable(bytes.fromhex('488bc1')+body+bytes.fromhex('c3')))
  context=c.create_string_buffer(0x40);ability=c.create_string_buffer(0x80);definition=c.create_string_buffer(0x20)
  struct.pack_into('<Q',context,0x38,c.addressof(ability));struct.pack_into('<Q',ability,0x70,c.addressof(definition))
  rng=random.Random(19382430);edges=(-2147483648,-1,0,1,2,3,32767,2147483647)
  pairs=[(value,maximum) for maximum in (0,1,3,32767) for value in edges]
  pairs.extend((rng.randrange(-(1<<31),1<<31),rng.randrange(32768)) for _ in range(10000))
  set_cases=decrement_cases=0
  for value,maximum in pairs:
   struct.pack_into('<h',ability,0x18,maximum)
   for actual in (0,1):
    definition[0x13]=actual
    for requested in (0,1,255):
     struct.pack_into('<i',context,0x14,-19);setter(context,value,requested)
     expected=set_cooldown(value,maximum,-19,actual_type=actual,requested_type=requested)
     if struct.unpack_from('<i',context,0x14)[0]!=expected:raise AssertionError('Native cooldown setter/type mismatch')
     set_cases+=1
   struct.pack_into('<i',context,0x14,value);decrement(ability,context)
   if struct.unpack_from('<i',context,0x14)[0]!=cooldown(value,maximum,decrement=True):raise AssertionError('Native turn-cooldown arithmetic mismatch')
   decrement_cases+=1
  print(json.dumps(dict(setterCases=set_cases,turnDecrementCases=decrement_cases,mismatches=0,gameProcessAccess=False,scope='Original non-null SetCooldown type filtering/clamping and ProcessCooldowns signed decrement/clamping block only; no encounter or callback-timing validation')))
 finally:
  for mem in allocated:k.VirtualFree(mem,0,0x8000)
  pe.close()

if __name__=='__main__':main()
