"""Original health-value query branches with explicit current/max inputs.
Isolated local executable memory only; GetStatValue is a controlled getter.
"""
import argparse,ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
import capstone,pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_unit_values import query
from journey_damage import f32
from types import SimpleNamespace
HASH='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6'
RVA=0x13E5A08;END=0x13E5BAA

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--cases',type=int,default=20000);args=parser.parse_args()
 if sys.platform!='win32' or c.sizeof(c.c_void_p)!=8:raise SystemExit('Windows x64 required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!=HASH:raise SystemExit('Native build differs; nothing executed')
 pe=pefile.PE(str(source),fast_load=True);md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);md.detail=True
 body=bytearray(pe.get_data(RVA,END-RVA));instructions=list(md.disasm(body,RVA))
 if sum(i.size for i in instructions)!=len(body):raise AssertionError('Incomplete decode')
 # Preserve Win64 nonvolatile state and supply module/target/flags/constant1.
 prefix=bytes.fromhex('5356574155415641574883ec680f11742420440f114424304989cf4c8b69204531f648bf000000004000000048be000000002000000048bb0000000000010000b80000803f66440f6ec0')
 suffix=bytes.fromhex('0f28c60f10742420440f104424304883c468415f415e415d5f5e5bc3')
 start=len(prefix);hook=0x1000;trap=0x1100
 for ins in instructions:
  if any(op.type==capstone.CS_OP_MEM and op.mem.base==capstone.x86_const.X86_REG_RIP for op in ins.operands):raise AssertionError('Unexpected relative data')
  if ins.mnemonic=='call' or ins.group(capstone.CS_GRP_JUMP):
   if len(ins.operands)!=1 or ins.operands[0].type!=capstone.CS_OP_IMM:raise AssertionError('Indirect branch')
   target=ins.operands[0].imm
   if ins.mnemonic=='call':
    if target!=0x1C3EE20:raise AssertionError('Unexpected getter')
    dest=hook
   elif RVA<=target<END:dest=start+target-RVA
   elif target==END:dest=start+len(body)
   elif target in (0x13E5BB0,0x13E67F7,0x13E67FC,0x13E6801,0x13E6806):dest=trap
   else:raise AssertionError('Unexpected exit '+hex(target))
   struct.pack_into('<b' if ins.imm_size==1 else '<i',body,ins.address-RVA+ins.imm_offset,dest-(start+ins.address-RVA+ins.size))
 k=c.WinDLL('kernel32',use_last_error=True)
 k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualProtect.restype=c.c_int
 k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 mem=k.VirtualAlloc(None,0x2000,0x3000,4)
 if not mem:raise OSError('Isolated allocation failed')
 try:
  blob=prefix+bytes(body)+suffix;c.memmove(mem,blob,len(blob))
  c.memmove(mem+hook,bytes.fromhex('f30f108100030000c3'),9);c.memmove(mem+trap,b'\xcc',1)
  old=c.c_uint()
  if not k.VirtualProtect(mem,0x2000,0x20,c.byref(old)):raise OSError('Isolated executable protection failed')
  fn=c.WINFUNCTYPE(c.c_float,c.c_void_p)(mem)
  module=c.create_string_buffer(0x80);effect=c.create_string_buffer(0x80);definition=c.create_string_buffer(0x100);target=c.create_string_buffer(0x310)
  struct.pack_into('<Q',module,0x20,c.addressof(target));struct.pack_into('<Q',module,0x30,c.addressof(effect));struct.pack_into('<Q',effect,0x38,c.addressof(definition))
  modes=(('CURRENT_NUMERICAL',0x4000000000),('CURRENT_PERCENTAGE',0x2000000000),('MISSING_NUMERICAL',0x10000000000),('MISSING_PERCENTAGE',0x8000000000))
  rng=random.Random(RVA)
  for case in range(args.cases):
   mode,flag=modes[case%4];maximum=f32(rng.randrange(1,1000000000)/100+1);current=rng.randrange(-1000,2147483647)
   if case%7==0:maximum=10000.75;current=3333
   struct.pack_into('<Q',definition,0xf0,flag);struct.pack_into('<i',target,0xc0,current);struct.pack_into('<f',target,0x300,maximum)
   unit=SimpleNamespace(health=current,stats={'1':maximum},stat=lambda key:maximum)
   expected=query(unit,{'HEALTH',mode});actual=fn(module)
   if struct.pack('<f',expected)!=struct.pack('<f',actual):raise AssertionError(f'Native health query differs case{case}: {actual} != {expected}')
  print(json.dumps(dict(cases=args.cases,modes=[m[0] for m in modes],mismatches=0,sourceSHA256=HASH,gameProcessAccess=False,scope='Original health current/missing numerical/fraction query branches with a controlled GetStatValue getter; excludes targeting, shield/meter queries, callbacks and whole encounters.')))
 finally:k.VirtualFree(mem,0,0x8000);pe.close()

if __name__=='__main__':main()
