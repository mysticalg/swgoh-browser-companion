"""Compare native progress predicate/TrueForAll with isolated dummy objects.

No game process is opened and no account request or win result is submitted.
The full status method, module hooks and animation scheduler are not invoked.
"""
import ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
from types import SimpleNamespace
import pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_lifecycle import progress_complete

def main():
 if sys.platform!='win32':raise SystemExit('Windows x64 is required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':raise SystemExit('Native build differs; fixed blocks were not executed')
 pe=pefile.PE(str(source),fast_load=True);k=c.WinDLL('kernel32',use_last_error=True);allocated=[]
 k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 def original(rva,hex):
  expected=bytes.fromhex(hex);body=pe.get_data(rva,len(expected))
  if body!=expected:raise AssertionError('Native encounter block changed')
  return body
 def executable(body):
  # Error-only branches outside the copied non-null leaf land on traps, not
  # unrelated memory. Every dummy pointer/array length is validated below.
  body+=b'\xcc'*64
  mem=k.VirtualAlloc(None,len(body),0x3000,4)
  if not mem:raise OSError('Local harness allocation failed')
  allocated.append(mem);c.memmove(mem,body,len(body));old=c.c_uint()
  if not k.VirtualProtect(mem,len(body),0x20,c.byref(old)):raise OSError('Local harness protection failed')
  return mem
 try:
  predicate_body=original(0x1ad8ca0,'4883ec284885d2742880bae801000000751883bac0000000007e0f80ba94000000000f94c04883c428c3b0014883c428c3')
  all_body=original(0x32a10,'4889742410574883ec20488bf2488bf94885d2745c48895c243033db3959187e2c488b47104885c074583b5818734d4c8b4628488b4e404863d3488b54d020ff561884c07419ffc33b5f187cd4488b5c2430b001488b7424384883c4205fc3488b5c243032c0488b7424384883c4205fc3')
  # Independently check the request flag's native constructor/serialization.
  original(0x106650a,'c6411301c3');original(0x106a9d3,'0fb64713884338')
  predicate_address=executable(predicate_body)
  predicate=c.WINFUNCTYPE(c.c_ubyte,c.c_void_p,c.c_void_p,c.c_void_p)(predicate_address)
  true_for_all=c.WINFUNCTYPE(c.c_ubyte,c.c_void_p,c.c_void_p,c.c_void_p)(executable(all_body))
  delegate=c.create_string_buffer(0x48);struct.pack_into('<Q',delegate,0x18,predicate_address)
  rng=random.Random(0x1ad8ca0);predicate_cases=list((hp,fled,required) for hp in (-(1<<31),-1,0,1,2147483647) for fled in (False,True) for required in (False,True))
  predicate_cases.extend((rng.randrange(-(1<<31),1<<31),bool(rng.randrange(2)),bool(rng.randrange(2))) for _ in range(20000))
  raw=c.create_string_buffer(0x1f0)
  def write(buffer,hp,fled,required):
   struct.pack_into('<i',buffer,0xc0,hp);struct.pack_into('<?',buffer,0x1e8,fled);struct.pack_into('<?',buffer,0x94,required)
  for hp,fled,required in predicate_cases:
   write(raw,hp,fled,required)
   expected=progress_complete(SimpleNamespace(health=hp,fled=fled,death_required_for_encounter=required))
   if bool(predicate(None,c.addressof(raw),None))!=expected:raise AssertionError('Native progress predicate differs')
  buffers=[c.create_string_buffer(0x1f0) for _ in range(16)];array=c.create_string_buffer(0x20+8*16);lst=c.create_string_buffer(0x20)
  struct.pack_into('<Q',lst,0x10,c.addressof(array));struct.pack_into('<i',array,0x18,len(buffers))
  for i,buffer in enumerate(buffers):struct.pack_into('<Q',array,0x20+8*i,c.addressof(buffer))
  list_cases=20001
  for case in range(list_cases):
   count=case%17;struct.pack_into('<i',lst,0x18,count);expected=[]
   for buffer in buffers[:count]:
    hp,fled,required=predicate_cases[rng.randrange(len(predicate_cases))];write(buffer,hp,fled,required)
    expected.append(progress_complete(SimpleNamespace(health=hp,fled=fled,death_required_for_encounter=required)))
   if bool(true_for_all(c.addressof(lst),c.addressof(delegate),None))!=all(expected):raise AssertionError('Native TrueForAll differs')
  print(json.dumps(dict(predicateCases=len(predicate_cases),mainListCases=list_cases,mismatches=0,gameProcessAccess=False,scope='Original non-null progress predicate and List.TrueForAll; constructor/serialization flag bytes verified. No whole-status, module, death scheduler, stage or quest completion validation')))
 finally:
  for mem in allocated:k.VirtualFree(mem,0,0x8000)
  pe.close()

if __name__=='__main__':main()
