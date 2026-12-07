"""Check original <=16-target priority sort and equal-priority behavior.

Executes original IntroSort, SwapIfGreater and the actual effect comparator
against local fixture objects. Class metadata is controlled and initialized.
Larger sorts trap. No game process, account access or battle claims.
"""
import argparse,ctypes as c,hashlib,itertools,json,random,struct,sys
from pathlib import Path
import capstone,pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_effect_order import sort_targets

HASH='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6'
BLOCKS={0x36DF0A0:(0,0x480),0xF2AA0:(0x1000,0xC6),0x13E0C20:(0x1200,0x66)}

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cases',type=int,default=20000);args=parser.parse_args()
 if sys.platform!='win32' or c.sizeof(c.c_void_p)!=8:raise SystemExit('Windows x64 required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!=HASH:raise SystemExit('Native build differs; nothing executed')
 pe=pefile.PE(str(source),fast_load=True);cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);cs.detail=True
 k=c.WinDLL('kernel32',use_last_error=True);k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualProtect.restype=c.c_int;k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint];k.VirtualFree.restype=c.c_int
 size=0x10000;mem=k.VirtualAlloc(None,size,0x3000,4)
 if not mem:raise OSError('Isolated allocation failed')
 try:
  hooks={0x3527C0:0x1400,0x35CEC0:0x1400,0x355A40:0x1410,0x355A50:0x1410,0x36DF520:0x1410,0x36DF8C0:0x1410}
  destinations={rva:offset for rva,(offset,_) in BLOCKS.items()}|hooks
  for rva,(offset,length) in BLOCKS.items():
   body=bytearray(pe.get_data(rva,length))
   for ins in cs.disasm(body,rva):
    at=ins.address-rva
    if ins.mnemonic=='call' and ins.operands[0].type==capstone.CS_OP_IMM:
     target=ins.operands[0].imm
     if target not in destinations:raise AssertionError(f'Unexpected source callee{target:x}')
     struct.pack_into('<i',body,at+ins.imm_offset,destinations[target]-offset-at-ins.size)
    for op in ins.operands:
     if op.type==capstone.CS_OP_MEM and op.mem.base==capstone.x86_const.X86_REG_RIP:raise AssertionError('Unexpected RIP-relative source dependency')
   c.memmove(mem+offset,bytes(body),len(body))
  c.memmove(mem+0x1400,b'\xc3',1);c.memmove(mem+0x1410,b'\xcc',1)
  old=c.c_uint()
  if not k.VirtualProtect(mem,0x2000,0x20,c.byref(old)):raise OSError('Isolated protection failed')
  native=c.WINFUNCTYPE(None,c.c_void_p,c.c_int,c.c_int,c.c_int,c.c_void_p,c.c_void_p)(mem)
  array=c.create_string_buffer(0x20+16*8);comparison=c.create_string_buffer(0x60);method=c.create_string_buffer(0x30);klass=c.create_string_buffer(0x150);rgctx=c.create_string_buffer(0x100)
  units=[c.create_string_buffer(0xA0) for _ in range(16)];unit_dos=[c.create_string_buffer(0x50) for _ in units];definitions=[c.create_string_buffer(0x180) for _ in units]
  def ptr(b,o,t):struct.pack_into('<Q',b,o,c.addressof(t))
  ptr(method,0x20,klass);ptr(klass,0xC0,rgctx);klass[0x135]=b'\x01';struct.pack_into('<i',klass,0xE4,1)
  ptr(rgctx,0x48,klass);ptr(rgctx,0x70,method);ptr(rgctx,0x78,method);struct.pack_into('<Q',comparison,0x18,mem+0x1200)
  for i in range(16):ptr(units[i],0x98,unit_dos[i]);ptr(unit_dos[i],0x40,definitions[i])
  addresses={c.addressof(unit):i for i,unit in enumerate(units)}
  cases=[tuple(values) for n in range(7) for values in itertools.product((-1,0,1),repeat=n)]
  rng=random.Random(0x13E0C20)
  for _ in range(args.cases):
   count=rng.randrange(17);cases.append(tuple(rng.choice((-2147483648,-1,0,0,0,1,2147483647,rng.randrange(-100,101))) for _ in range(count)))
  counts={str(n):0 for n in range(17)};ties=0
  for values in cases:
   count=len(values);struct.pack_into('<i',array,0x18,count)
   for i,priority in enumerate(values):struct.pack_into('<Q',array,0x20+i*8,c.addressof(units[i]));struct.pack_into('<i',definitions[i],0x170,priority)
   native(c.addressof(array),0,count-1,32,c.addressof(comparison),c.addressof(method))
   actual=[addresses[struct.unpack_from('<Q',array,0x20+i*8)[0]] for i in range(count)]
   expected=sort_targets(range(count),dict(enumerate(values)))
   if actual!=expected:raise AssertionError(f'Native sort differs:{values}: {actual} != {expected}')
   counts[str(count)]+=1;ties+=len(set(values))<len(values)
  print(json.dumps(dict(cases=len(cases),counts=counts,tiedCases=ties,mismatches=0,sourceSHA256=HASH,gameProcessAccess=False,scope='Original <=16-element IntroSort with original SwapIfGreater and SquadPositionPriority comparator; initialized fixture metadata. Not a verification of larger introsort, target qualification, pre-chance order or battle RNG.')))
 finally:k.VirtualFree(mem,0,0x8000);pe.close()

if __name__=='__main__':main()
