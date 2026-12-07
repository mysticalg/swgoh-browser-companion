"""Compare original EvaluateTurnConditions control flow using local hooks.

Copies the source-checked method to isolated memory, relocates metadata slots,
and replaces its callees with controlled observation/callback hooks. This does
NOT execute Unity, complete native death/stage handlers or access an account.
"""
import ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
import capstone,pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import journey_lifecycle as l
import journey_turns as t

def main():
 if sys.platform!='win32':raise SystemExit('Windows x64 is required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':raise SystemExit('Native build differs; evaluator was not executed')
 pe=pefile.PE(str(source),fast_load=True);cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);cs.detail=True
 metadata=source.parent/'SWGoH_Data/il2cpp_data/Metadata/global-metadata.dat';blob=metadata.read_bytes();header=struct.unpack_from('<8I',blob)
 if header[0:2]!=(0xfab11baf,39) or header[3]!=header[4]*4:raise AssertionError('Native string-literal table layout differs')
 literals={0x5887368:'Idle-Battle',0x5887388:'Dead Idle',0x5887350:'Flee Idle',0x58ea720:'uniqueability_cooldown'}
 for slot,expected in literals.items():
  encoded=struct.unpack('<Q',pe.get_data(slot,8))[0];index=(encoded&0x1fffffff)>>1
  if encoded>>28!=10 or not 0<=index<header[4]-1:raise AssertionError('Native string-literal reference differs')
  start,end=struct.unpack_from('<II',blob,header[2]+index*4)
  if not 0<=start<=end<=header[6] or blob[header[5]+start:header[5]+end].decode('utf8')!=expected:raise AssertionError('Native string literal differs')
 rva=0x19b8340;body=bytearray(pe.get_data(rva,0x7e8))
 # Hooks read only explicit fixture fields. Native branch/loop/instruction
 # order stays original. Unsafe/error callees trap instead of entering IL2CPP.
 hooks={
  0x19b82a0:'0fb68128010000c3', # controlled EncounterMayProceed
  0x19b8b80:'8b8124010000898184000000c3', # controlled module/unit status result
  0x83c0:'410fb64020c3', # EncounterOver / IsPvP observed getter
  0x19b2430:'ff812c010000c3', # ProcessCooldowns invocation count
  0x19a9ba0:'899130010000c3', # requested ChangeState
  0x19a98b0:'899100010000c3', # requested NextState
  0x1aeac90:'0fb64120c3', # controlled stun query
  0x1c46dc0:'488b8140010000837820000f9fc0c3', # queue count predicate
  0x1c511f0:'488b81f00200008b91f8020000899034010000ff80380100000fb690a300000089903c010000c3', # END_OF_TURN observer
  0x2c0d560:'c3',0x3527c0:'c3',0x360fd0:'c3',
  0x355a30:'cc',0x355a40:'cc',0x355a50:'cc',0x3b9d030:'cc',
 }
 k=c.WinDLL('kernel32',use_last_error=True)
 k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 mem=k.VirtualAlloc(None,0x10000,0x3000,4)
 if not mem:raise OSError('Local evaluator allocation failed')
 try:
  hook_offsets={target:0x1000+index*0x40 for index,target in enumerate(hooks)};slot=0x4000
  c.memset(mem+0x5000,0,0x800);struct.pack_into('<Q',(c.c_ubyte*0x10000).from_address(mem),0x5020,mem+0x5400);c.memset(mem+0x5535,1,1)
  for ins in cs.disasm(body,rva):
   offset=ins.address-rva
   if ins.mnemonic=='call' and ins.operands[0].type==capstone.CS_OP_IMM:
    target=ins.operands[0].imm
    if target not in hooks:raise AssertionError('Unexpected native evaluator callee')
    struct.pack_into('<i',body,offset+ins.imm_offset,hook_offsets[target]-offset-ins.size)
   for operand in ins.operands:
    if operand.type!=capstone.CS_OP_MEM or operand.mem.base!=capstone.x86_const.X86_REG_RIP:continue
    struct.pack_into('<i',body,offset+ins.disp_offset,slot-offset-ins.size)
    if operand.size==1:c.memset(mem+slot,1,1)
    else:struct.pack_into('<Q',(c.c_ubyte*8).from_address(mem+slot),0,mem+0x5000)
    slot+=8
  c.memmove(mem,bytes(body),len(body))
  for target,hex in hooks.items():
   code=bytes.fromhex(hex);c.memmove(mem+hook_offsets[target],code,len(code))
  old=c.c_uint()
  if not k.VirtualProtect(mem,0x2000,0x20,c.byref(old)):raise OSError('Local evaluator protection failed')
  evaluate=c.WINFUNCTYPE(None,c.c_void_p)(mem)
  def buffer(n):return c.create_string_buffer(n)
  machine=buffer(0x180);context=buffer(0x300);manager=buffer(0xc0);settings=buffer(0x1800);lst=buffer(0x20);array=buffer(0x30);controller=buffer(0x30);module=buffer(0x30)
  units=[buffer(0x320) for _ in range(2)];stuns=[buffer(0x30) for _ in units];queues=[buffer(0x30) for _ in units];unitdos=[buffer(0xa0) for _ in units];definitions=[buffer(0xc0) for _ in units]
  def ptr(b,o,target):struct.pack_into('<Q',b,o,c.addressof(target) if target is not None else 0)
  def integer(b,o,value):struct.pack_into('<i',b,o,value)
  def byte(b,o,value):struct.pack_into('<B',b,o,int(value))
  ptr(context,0x10,controller);ptr(context,0x20,manager);ptr(context,0xa8,module);ptr(context,0x1f0,settings);ptr(manager,0x98,lst);ptr(lst,0x10,array);integer(lst,0x18,2);integer(array,0x18,2)
  for index,u in enumerate(units):
   ptr(array,0x20+8*index,u);ptr(u,0x60,stuns[index]);ptr(u,0x140,queues[index]);ptr(u,0x98,unitdos[index]);ptr(unitdos[index],0x40,definitions[index]);ptr(u,0x2f0,machine);integer(u,0x2f8,index)
  values={str(i):0 for i in range(1,63)};values.update({'1':100,'5':100})
  rng=random.Random(rva);cases=4000
  counts=dict(wait=0,terminal=0,endCondition=0,counter=0)
  for case in range(cases):
   c.memset(c.addressof(machine),0,len(machine));ptr(machine,0x78,context)
   current=rng.choice((0,1,1,1,2,3,4,5));updated=rng.choice((1,1,2,3,4)) if current==1 else current
   override=rng.randrange(6);core=rng.randrange(4);ready=bool(rng.randrange(2)) and current!=0
   over=bool(rng.randrange(2));pvp=bool(rng.randrange(2));prevent=bool(rng.randrange(2));check=bool(rng.randrange(2));started=bool(rng.randrange(2));counter=bool(rng.randrange(2));ended=bool(rng.randrange(2));remove=bool(rng.randrange(2))
   # Deliberately exercise normal tail/counter decisions as well as random
   # short circuits; unconstrained random statuses mostly produce waits.
   if case<1500:
    current=updated=1;override=core=0;ready=True;over=False;started=case%5!=0;counter=case%2==0;ended=case%3==0
   elif case<2500:
    current=1;updated=2+case%3;override=0;core=0;ready=True;over=False
   ptr(context,0x248,units[0]);ptr(machine,0x68,units[0]);integer(machine,0x84,current);integer(machine,0x88,override);byte(machine,0x90,core);struct.pack_into('<f',machine,0x60,12)
   integer(machine,0x124,updated);byte(machine,0x128,ready);byte(machine,0xa0,started);byte(machine,0xa1,counter);byte(machine,0xa3,ended)
   byte(controller,0x20,over);byte(module,0x20,pvp);byte(settings,0x17e1,prevent);byte(settings,0x1ac,check);byte(units[0],0x22f,remove);ptr(units[0],0x230,units[1])
   actors=[];actions=[]
   for index,u in enumerate(units):
    hp=rng.choice((0,100));fled=bool(rng.randrange(2));stunned=bool(rng.randrange(2));taken=rng.randrange(3);maximum=rng.randrange(3);move=rng.randrange(3);queued=rng.randrange(3)
    if case<1500:
     hp=100;fled=stunned=False;taken=maximum=1;move=2;queued=1 if index==1 and case%4==0 else 0
    integer(u,0xc0,hp);byte(u,0x1e8,fled);integer(u,0x138,taken);integer(u,0x13c,maximum);integer(u,0x250,move);byte(stuns[index],0x20,stunned);integer(queues[index],0x20,queued)
    actors.append(j.CombatUnit(id=str(index),side='player' if index==0 else 'opponent',health=hp,alive=hp>0,stats=dict(values),fled=fled,death_required_for_encounter=True,tags={'paralysis_debuff'} if stunned else set()))
    actions.append(t.ActionState(str(index),actions=taken,maximum=maximum,move_state=move,queued=queued))
   runtime=j.CombatRuntime(actors,dict(effect={},ability={}))
   runtime.configure_native_targeting(dict(player=[dict(id='0',slot=0,role=1)],opponent=[dict(id='1',slot=0,role=1)]),dict(player=4,opponent=0))
   runtime.configure_native_turn_state(l.TurnMachine('0',status=current,override=override,core_status=core,last_unit='0',unit_timer=12))
   runtime.action_states={a.id:a for a in actions};runtime.round_state.move_started=started;runtime.round_state.counter_pending=counter;runtime.round_state.end_reached=ended
   runtime.units['0'].remove_on_turn_end=remove;runtime.units['0'].transformed_unit='1'
   # Same controlled callees as the native method. Real predicate/cooldown
   # arithmetic has separate original-code verifiers; no outcome is invented.
   runtime.encounter_checkpoint=lambda **kw:dict(status=updated)
   cooldown_calls=[];runtime._process_turn_cooldowns=lambda owner:cooldown_calls.append(owner)
   views={'0':l.ViewState(True,ready,False),'1':l.ViewState(True,True)}
   runtime.replay_turn_evaluation(views=views,module='pve',time_ran_out=False,portrait_animating=False,encounter_over=over,is_pvp=pvp,prevent_before_move=prevent,check_queues=check)
   evaluate(c.addressof(machine))
   read=lambda o:struct.unpack_from('<i',machine,o)[0]
   m=runtime.turn_machine;events=[row['recipient'] for row in runtime.trace if row.get('event')==32]
   actual=(read(0x84),read(0x100),read(0x130),read(0x12c),read(0x138),read(0x134) if read(0x138) else None,bool(machine.raw[0xa3]),struct.unpack_from('<Q',machine,0x68)[0]==0,struct.unpack_from('<f',machine,0x60)[0])
   expected=(m.status,m.next_state,m.immediate_state or 0,len(cooldown_calls),len(events),int(events[0]) if events else None,runtime.round_state.end_reached,m.last_unit is None,m.unit_timer)
   if actual!=expected:raise AssertionError(f'Native evaluator differs in case {case}: {actual} != {expected}')
   if events and read(0x13c)!=0:raise AssertionError('Native end latch was set before its condition callback')
   counts['terminal']+=bool(m.immediate_state);counts['endCondition']+=bool(events);counts['counter']+=m.next_state==35;counts['wait']+=not m.immediate_state and m.next_state==0
  print(json.dumps(dict(cases=cases,branches=counts,mismatches=0,gameProcessAccess=False,scope='Original EvaluateTurnConditions control flow with controlled readiness/status/stun/getter/callback hooks. No complete death/stage handler, Unity runtime, battle RNG or account quest validation')))
 finally:
  k.VirtualFree(mem,0,0x8000);pe.close()

if __name__=='__main__':main()
