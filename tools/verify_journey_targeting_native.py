"""Isolated native HP/flee validity and non-null slot comparator, Windows x64.

Executes source-checked leaf bytes against local dummy memory. Does not open
the game, change an account, or establish native List.Sort tie/RNG/AI behavior.
"""
import ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
from types import SimpleNamespace
import pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_targeting import valid,tactic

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
  body=pe.get_data(0x19a8eb0,0x1c)
  if body!=bytes.fromhex('4885d2740980bae801000000740332c0c383bac0000000000f9fc0c3'):raise AssertionError('Native target predicate changed')
  predicate=c.WINFUNCTYPE(c.c_bool,c.c_void_p,c.c_void_p)(executable(body))
  dummy=c.create_string_buffer(0x200);rng=random.Random(190832);validity=1
  if predicate(None,None)!=valid(None):raise AssertionError('Null target mismatch')
  pairs=[(hp,fled) for hp in (-2147483648,-1,0,1,2147483647) for fled in range(256)]
  pairs.extend((rng.randrange(-2147483648,2147483648),rng.randrange(256)) for _ in range(10000))
  for hp,fled in pairs:
   struct.pack_into('<i',dummy,0xc0,hp);dummy[0x1e8]=fled
   if predicate(None,dummy)!=valid(SimpleNamespace(health=hp,fled=bool(fled))):raise AssertionError('Native target validity mismatch')
   validity+=1
  body=pe.get_data(0x1068bb0,0x2e)
  if body!=bytes.fromhex('4883ec284885d274254d85c07420418b4818394a187c0d33c0394a180f9fc04883c428c3b8ffffffff4883c428c3'):raise AssertionError('Native slot comparator changed')
  # Only non-null inputs are in scope. The original error path is replaced
  # by a trap, never a relocated call into an uninitialized native runtime.
  compare=c.WINFUNCTYPE(c.c_int,c.c_void_p,c.c_void_p,c.c_void_p)(executable(body+bytes.fromhex('0f0b')))
  a=c.create_string_buffer(0x20);b=c.create_string_buffer(0x20);slots=0
  pairs=[(x,y) for x in (-2147483648,-1,0,1,2147483647) for y in (-2147483648,-1,0,1,2147483647)]
  pairs.extend((rng.randrange(-2147483648,2147483648),rng.randrange(-2147483648,2147483648)) for _ in range(10000))
  for x,y in pairs:
   struct.pack_into('<i',a,0x18,x);struct.pack_into('<i',b,0x18,y)
   if compare(None,a,b)!=(x>y)-(x<y):raise AssertionError('Native slot comparator mismatch')
   slots+=1
  translations=0
  for rva,second in ((0x1066570,False),(0x1d914a0,True)):
   body=pe.get_data(rva,0x1d)
   expected=bytes.fromhex('83ea01741583ea01740d83ea01740b83fa017506b004c3b001c332c0c3' if second else '83e901741583e901740d83e901740b83f9017506b004c3b001c332c0c3')
   if body!=expected:raise AssertionError('Native protocol tactic translator changed')
   translate=c.WINFUNCTYPE(c.c_ubyte,c.c_void_p,c.c_int)(executable(body)) if second else c.WINFUNCTYPE(c.c_ubyte,c.c_int)(executable(body))
   for value in (1,2,3,4):
    result=translate(None,value) if second else translate(value)
    if result!=tactic(value,protocol=True):raise AssertionError('Native protocol tactic mapping mismatch')
    translations+=1
  print(json.dumps(dict(validityCases=validity,slotComparisonCases=slots,protocolTranslationCases=translations,mismatches=0,gameProcessAccess=False,scope='Shared HP/flee predicate, non-null signed slot comparison and known protocol tactic translation only')))
 finally:
  for mem in allocated:k.VirtualFree(mem,0,0x8000)
  pe.close()

if __name__=='__main__':main()
