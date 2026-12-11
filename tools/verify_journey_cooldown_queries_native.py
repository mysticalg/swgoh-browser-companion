"""Original signed-counter addition and per-tag int-to-single accumulation.
Only copied arithmetic executes in isolated memory; no game process access.
Tag matching/context enumeration are source-audited and separately unit tested.
"""
import argparse,ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
import capstone,pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_cooldown_recovery import CooldownContext,query
HASH='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6'

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--cases',type=int,default=20000);args=parser.parse_args()
 if sys.platform!='win32' or c.sizeof(c.c_void_p)!=8:raise SystemExit('Windows x64 required')
 if not 100<=args.cases<=100000:raise SystemExit('Choose100..100000 bounded comparisons')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!=HASH:raise SystemExit('Native build differs; nothing executed')
 pe=pefile.PE(str(source),fast_load=True);md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
 addition=pe.get_data(0x1C52B93,3);accumulate=pe.get_data(0x13E4320,11)
 if [(i.mnemonic,i.op_str) for i in md.disasm(addition,0x1C52B93)]!=[('add','ebx, dword ptr [rdi + 0x14]')]:raise AssertionError('Unexpected counter addition')
 if [i.mnemonic for i in md.disasm(accumulate,0x13E4320)]!=['movd','cvtdq2ps','addss']:raise AssertionError('Unexpected single accumulation')
 add_blob=bytes.fromhex('53574889cf89d3')+addition+bytes.fromhex('89d85f5bc3')
 float_blob=bytes.fromhex('4883ec280f117424108b01f30f107104')+accumulate+bytes.fromhex('0f28c20f107424104883c428c3')
 k=c.WinDLL('kernel32',use_last_error=True)
 k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualProtect.restype=c.c_int
 k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 mem=k.VirtualAlloc(None,0x1000,0x3000,4)
 if not mem:raise OSError('Isolated allocation failed')
 try:
  c.memmove(mem,add_blob,len(add_blob));c.memmove(mem+0x100,float_blob,len(float_blob));old=c.c_uint()
  if not k.VirtualProtect(mem,0x1000,0x20,c.byref(old)):raise OSError('Isolated executable protection failed')
  add=c.WINFUNCTYPE(c.c_int32,c.c_void_p,c.c_int32)(mem)
  accumulate_native=c.WINFUNCTYPE(c.c_float,c.c_void_p)(mem+0x100)
  arg=c.create_string_buffer(0x20);rng=random.Random(0x13E3FB0)
  for case in range(args.cases):
   rows=tuple(CooldownContext(str(n),'special' if n%2 else 'unique',5,rng.randrange(-(1<<31),1<<31),tuple(t for t in ('x','y','z') if rng.randrange(2))) for n in range(1+case%5))
   affected=tuple(rng.choice(('x','y','z','missing')) for _ in range(case%5));actual=0.0
   for tag in affected:
    total=0
    for kind in ('special','unique'):
     for row in rows:
      if row.kind==kind and tag in row.tags:
       struct.pack_into('<i',arg,0x14,row.counter);total=add(arg,total)
    struct.pack_into('<if',arg,0,total,actual);actual=accumulate_native(arg)
   expected=query(rows,affected)
   if struct.pack('<f',actual)!=struct.pack('<f',expected):raise AssertionError(f'Comparison{case}: {actual} != {expected}')
  print(json.dumps(dict(cases=args.cases,mismatches=0,sourceSHA256=HASH,gameProcessAccess=False,scope='Original signed32 counter addition and per-tag int-to-float32 accumulation only; controlled tag matching and contexts, not original list/string lookups or whole encounters.')))
 finally:k.VirtualFree(mem,0,0x8000);pe.close()

if __name__=='__main__':main()
