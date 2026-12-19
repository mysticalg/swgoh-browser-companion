"""Source-checked native queued-update loop versus the local implementation.

Executes only copied19A9B30 with controlled ChangeState and disabled diagnostic
tail hooks. No Unity process, credentials, network, game session or spending.
"""
import ctypes as c
import hashlib,json,random,struct,sys
from copy import deepcopy
from pathlib import Path
import capstone,pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_lifecycle import TurnMachine
from journey_update_runtime import advance_update

class Runtime:
 def __init__(self,machine):self.turn_machine=machine;self.trace=[]
 def _copy(self):return deepcopy(self)

def main():
 if sys.platform!='win32':raise SystemExit('Windows x64 is required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 digest='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6'
 if hashlib.sha256(source.read_bytes()).hexdigest()!=digest:raise SystemExit('Native source differs; no original code executed')
 pe=pefile.PE(str(source),fast_load=True)
 rva=0x19a9b30;body=bytearray(pe.get_data(rva,0x6b))
 cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);cs.detail=True
 kernel=c.WinDLL('kernel32',use_last_error=True)
 kernel.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];kernel.VirtualAlloc.restype=c.c_void_p
 kernel.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)]
 kernel.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 memory=kernel.VirtualAlloc(None,0x1000,0x3000,4)
 if not memory:raise OSError('Local comparison allocation failed')
 observed=[];plan={};errors=[]
 CALLBACK=c.CFUNCTYPE(None,c.c_void_p,c.c_int,c.c_void_p)
 @CALLBACK
 def dispatch(pointer,state,unused):
  try:
   current=c.c_int.from_address(pointer+0x104).value
   waiting=c.c_int.from_address(pointer+0x100).value
   observed.append((state,current,waiting))
   following,skip,pause=plan[state]
   c.c_int.from_address(pointer+0x100).value=following
   if skip:c.c_ubyte.from_address(pointer+0x108).value=1
   if pause:c.c_ubyte.from_address(pointer+0x80).value=1
  except Exception as error:errors.append(str(error))
 hooks={0x19a9ba0:0x200,0x19b7440:0x220}
 replacements=[]
 for ins in cs.disasm(body,rva):
  if ins.mnemonic in ('call','jmp') and ins.operands[0].type==capstone.x86.X86_OP_IMM:
   target=ins.operands[0].imm
   if target not in hooks or ins.imm_size!=4:raise AssertionError('Unexpected native loop call')
   offset=ins.address-rva
   struct.pack_into('<i',body,offset+ins.imm_offset,hooks[target]-(offset+ins.size))
   replacements.append(target)
 if replacements!=[0x19a9ba0,0x19b7440]:raise AssertionError('Native update body differs')
 try:
  c.memmove(memory,bytes(body),len(body))
  bridge=b'\x48\xb8'+struct.pack('<Q',c.cast(dispatch,c.c_void_p).value)+b'\xff\xe0'
  c.memmove(memory+0x200,bridge,len(bridge));c.memmove(memory+0x220,b'\xc3',1)
  old=c.c_uint()
  if not kernel.VirtualProtect(memory,0x1000,0x20,c.byref(old)):raise OSError('Local comparison protection failed')
  execute=c.CFUNCTYPE(None,c.c_void_p,c.c_void_p)(memory)
  rng=random.Random(71234);counts=dict(cases=0,dispatches=0,frameYields=0,suspended=0)
  for _ in range(2000):
   length=rng.randint(1,12);states=list(range(29,29+length));terminal=rng.choice((0,1))
   skip_at=rng.choice([None,*states]);pause_at=rng.choice([None,*states])
   plan.clear();plan.update({state:(states[n+1] if n+1<length else terminal,state==skip_at,state==pause_at) for n,state in enumerate(states)})
   next_state=rng.choice((0,1,29));current=rng.randint(0,130)
   suspended=bool(rng.getrandbits(1));skip=bool(rng.getrandbits(1))
   raw=c.create_string_buffer(0x180);ptr=c.addressof(raw)
   c.c_int.from_address(ptr+0x100).value=next_state;c.c_int.from_address(ptr+0x104).value=current
   c.c_ubyte.from_address(ptr+0x80).value=int(suspended);c.c_ubyte.from_address(ptr+0x108).value=int(skip)
   observed.clear();execute(ptr,None)
   if errors:raise AssertionError(errors)
   expected=(c.c_int.from_address(ptr+0x100).value,c.c_int.from_address(ptr+0x104).value,bool(c.c_ubyte.from_address(ptr+0x108).value),bool(c.c_ubyte.from_address(ptr+0x80).value),list(observed))
   runtime=Runtime(TurnMachine(None,next_state=next_state,current_state=current,skip_frame_on_next_update=skip));seen=[]
   def process(shadow,state):
    m=shadow.turn_machine;seen.append((state,m.current_state,m.next_state))
    following,flag,pause=plan[state];m.next_state=following
    if flag:m.skip_frame_on_next_update=True
    if pause:m.loop_suspended=True
   receipt=advance_update(runtime,loop_suspended=suspended,diagnostics_enabled=False,process_state=process)
   m=runtime.turn_machine
   actual=(m.next_state,m.current_state,m.skip_frame_on_next_update,m.loop_suspended,seen)
   if actual!=expected:raise AssertionError(dict(expected=expected,actual=actual))
   counts['cases']+=1;counts['dispatches']+=len(seen);counts['frameYields']+=receipt['yieldedFrame'];counts['suspended']+=suspended
  print(json.dumps(dict(sourceSha256=digest,rva=hex(rva),length=len(body),mismatches=0,**counts)))
 finally:kernel.VirtualFree(memory,0,0x8000)

if __name__=='__main__':main()
