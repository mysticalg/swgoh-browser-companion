"""Original relic-byte conversion and Era-field-to-single query; isolated only."""
import argparse,ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
import capstone,pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_unit_values import relic_level
from journey_damage import f32
HASH='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6'

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--cases',type=int,default=20000);args=parser.parse_args()
 if sys.platform!='win32' or c.sizeof(c.c_void_p)!=8:raise SystemExit('Windows x64 required')
 if args.cases<100:raise SystemExit('At least100 Era comparisons required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!=HASH:raise SystemExit('Native build differs; nothing executed')
 pe=pefile.PE(str(source),fast_load=True);md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);md.detail=True
 rva=0x13E6641;end=0x13E6664;body=bytearray(pe.get_data(rva,end-rva))
 prefix=bytes.fromhex('41554883ec300f117424204989cd')
 # Original CVTDQ2PS following the field read, then Win64 restoration.
 suffix=pe.get_data(0x13E66A1,3)+bytes.fromhex('0f28c60f107424204883c430415dc3')
 start=len(prefix);trap=0x1000
 instructions=list(md.disasm(body,rva))
 if sum(ins.size for ins in instructions)!=len(body):raise AssertionError('Incomplete Era decode')
 for ins in instructions:
  if ins.mnemonic=='call' or any(op.type==capstone.CS_OP_MEM and op.mem.base==capstone.x86_const.X86_REG_RIP for op in ins.operands):raise AssertionError('Unexpected Era dependency')
  if ins.group(capstone.CS_GRP_JUMP):
   target=ins.operands[0].imm
   if target==0x13E66A1:dest=start+len(body)
   elif target in (0x13E6965,0x13E696A):dest=trap
   else:raise AssertionError('Unexpected Era branch')
   struct.pack_into('<b' if ins.imm_size==1 else '<i',body,ins.address-rva+ins.imm_offset,dest-(start+ins.address-rva+ins.size))
 k=c.WinDLL('kernel32',use_last_error=True)
 k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualProtect.restype=c.c_int
 k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 mem=k.VirtualAlloc(None,0x2000,0x3000,4)
 if not mem:raise OSError('Isolated allocation failed')
 try:
  # Complete leaf function and its original RVA jump table. Its self-base LEA
  # keeps the unmodified table entries valid at this isolated address.
  relic_code=pe.get_data(0x1064C00,0x224);c.memmove(mem,relic_code,len(relic_code))
  era_code=prefix+bytes(body)+suffix;c.memmove(mem+0x800,era_code,len(era_code));c.memmove(mem+0x800+trap,b'\xcc',1)
  old=c.c_uint()
  if not k.VirtualProtect(mem,0x2000,0x20,c.byref(old)):raise OSError('Isolated executable protection failed')
  relic=c.WINFUNCTYPE(c.c_int,c.c_ubyte)(mem)
  for raw in range(256):
   if relic(raw)!=relic_level(raw):raise AssertionError('Native relic conversion mismatch')
  era=c.WINFUNCTYPE(c.c_float,c.c_void_p)(mem+0x800)
  target=c.create_string_buffer(0x100);unit=c.create_string_buffer(0xe0);struct.pack_into('<Q',target,0x98,c.addressof(unit))
  rng=random.Random(0x13E6641)
  for case in range(args.cases):
   level=(0,1,-1,16777217,2147483647,-2147483648)[case%6] if case%3 else rng.randrange(-2147483648,2147483648)
   struct.pack_into('<i',unit,0xd4,level);actual=era(target)
   if struct.pack('<f',actual)!=struct.pack('<f',f32(level)):raise AssertionError('Native Era field query mismatch')
  print(json.dumps(dict(relicByteCases=256,eraFieldCases=args.cases,mismatches=0,sourceSHA256=HASH,gameProcessAccess=False,scope='Unmodified relic byte-to-level leaf plus original Era field read/CVTDQ2PS with controlled nonnull UnitDO; excludes factory inputs, selector flags, targeting, callbacks and whole encounters.')))
 finally:k.VirtualFree(mem,0,0x8000);pe.close()

if __name__=='__main__':main()
