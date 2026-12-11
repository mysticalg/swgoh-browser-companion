"""Compare ProcessCritChance against source-checked native code in isolation.

Executes the original 0.41.1 function with controlled stat-query objects and
constants, plus one observation hook that records the calculated chance before
its original RNG loop. No game process, remote calls or account actions.
"""
import argparse,ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
import capstone,pefile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_damage as damage
from journey_rng import JavaRandom
from journey_native_stats import PROTOCOL_TO_INTERNAL

SOURCE_HASH='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6'
RVA=0x13DAE10
SIZE=0x3FB
CAPTURE=0x13DB183
CAPTURE_INSTRUCTION=bytes.fromhex('49ba6de6ecde05000000')
FAMILIES={
 'physical':dict(rating_mod=0x23B0,level_min=0x23A4,level_max=0x23A0,per_level=0x23A8,base_chance=0x23BC),
 'special':dict(rating_mod=0x2398,level_min=0x238C,level_max=0x2388,per_level=0x2390,base_chance=0x23B4),
}
CAPTURED=dict(rating_mod=2400.0,level_min=0.0,level_max=damage.f32(.15),per_level=damage.f32(.01),base_chance=damage.f32(.1))

class Unit:
 def __init__(self,level,stats):self.level=level;self.stats=stats
 def stat(self,id):return self.stats[id]

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cases',type=int,default=20000);args=parser.parse_args()
 if sys.platform!='win32' or c.sizeof(c.c_void_p)!=8:raise SystemExit('Windows x64 is required')
 if args.cases<100:raise SystemExit('At least 100 cases are required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!=SOURCE_HASH:raise SystemExit('Native build differs; nothing was executed')
 pe=pefile.PE(str(source),fast_load=True)
 cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);cs.detail=True
 body=bytearray(pe.get_data(RVA,SIZE));instructions=list(cs.disasm(body,RVA))
 if sum(i.size for i in instructions)!=SIZE:raise AssertionError('Native instruction decode was incomplete')
 if bytes(body[CAPTURE-RVA:CAPTURE-RVA+10])!=CAPTURE_INSTRUCTION:raise AssertionError('Native chance observation site differs')
 hooks={
  # Controlled GetStatValue: internal stat ID in DL; explicit fixture values.
  0x1C3EE20:bytes.fromhex('0fb6c2f30f10848100030000c3'),
  0x360FD0:b'\xc3',0x35CEC0:b'\xc3',0x355A40:b'\xcc',
 }
 k=c.WinDLL('kernel32',use_last_error=True)
 k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualProtect.restype=c.c_int
 k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint];k.VirtualFree.restype=c.c_int
 size=0x8000;mem=k.VirtualAlloc(None,size,0x3000,4)
 if not mem:raise OSError('Isolated code allocation failed')
 try:
  view=(c.c_ubyte*size).from_address(mem);hook_offsets={target:0x1000+index*0x80 for index,target in enumerate(hooks)};slot=0x2000
  for ins in instructions:
   offset=ins.address-RVA
   if ins.mnemonic=='call' and ins.operands[0].type==capstone.CS_OP_IMM:
    target=ins.operands[0].imm
    if target not in hooks:raise AssertionError(f'Unexpected native callee {target:x}')
    struct.pack_into('<i',body,offset+ins.imm_offset,hook_offsets[target]-offset-ins.size)
   for operand in ins.operands:
    if operand.type!=capstone.CS_OP_MEM or operand.mem.base!=capstone.x86_const.X86_REG_RIP:continue
    original=ins.address+ins.size+operand.mem.disp
    struct.pack_into('<i',body,offset+ins.disp_offset,slot-offset-ins.size)
    if operand.size==1:view[slot]=1 # skip metadata initialization
    elif operand.size==8:struct.pack_into('<Q',view,slot,mem+0x3000) # initialized dummy class
    elif operand.size==4:
     data=pe.get_data(original,4)
     if struct.unpack('<f',data)[0] not in (1.0,100.0):raise AssertionError('Unexpected native floating constant')
     c.memmove(mem+slot,data,4)
    else:raise AssertionError('Unexpected RIP-relative operand width')
    slot+=16
  struct.pack_into('<i',view,0x30E4,1)
  # Original chance arithmetic remains intact. A temporary CALL stores XMM6,
  # then executes the exact replaced MOVABS R10 before returning to the RNG.
  observer=0x1800;chance_slot=0x4000
  observe=bytearray(bytes.fromhex('f30f1135')+struct.pack('<i',chance_slot-observer-8)+CAPTURE_INSTRUCTION+b'\xc3')
  off=CAPTURE-RVA
  body[off:off+10]=b'\xe8'+struct.pack('<i',observer-off-5)+b'\x90'*5
  c.memmove(mem,bytes(body),len(body));c.memmove(mem+observer,bytes(observe),len(observe))
  for target,code in hooks.items():c.memmove(mem+hook_offsets[target],code,len(code))
  old=c.c_uint()
  if not k.VirtualProtect(mem,0x2000,0x20,c.byref(old)):raise OSError('Isolated code protection failed')
  native=c.WINFUNCTYPE(c.c_bool,c.c_void_p,c.c_void_p,c.c_void_p)(mem)
  module=c.create_string_buffer(0x60);effect=c.create_string_buffer(0x60);definition=c.create_string_buffer(0x100);constants=c.create_string_buffer(0x2600);context=c.create_string_buffer(0x180);rng_object=c.create_string_buffer(0x20)
  actors=[c.create_string_buffer(0x400) for _ in range(2)];unit_dos=[c.create_string_buffer(0x30) for _ in actors]
  def ptr(buffer,offset,target):struct.pack_into('<Q',buffer,offset,c.addressof(target))
  ptr(module,0x10,constants);ptr(module,0x30,effect);ptr(module,0x38,context);ptr(effect,0x38,definition);ptr(context,0x160,rng_object)
  for actor,unit_do in zip(actors,unit_dos):ptr(actor,0x98,unit_do)
  randomizer=random.Random(RVA);counts={'physical':0,'special':0,'unmitigable':0,'critical':0,'notCritical':0};observed=0
  for case in range(args.cases):
   dtype=1+case%3;family='physical' if dtype==2 else 'special'
   families={name:dict(CAPTURED) for name in FAMILIES}
   if case%4==0:
    # Distinct families expose accidental physical/special constant swaps.
    for name in families:
     families[name]=dict(rating_mod=randomizer.choice((1200.,2400.,4800.)),level_min=damage.f32(randomizer.uniform(-.2,0)),level_max=damage.f32(randomizer.uniform(0,.3)),per_level=damage.f32(randomizer.uniform(0,.02)),base_chance=damage.f32(randomizer.uniform(0,.2)))
   for name,offsets in FAMILIES.items():
    for key,offset in offsets.items():struct.pack_into('<f',constants,offset,families[name][key])
   stats=[];levels=[]
   for index,actor in enumerate(actors):
    level=randomizer.randrange(1,86);levels.append(level);struct.pack_into('<i',unit_dos[index],0x10,level)
    values={id:0. for id in PROTOCOL_TO_INTERNAL}
    for id in (14,15,39,40):values[id]=damage.f32(randomizer.uniform(-100,6000))
    for id in (21,22,35,36):values[id]=damage.f32(randomizer.uniform(-.5,1.5))
    for id,value in values.items():struct.pack_into('<f',actor,0x300+PROTOCOL_TO_INTERNAL[id]*4,value)
    stats.append(values)
   # Include exact integer-percent boundaries as well as general float inputs.
   if case%5==0:
    levels[1]=levels[0];struct.pack_into('<i',unit_dos[1],0x10,levels[0]);families[family].update(level_min=0.,level_max=0.,base_chance=0.)
    for key in ('level_min','level_max','base_chance'):struct.pack_into('<f',constants,FAMILIES[family][key],0)
    for index in range(2):
     for id in (14,15,39,40,21,22,35,36):stats[index][id]=0.;struct.pack_into('<f',actors[index],0x300+PROTOCOL_TO_INTERNAL[id]*4,0.)
    id=21 if dtype==2 else 22;value=damage.f32((case%101)/100);stats[0][id]=value;struct.pack_into('<f',actors[0],0x300+PROTOCOL_TO_INTERNAL[id]*4,value)
   # Original Vulnerable is -5000 avoidance; immunity/combined modifiers
   # can be positive. These remain explicit queried values, not a stat-getter
   # or effect-application parity claim.
   if case%7 in (1,2):
    for id,value in ((35,(-5000.,0.,5000.,10000.)[(case//7)%4]),(36,(10000.,5000.,0.,-5000.)[(case//7)%4])):
     stats[1][id]=value;struct.pack_into('<f',actors[1],0x300+PROTOCOL_TO_INTERNAL[id]*4,value)
   definition[0x1D]=bytes([dtype-1]);seed=randomizer.randrange(1<<48);struct.pack_into('<Q',rng_object,0x10,seed);struct.pack_into('<f',view,chance_slot,-999)
   expected_chance=damage.unit_critical_chance(Unit(levels[0],stats[0]),Unit(levels[1],stats[1]),dtype,families[family])
   reference=JavaRandom(0);reference.seed=seed
   expected=False if expected_chance is None else damage.critical_roll(expected_chance,reference.next_int(100))
   actual=native(c.addressof(module),c.addressof(actors[0]),c.addressof(actors[1]))
   actual_seed=struct.unpack_from('<Q',rng_object,0x10)[0];actual_chance=struct.unpack_from('<f',view,chance_slot)[0]
   if actual!=expected or actual_seed!=reference.seed:raise AssertionError(f'Native critical result/RNG differs in case {case}: {actual}/{actual_seed} != {expected}/{reference.seed}')
   if expected_chance is None:
    if actual_chance!=-999:raise AssertionError('Unmitigable branch executed a chance draw')
   else:
    if struct.pack('<f',actual_chance)!=struct.pack('<f',expected_chance):raise AssertionError(f'Native critical chance differs in case {case}: {actual_chance} != {expected_chance}')
    observed+=1
   counts['unmitigable' if dtype==1 else family]+=1;counts['critical' if actual else 'notCritical']+=1
  print(json.dumps(dict(cases=args.cases,exactChanceComparisons=observed,branches=counts,mismatches=0,sourceSHA256=SOURCE_HASH,gameProcessAccess=False,scope='Original ProcessCritChance arithmetic, type/stat/constant selection, RNG and strict comparison with controlled stat getter/objects and an XMM6 observation hook. Does not verify GetStatValue, battle RNG call order, complete damage, detonation lifecycle or live quest progress.')))
 finally:k.VirtualFree(mem,0,0x8000);pe.close()

if __name__=='__main__':main()
