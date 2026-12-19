"""Compare native resistance arithmetic/RNG and FailedChanceRoll in isolation.

Executes source-checked original instruction ranges against controlled buffers.
Does not access the game process, run full target/module/lifecycle code, or
establish a complete encounter RNG stream or account quest progress.
"""
import ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
import capstone,pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_resistance as resistance
from journey_rng import JavaRandom


def main():
 if sys.platform!='win32':raise SystemExit('Windows x64 is required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':raise SystemExit('Native build differs; original bytes were not executed')
 pe=pefile.PE(str(source),fast_load=True);cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);cs.detail=True
 kernel=c.WinDLL('kernel32',use_last_error=True)
 kernel.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];kernel.VirtualAlloc.restype=c.c_void_p
 kernel.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];kernel.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 size=0x8000;mem=kernel.VirtualAlloc(None,size,0x3000,4)
 if not mem:raise OSError('Isolated native verifier allocation failed')
 try:
  # Preserve ABI nonvolatile registers. Source range begins after two stat
  # queries; explicit fixture fields supply their returned float32 values.
  prefix=bytes.fromhex('57564883ec680f297424500f297c2440440f29442430440f294c2420488bf9488bf2488b87880000004c8b8798000000488b8e98000000488b90f0010000f30f10b700030000f3440f108e00030000')
  suffix=bytes.fromhex('440f284c2420440f284424300f287c24400f287424504883c4685e5fc3')
  dummy=c.create_string_buffer(0x100);struct.pack_into('<i',dummy,0xe4,1)
  slot=0x4000
  def relocate(start,length,destination):
   nonlocal slot
   body=bytearray(pe.get_data(start,length))
   for ins in cs.disasm(body,start):
    at=destination+ins.address-start
    if ins.mnemonic=='call' and ins.operands[0].type==capstone.CS_OP_IMM:
     target=ins.operands[0].imm
     if target not in (0x35cec0,0x355a40):raise AssertionError('Unexpected native resistance callee')
     replacement=0x1000 if target==0x35cec0 else 0x1100
     struct.pack_into('<i',body,ins.address-start+ins.imm_offset,replacement-at-ins.size)
    elif ins.group(capstone.CS_GRP_JUMP) and ins.operands[0].type==capstone.CS_OP_IMM:
     target=ins.operands[0].imm
     if not start<=target<start+length:
      if target!=0x1c4f469:raise AssertionError('Unexpected native resistance exit')
      struct.pack_into('<i',body,ins.address-start+ins.imm_offset,0x1100-at-ins.size)
    for operand in ins.operands:
     if operand.type!=capstone.CS_OP_MEM or operand.mem.base!=capstone.x86_const.X86_REG_RIP:continue
     original=ins.address+ins.size+operand.mem.disp
     if operand.size==8:data=struct.pack('<Q',c.addressof(dummy))
     elif operand.size==4:data=pe.get_data(original,4)
     else:raise AssertionError('Unexpected native resistance RIP operand')
     c.memmove(mem+slot,data,len(data));struct.pack_into('<i',body,ins.address-start+ins.disp_offset,slot-at-ins.size);slot+=8
   return body
  fragment=relocate(0x1c4f2d8,0x1c4f442-0x1c4f2d8,len(prefix))
  code=prefix+fragment+suffix;c.memmove(mem,bytes(code),len(code))
  chance=relocate(0x13df480,0x94,0x800);c.memmove(mem+0x800,bytes(chance),len(chance))
  c.memmove(mem+0x1000,b'\xc3',1);c.memmove(mem+0x1100,b'\xcc',1)
  old=c.c_uint()
  if not kernel.VirtualProtect(mem,0x2000,0x20,c.byref(old)):raise OSError('Isolated native verifier protection failed')
  native_resist=c.WINFUNCTYPE(c.c_bool,c.c_void_p,c.c_void_p)(mem)
  native_chance=c.WINFUNCTYPE(c.c_bool,c.c_void_p)(mem+0x800)
  target=c.create_string_buffer(0x400);attacker=c.create_string_buffer(0x400);target_unit=c.create_string_buffer(0x20);attacker_unit=c.create_string_buffer(0x20)
  context=c.create_string_buffer(0x220);constants=c.create_string_buffer(0x2600);random_state=c.create_string_buffer(0x20)
  module=c.create_string_buffer(0x50);effect=c.create_string_buffer(0x50);definition=c.create_string_buffer(0x30)
  def pointer(buffer,offset,value):struct.pack_into('<Q',buffer,offset,c.addressof(value))
  pointer(target,0x88,context);pointer(target,0x98,target_unit);pointer(attacker,0x98,attacker_unit)
  pointer(context,0x1f0,constants);pointer(context,0x160,random_state)
  pointer(module,0x38,context);pointer(module,0x30,effect);pointer(effect,0x38,definition)
  for name,offset in dict(base_chance=0x23dc,level_min=0x2544,level_max=0x2540,per_level=0x2548).items():struct.pack_into('<f',constants,offset,resistance.BUILD_0411[name])
  rng=random.Random(0x1c4f0d0);resistance_cases=4000;chance_cases=0
  for case in range(resistance_cases):
   tenacity=rng.choice((0,.15,.5,1,2,rng.uniform(-2,3)));potency=rng.choice((0,.15,.5,1,2,rng.uniform(-2,3)))
   target_level=rng.randint(1,85);attacker_level=rng.randint(1,85);seed=rng.randrange(1<<48)
   struct.pack_into('<f',target,0x300,tenacity);struct.pack_into('<f',attacker,0x300,potency)
   struct.pack_into('<i',target_unit,0x10,target_level);struct.pack_into('<i',attacker_unit,0x10,attacker_level)
   stream=JavaRandom(seed);struct.pack_into('<Q',random_state,0x10,stream.seed)
   actual=native_resist(c.addressof(target),c.addressof(attacker))
   probability=resistance.resistance_chance(tenacity,potency,target_level,attacker_level,**resistance.BUILD_0411)
   expected=resistance.resisted_roll(probability,stream.next_int(100))
   if actual!=expected or struct.unpack_from('<Q',random_state,0x10)[0]!=stream.seed:raise AssertionError(f'Native resistance/seed differs at case{case}')
  for chance_percent in (0,1,15,50,99,100):
   for _ in range(200):
    stream=JavaRandom(rng.randrange(1<<48));struct.pack_into('<Q',random_state,0x10,stream.seed);struct.pack_into('<B',definition,0x15,chance_percent)
    actual=native_chance(c.addressof(module));expected=resistance.failed_chance_roll(chance_percent,stream)
    if actual!=expected or struct.unpack_from('<Q',random_state,0x10)[0]!=stream.seed:raise AssertionError('Native effect chance/seed differs')
    chance_cases+=1
  print(json.dumps(dict(resistanceCases=resistance_cases,effectChanceCases=chance_cases,mismatches=0,gameProcessAccess=False,scope='Original resistance arithmetic/RNG fragment and complete FailedChanceRoll method against controlled buffers; excludes target selection, early resistance bypasses, complete graph RNG order, encounter lifecycle and account quest progress')))
 finally:kernel.VirtualFree(mem,0,0x8000);pe.close()


if __name__=='__main__':main()
