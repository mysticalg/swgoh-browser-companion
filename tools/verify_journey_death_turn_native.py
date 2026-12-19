"""Verify State37 dead-opening continuation against original native handlers.

Copies ResetSpeedForCurrentUnit and StartPlayerUnitMove; dead current units
execute the real write/branch path. Allocation, messaging/view and evaluator
callees are controlled observation hooks. No account or game-process access.
"""
import argparse,ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
from types import SimpleNamespace
import capstone,pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_death_turns import continue_dead_opening
from journey_lifecycle import TurnMachine
from journey_turns import ActionState,RoundState

HASH='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6'
BLOCKS={0x19BAB10:(0,0x5C),0x19B1B60:(0x1000,0x32B)}

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cases',type=int,default=10000);args=parser.parse_args()
 if sys.platform!='win32' or c.sizeof(c.c_void_p)!=8:raise SystemExit('Windows x64 required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!=HASH:raise SystemExit('Native build differs; nothing executed')
 pe=pefile.PE(str(source),fast_load=True);cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);cs.detail=True
 if struct.unpack('<i',pe.get_data(0x19ACA10+(37-2)*4,4))[0]!=0x19AAF68:raise AssertionError('State37 jump-table entry differs')
 branch=pe.get_data(0x19AAF68,10)
 if branch[:6]!=bytes.fromhex('33d2488bcfe8') or 0x19AAF72+struct.unpack_from('<i',branch,6)[0]!=0x19BAB10:raise AssertionError('State37 handler dispatch differs')
 k=c.WinDLL('kernel32',use_last_error=True);k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualProtect.restype=c.c_int;k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint];k.VirtualFree.restype=c.c_int
 mem=k.VirtualAlloc(None,0x10000,0x3000,4)
 if not mem:raise OSError('Isolated allocation failed')
 machine=c.create_string_buffer(0x180);context=c.create_string_buffer(0x300);unit=c.create_string_buffer(0x300);previous=c.create_string_buffer(0x20);dummy=c.create_string_buffer(0x200);closure=c.create_string_buffer(0x40)
 callbacks=[];events=[];errors=[]
 def read(b,o,fmt):return struct.unpack_from(fmt,b,o)[0]
 def ptr(b,o,t):struct.pack_into('<Q',b,o,c.addressof(t))
 def snapshot(label):events.append((label,read(unit,0x208,'<f'),read(unit,0x20C,'<f'),bool(machine.raw[0xA0]),read(machine,0x68,'<Q')==c.addressof(unit),bool(unit.raw[0x210])))
 def notify(a,b,d,e):
  if a==18:snapshot('hide')
  elif a==40:snapshot('view')
  else:raise AssertionError('Unexpected messaging slot')
 def setter(a,b,d,e):struct.pack_into('<f',unit,0x208,0);snapshot('speed')
 handlers={0x360FD0:lambda*a:0,0x35CEC0:lambda*a:0,0x3A87D0:lambda*a:c.addressof(closure),0x5650:notify,0x1C51FF0:setter,0x19B8340:lambda*a:snapshot('evaluate')}
 def bridge(fn):
  def call(a,b,d,e):
   try:return fn(a,b,d,e) or 0
   except Exception as error:errors.append(repr(error));return 0
  cb=c.WINFUNCTYPE(c.c_uint64,c.c_uint64,c.c_uint64,c.c_uint64,c.c_uint64)(call);callbacks.append(cb)
  return b'\x48\xb8'+struct.pack('<Q',c.cast(cb,c.c_void_p).value)+b'\xff\xe0'
 try:
  stubs=0x2000;slot=0x4000;destinations={rva:offset for rva,(offset,_) in BLOCKS.items()}
  for rva,(offset,length) in BLOCKS.items():
   body=bytearray(pe.get_data(rva,length))
   for ins in cs.disasm(body,rva):
    off=ins.address-rva
    if ins.mnemonic in ('call','jmp') and ins.operands[0].type==capstone.CS_OP_IMM:
     target=ins.operands[0].imm
     if not rva<=target<rva+length:
      if target not in destinations:
       code=bridge(handlers[target]) if target in handlers else b'\xcc';c.memmove(mem+stubs,code,len(code));destinations[target]=stubs;stubs+=16
      struct.pack_into('<i',body,off+ins.imm_offset,destinations[target]-offset-off-ins.size)
    for op in ins.operands:
     if op.type!=capstone.CS_OP_MEM or op.mem.base!=capstone.x86_const.X86_REG_RIP:continue
     struct.pack_into('<i',body,off+ins.disp_offset,slot-offset-off-ins.size)
     if op.size==1:c.memset(mem+slot,1,1)
     elif op.size==8:struct.pack_into('<Q',(c.c_ubyte*8).from_address(mem+slot),0,c.addressof(dummy))
     else:raise AssertionError('Unexpected RIP-relative input')
     slot+=16
   c.memmove(mem+offset,bytes(body),len(body))
  old=c.c_uint()
  if not k.VirtualProtect(mem,0x3000,0x20,c.byref(old)):raise OSError('Isolated protection failed')
  native=c.WINFUNCTYPE(None,c.c_void_p)(mem);rng=random.Random(0x19BAB10)
  for case in range(args.cases):
   c.memset(c.addressof(machine),0,len(machine));c.memset(c.addressof(unit),0,len(unit));events.clear();errors.clear()
   fill=rng.choice((0.,1000.,rng.random()*1400));overflow=rng.random()*2500
   ptr(machine,0x78,context);ptr(machine,0x68,previous);ptr(context,0x248,unit);ptr(context,0xB0,dummy);ptr(context,0x188,dummy)
   struct.pack_into('<i',unit,0xC0,-(case%17) if case%2 else -1);struct.pack_into('<ff',unit,0x208,fill,overflow);unit[0x210]=b'\x01'
   # Native fixture values are rounded before both implementations read them.
   values=read(unit,0x208,'<f'),read(unit,0x20C,'<f');pyunit=SimpleNamespace(id='dead',health=read(unit,0xC0,'<i'),speed_fill=values[0],speed_overflow=values[1]);pymachine=TurnMachine('dead',last_unit='previous');pyround=RoundState();actions={'dead':ActionState('dead',awaiting_opening=True)};expected=[]
   def record(label):expected.append((label,pyunit.speed_fill,pyunit.speed_overflow,pyround.move_started,pymachine.last_unit=='dead',actions['dead'].awaiting_opening))
   continue_dead_opening(pymachine,pyunit,pyround,actions,notify_speed=lambda u:record('speed'),hide_messaging=lambda:record('hide'),start_ability_view=lambda:record('view'),evaluate=lambda:record('evaluate'))
   native(c.addressof(machine))
   if errors or events!=expected:raise AssertionError(f'Native State37 differs in case{case}: {errors} {events} != {expected}')
  print(json.dumps(dict(cases=args.cases,mismatches=0,sourceSHA256=HASH,gameProcessAccess=False,scope='Original State37 dispatch and dead-opening reset/start handlers: meter writes, callback ordering, move latch, last unit, awaiting-opening clear and evaluator invocation. Evaluator, view, allocation and messaging are controlled; excludes living restart, full FSM scheduler and live battles.')))
 finally:k.VirtualFree(mem,0,0x8000);pe.close()

if __name__=='__main__':main()
