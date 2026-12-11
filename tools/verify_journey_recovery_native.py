"""Compare native SPEED_FILL recovery with controlled branch dependencies.

Executes hash-checked RecoveryModule.ApplyToTarget in isolated memory. Resist,
modifier aggregation, UI, blackboard and condition callees are fixture hooks.
The finite clamp primitive is controlled; original recovery arithmetic,
overflow branches, result context and callback ordering remain native.
No game-process access, requests, mutations, or full encounter claims.
"""
import argparse,ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
import capstone,pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_recovery import speed_fill
from journey_damage import f32

RVA=0x13E6FA0;SIZE=0x12A2
HASH='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6'

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cases',type=int,default=20000);args=parser.parse_args()
 if sys.platform!='win32' or c.sizeof(c.c_void_p)!=8:raise SystemExit('Windows x64 required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!=HASH:raise SystemExit('Native build differs; nothing executed')
 pe=pefile.PE(str(source),fast_load=True);cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);cs.detail=True
 body=bytearray(pe.get_data(RVA,SIZE));instructions=list(cs.disasm(body,RVA))
 if sum(i.size for i in instructions)!=SIZE:raise AssertionError('Incomplete instruction decoding')
 calls={i.operands[0].imm for i in instructions if i.mnemonic=='call' and i.operands[0].type==capstone.CS_OP_IMM}
 hooks={target:b'\xcc' for target in calls}
 hooks.update({
  0x360FD0:b'\xc3',0x35CEC0:b'\xc3',
  0x1C530F0:bytes.fromhex('f30f108100030000c3'), # explicit source modifier
  0xCB1730:bytes.fromhex('f30f5fc1f30f5dc2c3'), # finite Clamp(x,min,max)
  # SetSpeedFill: assign fill, record old overflow seen by view callback.
  0x1C51FF0:bytes.fromhex('f30f118908020000f30f10810c020000f30f1181d8020000ff81dc020000c3'),
  # TriggerTagDirectedCondition: record native internal condition IDs.
  0x1C51AE0:bytes.fromhex('8b81800200000fb6d289948184020000ff8180020000c3'),
  # SetBlackboardValue observer records actual delta and count.
  0x1C4F470:bytes.fromhex('f30f1199d0020000ff81d4020000c3'),
  0x1C3D8E0:bytes.fromhex('31c0c3'), # both sides0; no hostile PVE aggregate
  0x83C0:bytes.fromhex('31c0c3'), # controlled metadata getter
  0x1C2AC00:b'\xc3', # recovery-record callback
  0x1C4F0D0:bytes.fromhex('0fb681f0020000ff81f4020000c3'), # controlled resistance result/count
  0x1C4C3D0:b'\xc3', # controlled resist-view observer
  0x1C51800:bytes.fromhex('8b81800200000fb6d289948184020000ff8180020000c3'), # tagless condition observer
 })
 k=c.WinDLL('kernel32',use_last_error=True)
 k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualProtect.restype=c.c_int
 k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint];k.VirtualFree.restype=c.c_int
 size=0x10000;mem=k.VirtualAlloc(None,size,0x3000,4)
 if not mem:raise OSError('Isolated allocation failed')
 try:
  view=(c.c_ubyte*size).from_address(mem);hook_offsets={target:0x2000+i*0x40 for i,target in enumerate(sorted(calls))};slot=0x5000
  for ins in instructions:
   off=ins.address-RVA
   if ins.mnemonic=='call' and ins.operands[0].type==capstone.CS_OP_IMM:struct.pack_into('<i',body,off+ins.imm_offset,hook_offsets[ins.operands[0].imm]-off-ins.size)
   for op in ins.operands:
    if op.type!=capstone.CS_OP_MEM or op.mem.base!=capstone.x86_const.X86_REG_RIP:continue
    struct.pack_into('<i',body,off+ins.disp_offset,slot-off-ins.size)
    if op.size==1:view[slot]=1
    elif op.size==8:struct.pack_into('<Q',view,slot,mem+0x6000)
    else:raise AssertionError('Unexpected RIP operand width')
    slot+=16
  struct.pack_into('<i',view,0x60E4,1)
  c.memmove(mem,bytes(body),len(body))
  for target,code in hooks.items():c.memmove(mem+hook_offsets[target],code,len(code))
  old=c.c_uint()
  if not k.VirtualProtect(mem,0x4000,0x20,c.byref(old)):raise OSError('Isolated executable protection failed')
  native=c.WINFUNCTYPE(c.c_float,c.c_void_p,c.c_void_p,c.c_void_p,c.c_float,c.c_void_p,c.c_bool,c.c_bool)(mem)
  module=c.create_string_buffer(0x60);effect=c.create_string_buffer(0x60);definition=c.create_string_buffer(0x100);context=c.create_string_buffer(0x300);constants=c.create_string_buffer(0x2600);owner=c.create_string_buffer(0x400);target=c.create_string_buffer(0x400);dummy=c.create_string_buffer(0x100);tags=c.create_string_buffer(0x30)
  def ptr(b,o,t):struct.pack_into('<Q',b,o,c.addressof(t))
  ptr(module,0x30,effect);ptr(module,0x38,context);ptr(effect,0x38,definition);ptr(definition,0xB8,tags);ptr(context,0x1F0,constants);ptr(context,0x58,dummy);ptr(owner,0x98,dummy);ptr(target,0x98,dummy);ptr(owner,0xE8,dummy);ptr(target,0xE8,dummy)
  definition[0x22]=b'\x01';struct.pack_into('<f',constants,0x2564,1000)
  rng=random.Random(RVA);counts=dict(gain=0,remove=0,zero=0,full=0,clampedLow=0)
  for case in range(args.cases):
   current=f32(rng.uniform(0,1400));overflow=f32(rng.uniform(0,2500));additive=f32(rng.uniform(-100,100));multiplier=f32(rng.uniform(-1,1));context_value=f32(rng.uniform(0,5));context_multiplier=f32(rng.uniform(-.25,.25));maximum_context=bool(case%2);modifier=f32(rng.uniform(0,2))
   if case%7==0:current=1000.;overflow=1250.;multiplier=.2;additive=context_value=0;modifier=1.
   elif case%7==1:current=0.;multiplier=-.2;additive=context_value=0;modifier=1.
   elif case%7==2:multiplier=additive=context_value=0
   struct.pack_into('<fff',definition,0x24,multiplier,additive,context_multiplier);struct.pack_into('<Q',definition,0xF0,0x40|(2 if maximum_context else 0))
   struct.pack_into('<ff',target,0x208,current,overflow);struct.pack_into('<f',owner,0x300,modifier);c.memset(c.addressof(target)+0x280,0,0x60)
   expected=speed_fill(current,overflow,additive=additive,multiplier=multiplier,context_value=context_value,context_multiplier=context_multiplier,context_max_multiplier=maximum_context,modifier=modifier)
   result=native(c.addressof(module),c.addressof(owner),c.addressof(target),context_value,None,False,False)
   actual=struct.unpack_from('<ff',target,0x208);event_count=struct.unpack_from('<i',target,0x280)[0];events=struct.unpack_from('<'+'i'*event_count,target,0x284)
   expected_events=tuple(({65:64,66:65,68:67,69:68}[v]) for v in (expected.intended_condition,expected.actual_condition) if v is not None)
   bb,bb_count,callback_overflow,callback_count=struct.unpack_from('<fifi',target,0x2D0)
   if actual!=(expected.after,expected.after_overflow) or result!=expected.actual or events!=expected_events:raise AssertionError(f'Native recovery mismatch case{case}: {actual}/{result}/{events} != {expected}/{expected_events}')
   if callback_count!=1 or callback_overflow!=overflow:raise AssertionError('View callback did not precede overflow write')
   if bb_count!=int(expected.actual!=0) or bb_count and bb!=expected.actual:raise AssertionError('Native recent-recovery blackboard mismatch')
   counts['gain' if expected.requested>0 else 'remove' if expected.requested<0 else 'zero']+=1;counts['full']+=expected.after==1000;counts['clampedLow']+=expected.after==0
  resistance_cases=0
  # Native concrete branch; ProcessResistance itself is an explicit hook.
  # Check unavoidable, UNRESISTABLE, resist success/failure and both signs.
  for unavoidable in (False,True):
   for unresistable in (False,True):
    for resisted in (False,True):
     for multiplier in (-.3,.3):
      effect[0x10]=bytes([int(unavoidable)])
      struct.pack_into('<Q',definition,0xF0,0x40 if unresistable else 0)
      struct.pack_into('<fff',definition,0x24,multiplier,0,0)
      struct.pack_into('<ff',target,0x208,750,900);struct.pack_into('<f',owner,0x300,1)
      c.memset(c.addressof(target)+0x280,0,0x80);c.memset(c.addressof(owner)+0x280,0,0x80)
      target[0x2F0]=bytes([int(resisted)])
      result=native(c.addressof(module),c.addressof(owner),c.addressof(target),0,None,False,False)
      checked=not unavoidable and not unresistable
      calls=struct.unpack_from('<i',target,0x2F4)[0]
      if calls!=int(checked):raise AssertionError('Native recovery resistance bypass mismatch')
      actual=struct.unpack_from('<ff',target,0x208)
      tc=struct.unpack_from('<i',target,0x280)[0];oc=struct.unpack_from('<i',owner,0x280)[0]
      te=struct.unpack_from('<'+'i'*tc,target,0x284);oe=struct.unpack_from('<'+'i'*oc,owner,0x284)
      if checked and resisted:
       if actual!=(750,900) or result!=0 or te!=(34,) or oe!=(35,):raise AssertionError('Native resisted recovery changed state or lost ordered conditions')
       if struct.unpack_from('<i',target,0x2DC)[0] or struct.unpack_from('<i',target,0x2D4)[0]:raise AssertionError('Resisted recovery invoked fill/blackboard callback')
      else:
       expected=speed_fill(750,900,multiplier=f32(multiplier))
       if actual!=(expected.after,expected.after_overflow) or result!=expected.actual or oc:raise AssertionError('Native passed recovery mismatch')
      resistance_cases+=1
  print(json.dumps(dict(cases=args.cases,resistanceBranchCases=resistance_cases,branches=counts,mismatches=0,sourceSHA256=HASH,gameProcessAccess=False,scope='Original SPEED_FILL arithmetic, overflow, actual result, and callback order with controlled modifier/clamp/UI/blackboard/condition dependencies. Includes concrete resistance bypass and resist-event branches with a controlled ProcessResistance result; excludes real resistance decision, immunity, priority queue, hostile PVE aggregates, general recovery and battle scheduling.')))
 finally:k.VirtualFree(mem,0,0x8000);pe.close()

if __name__=='__main__':main()
