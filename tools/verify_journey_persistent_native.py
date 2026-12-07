"""Isolated native numeric amount/forced-classification comparison, Windows x64.

Only dummy objects in Python's process. Never accesses the game process.
It does not verify dictionary reduction, lifetimes, ordinary classification
Approximately calls, event sequencing or a complete encounter.
"""
import ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
import pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_persistent import numeric_amount,numeric_flags
from journey_damage import f32

def main():
 if sys.platform!='win32':raise SystemExit('Windows x64 is required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':raise SystemExit('Native build differs; fixed offsets were not executed')
 pe=pefile.PE(str(source),fast_load=True);k=c.WinDLL('kernel32',use_last_error=True);allocated=[]
 k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 def leaf(rva,size,result,*args):
  code=pe.get_data(rva,size);mem=k.VirtualAlloc(None,len(code),0x3000,4)
  if not mem:raise OSError('Local harness allocation failed')
  allocated.append(mem);c.memmove(mem,code,len(code));old=c.c_uint()
  if not k.VirtualProtect(mem,len(code),0x20,c.byref(old)):raise OSError('Local harness protection failed')
  return c.WINFUNCTYPE(result,*args)(mem)
 try:
  amount=leaf(0x10566b0,0x37,c.c_float,c.c_void_p,c.c_float)
  # Only FORCE_BUFF/FORCE_DEBUFF or TAUNT inputs are passed. Those exact native
  # branches never call Approximately or reference external/global state.
  buff=leaf(0x1057150,0x17a,c.c_bool,c.c_void_p)
  definition=c.create_string_buffer(0x100);effect=c.create_string_buffer(0x40)
  struct.pack_into('<Q',effect,0x38,c.addressof(definition));definition[0x20]=4
  rng=random.Random(382196);count=0
  for _ in range(10000):
   base=f32(rng.randrange(-10000000,10000001)/100);add=f32(rng.randrange(-1000000,1000001)/10000);mult=f32(rng.randrange(-100000,100001)/10000)
   struct.pack_into('<ff',definition,0x24,mult,add)
   if amount(effect,base)!=numeric_amount(base,add,mult):raise AssertionError('Native numeric amount mismatch')
   count+=1
   for stat,flags,params in ((17,0x4000,{'FORCE_BUFF'}),(17,0x8000,{'FORCE_DEBUFF'}),(17,0xc000,{'FORCE_BUFF','FORCE_DEBUFF'}),(59,0,set())):
    definition[0x21]=62 if stat==59 else 18;struct.pack_into('<Q',definition,0xf0,flags)
    if buff(definition)!=numeric_flags(stat,add,mult,params)[0]:raise AssertionError('Native forced/taunt classification mismatch')
    count+=1
  print(json.dumps(dict(cases=count,mismatches=0,gameProcessAccess=False,scope='numeric amount and forced/taunt buff classification only')))
 finally:
  for mem in allocated:k.VirtualFree(mem,0,0x8000)
  pe.close()

if __name__=='__main__':main()
