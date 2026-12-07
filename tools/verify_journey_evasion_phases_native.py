"""Original RollTargetEvasion phase/cache comparison with controlled callees.

Collection operations, condition notifications and CheckTargetEvasion are
explicit fixture callbacks. The original loops, masks and cached reporting
branches execute unchanged. The predicate uses an explicit local RNG stream;
its probability arithmetic has separate native verification. No game access.
"""
import argparse,ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
import capstone,pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_evasion as evasion
from journey_rng import JavaRandom

HASH='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6'
RVA=0x18D3060;SIZE=0xA60

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cases',type=int,default=2000);args=parser.parse_args()
 if sys.platform!='win32' or c.sizeof(c.c_void_p)!=8:raise SystemExit('Windows x64 required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!=HASH:raise SystemExit('Native build differs; nothing executed')
 pe=pefile.PE(str(source),fast_load=True);cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);cs.detail=True
 body=bytearray(pe.get_data(RVA,SIZE));insns=list(cs.disasm(body,RVA))
 k=c.WinDLL('kernel32',use_last_error=True);k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualProtect.restype=c.c_int;k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint];k.VirtualFree.restype=c.c_int
 mem=k.VirtualAlloc(None,0x10000,0x3000,4)
 if not mem:raise OSError('Isolated allocation failed')
 allocated=[];callbacks=[];errors=[];state={}
 def buffer(size=0x200):
  b=c.create_string_buffer(size);allocated.append(b);return c.addressof(b)
 def write(ptr,offset,fmt,value):c.memmove(ptr+offset,struct.pack(fmt,value),struct.calcsize(fmt))
 def read(ptr,offset,fmt):return struct.unpack(fmt,c.string_at(ptr+offset,struct.calcsize(fmt)))[0]
 def pointer(ptr,offset,value):write(ptr,offset,'<Q',value)
 def callback(fn):
  def guarded(a,b,d,e):
   try:return fn(a,b,d,e) or 0
   except Exception as error:errors.append(repr(error));return 0
  cb=c.WINFUNCTYPE(c.c_uint64,c.c_uint64,c.c_uint64,c.c_uint64,c.c_uint64)(guarded);callbacks.append(cb);return c.cast(cb,c.c_void_p).value
 def enum_new(a,b,obj,d):
  key=buffer(0x30);state['iterators'][key]=[list(state['lists'][obj]),-1];return key
 def enum_next(a,b,key,d):
  row=state['iterators'][key];row[1]+=1;return row[1]<len(row[0])
 def enum_current(a,b,key,d):
  rows,index=state['iterators'][key];return rows[index]
 def alloc(a,b,d,e):
  key=buffer();state['sets'][key]=[];return key
 def pooled(a,b,d,e):write(state['queue'],0x20,'<i',0);return state['passed_object']
 def passed_set(obj,target,mask,d):state['passed'][target]=mask
 def passed_get(obj,target,d,e):return state['passed'][target]
 def set_add(obj,target,d,e):
  rows=state['sets'][obj]
  if target in rows:return False
  rows.append(target);return True
 def notify_owner(unit,kind,d,e):state['trace'].append(('event',{43:42,45:44}[kind&255],unit))
 def notify_target(module,target,kind,d):state['trace'].append(('event',{44:43,46:45}[kind&255],target))
 def notify_evaded(module,target,kind,d):state['trace'].append(('event',61,target))
 # Native writes only the low byte of the fifth argument (ApplyTypeEnum).
 predicate_type=c.WINFUNCTYPE(c.c_bool,c.c_void_p,c.c_void_p,c.c_void_p,c.c_void_p,c.c_ubyte)
 @predicate_type
 def check(module,ability,owner,target,kind):
  state['trace'].append(('check',target,kind+1))
  if kind==0 or target in state['allies']:return False
  value=state['rng'].next_int(100);state['draws'].append((target,kind+1,value));return value<state['chance'][target][kind-1]
 callbacks.append(check)
 handlers={
  0x360FD0:lambda*a:0,0x35CEC0:lambda*a:0,0x3527C0:lambda*a:0,
  0x2EDDDE0:pooled,0x3A87D0:alloc,0x3360130:lambda*a:state['evading'].clear(),0x36A53A0:lambda*a:0,
  0x33FBF70:passed_set,0x33F35D0:passed_get,
  0x33A9A30:lambda obj,kind,value,d:state['evading'].__setitem__(kind,value),
  0x33A6360:lambda obj,kind,d,e:state['evading'][kind],
  0x36A8680:set_add,0x36A5D10:lambda obj,target,d,e:target in state['sets'][obj],
  0xF99AE0:lambda obj,kind,d,e:state['typed'].get(kind,0),
  0x1C511F0:notify_owner,0x18D4460:notify_target,0x18D4390:notify_evaded,0x5650:lambda*a:0,
 }
 # Generic interface-enumerator helper is shared; distinct call sites identify
 # its method semantics. Predicate callbacks and collection operations remain
 # controlled, while native call and loop ordering are under comparison.
 sites={
  0x18D33CC:enum_new,0x18D340A:enum_next,0x18D3431:enum_current,
  0x18D347E:lambda*a:state['allow'],
  0x18D372A:enum_new,0x18D376A:enum_next,0x18D3791:enum_current,
 }
 try:
  stubs=0x2000;slot=0x4000
  for ins in insns:
   off=ins.address-RVA
   if ins.mnemonic=='call' and ins.operands[0].type==capstone.CS_OP_IMM:
    target=ins.operands[0].imm
    if target==0x18D3EC0:dest=c.cast(check,c.c_void_p).value
    else:
     fn=sites.get(ins.address,handlers.get(target))
     if fn is None:fn=lambda*a:errors.append('Unexpected native phase callee')
     dest=callback(fn)
    stub=b'\x48\xb8'+struct.pack('<Q',dest)+b'\xff\xe0';c.memmove(mem+stubs,stub,len(stub));struct.pack_into('<i',body,off+ins.imm_offset,stubs-off-ins.size);stubs+=16
   for op in ins.operands:
    if op.type!=capstone.CS_OP_MEM or op.mem.base!=capstone.x86_const.X86_REG_RIP:continue
    struct.pack_into('<i',body,off+ins.disp_offset,slot-off-ins.size)
    if op.size==1:c.memset(mem+slot,1,1)
    elif op.size==8:write(mem+slot,0,'<Q',mem+0x5000)
    else:raise AssertionError('Unexpected RIP-relative dependency')
    slot+=16
  # Generic metadata reads and interface comparison use one initialized class.
  pointer(mem+0x5000,0x20,mem+0x5000);pointer(mem+0x5000,0xC0,mem+0x5400);c.memset(mem+0x5135,1,1);write(mem+0x5000,0xE4,'<i',1)
  for offset in range(0,0x180,8):pointer(mem+0x5400,offset,mem+0x5000)
  c.memmove(mem,bytes(body),len(body));old=c.c_uint()
  if not k.VirtualProtect(mem,0x3000,0x20,c.byref(old)):raise OSError('Isolated protection failed')
  native=c.WINFUNCTYPE(None,c.c_void_p,c.c_void_p)(mem)
  # Interface method6 is module.get_ApplyType; original native dispatch stays.
  get_type=callback(lambda module,*args:read(module,0x20,'<i'))
  module_class=buffer(0x220);iface=buffer(0x20);write(module_class,0x12E,'<H',1);pointer(module_class,0xB0,iface);pointer(iface,0,mem+0x5000);write(iface,8,'<i',0);pointer(module_class,0x198,get_type)
  fixture_rng=random.Random(RVA);total=0;draw_count=0
  for case in range(args.cases):
   allocated_start=len(allocated);controller=buffer();context=buffer(0x380);ability=buffer();definition=buffer();tags=buffer();result=buffer();owner=buffer();pool=buffer();queue=buffer();passed_object=buffer();evading_object=buffer();affected=buffer()
   count=case%7;target_nodes=[buffer() for _ in range(count)];module_kinds=[fixture_rng.randrange(3) for _ in range(1+case%6)];modules=[]
   module_list=buffer(0x20);array=buffer(0x20+8*len(module_kinds));pointer(module_list,0x10,array);write(module_list,0x18,'<i',len(module_kinds));write(array,0x18,'<i',len(module_kinds))
   for index,kind in enumerate(module_kinds):
    module=buffer();pointer(module,0,module_class);write(module,0x20,'<i',kind);modules.append(module);pointer(array,0x20+index*8,module)
   pointer(controller,0x28,module_list);pointer(controller,0x30,owner);pointer(controller,0x38,ability);pointer(controller,0x48,context);pointer(controller,0x58,evading_object);pointer(ability,0x70,definition);pointer(definition,0xA8,tags);pointer(context,0x348,pool);pointer(context,0xA8,context);pointer(pool,0x18,queue);write(queue,0x20,'<i',1);pointer(result,0x10,affected)
   rng=JavaRandom(fixture_rng.randrange(1<<48));reference=JavaRandom(0);reference.seed=rng.seed
   chances={t:(fixture_rng.choice((0,50,100)),fixture_rng.choice((0,50,100))) for t in target_nodes};allies=set(target_nodes[::3]);allow=case%4!=0
   lists={affected:list(target_nodes)};typed={};typed_rows={}
   for kind in range(3):
    rows=[t for t in target_nodes if fixture_rng.randrange(2)];obj=buffer();lists[obj]=rows;typed[kind]=obj;typed_rows[kind+1]=rows
   state.clear();state.update(queue=queue,passed_object=passed_object,passed={},evading={},sets={},iterators={},lists=lists,typed=typed,trace=[],draws=[],rng=rng,chance=chances,allies=allies,allow=allow)
   native(controller,result)
   if errors:raise AssertionError(errors)
   expected_trace=[];expected_draws=[]
   def ref_check(target,kind):
    expected_trace.append(('check',target,kind))
    if kind==1 or target in allies:return False
    value=reference.next_int(100);expected_draws.append((target,kind,value));return value<chances[target][kind-2]
   targeting=evasion.TargetingResult(affected=list(target_nodes),by_type=typed_rows)
   expected=evasion.evasion_prepass(owner,targeting,[k+1 for k in module_kinds],check=ref_check,allow_chance_mechanics=allow,emit=lambda kind,recipient,*args:expected_trace.append(('event',kind,recipient)))
   actual_evading={kind+1:list(state['sets'][key]) for kind,key in state['evading'].items()}
   if state['trace']!=expected_trace or state['passed']!=expected.passed or actual_evading!=expected.evading or state['draws']!=expected_draws or rng.seed!=reference.seed:raise AssertionError(f'Native evasion phase differs in case{case}: {state["trace"]} != {expected_trace}')
   draw_count+=len(expected_draws);total+=1
   del allocated[allocated_start:]
  print(json.dumps(dict(cases=total,orderedDraws=draw_count,mismatches=0,sourceSHA256=HASH,gameProcessAccess=False,scope='Original RollTargetEvasion loops, callback ordering, masks, apply-type caches and once-per-target evaded reporting; controlled collection/predicate callees with explicit RNG. Excludes predicate arithmetic, native stat getters, collection implementation, full abilities and live quest progress.')))
 finally:k.VirtualFree(mem,0,0x8000);pe.close()

if __name__=='__main__':main()
