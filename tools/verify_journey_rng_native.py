"""Windows-only isolated math comparison, never accesses the game process.

Requires pefile. Copies only three verified leaf routines from the exact native
build into this Python process; only positive bounds are passed, avoiding native
exception paths. The companion never loads or executes this harness.
"""
import ctypes as c,hashlib,json,random,sys
from pathlib import Path
import pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_rng import JavaRandom

def main():
 if sys.platform!='win32':raise SystemExit('This native comparison requires Windows x64')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 expected='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6'
 if hashlib.sha256(source.read_bytes()).hexdigest()!=expected:raise SystemExit('Native build differs; refusing to execute unverified offsets')
 p=pefile.PE(str(source),fast_load=True);k=c.WinDLL('kernel32',use_last_error=True);allocated=[]
 k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)]
 k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 def leaf(rva,size,result,*args):
  code=p.get_data(rva,size);mem=k.VirtualAlloc(None,len(code),0x3000,4)
  if not mem:raise OSError('Local harness allocation failed')
  allocated.append(mem);c.memmove(mem,code,len(code));old=c.c_uint()
  if not k.VirtualProtect(mem,len(code),0x20,c.byref(old)):raise OSError('Local harness protection failed')
  return c.WINFUNCTYPE(result,*args)(mem)
 try:
  set_seed=leaf(0xcaf320,0x1f,None,c.c_void_p,c.c_int64);next_int=leaf(0xcaf340,0xec,c.c_int32,c.c_void_p,c.c_int32)
  checked=0;fuzz=random.Random(9382)
  cases=[(seed,(1,2,3,100,2147483647,1073741825,10000)*5) for seed in (0,1,-1,0x12345678,0x123456789abcdef)]
  cases.extend((fuzz.randrange(-(1<<63),1<<63),[fuzz.choice((1,2,3,100,10000,1073741825,2147483647)) for _ in range(100)]) for _ in range(100))
  for seed,bounds in cases:
   obj=c.create_string_buffer(24);set_seed(obj,seed);py=JavaRandom(seed)
   for bound in bounds:
    actual=next_int(obj,bound);expected=py.next_int(bound);state=c.c_uint64.from_buffer(obj,16).value
    if (actual,state)!=(expected,py.seed):raise AssertionError('Native RNG result/state mismatch')
    checked+=1
  print(json.dumps(dict(cases=checked,mismatches=0,gameProcessAccess=False)))
 finally:
  for mem in allocated:k.VirtualFree(mem,0,0x8000)
  p.close()

if __name__=='__main__':main()
