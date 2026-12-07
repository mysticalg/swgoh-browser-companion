"""Verify death event bindings and original native callback-tail ordering.

Uses local dummy objects and controlled subscribers. Does not execute the
complete view/module/FSM lifecycle, access a game process or submit a result.
"""
import ctypes as c,hashlib,json,struct,sys
from pathlib import Path
import capstone,pefile

def main():
 if sys.platform!='win32':raise SystemExit('Windows x64 is required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':raise SystemExit('Native build differs; dispatch was not executed')
 pe=pefile.PE(str(source),fast_load=True);cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);cs.detail=True
 def instruction(rva):return next(cs.disasm(pe.get_data(rva,15),rva))
 def method_reference(rva,encoded):
  i=instruction(rva);operand=i.operands[-1]
  if i.mnemonic!='mov' or operand.type!=capstone.CS_OP_MEM or operand.mem.base!=capstone.x86_const.X86_REG_RIP:raise AssertionError('Native method-reference instruction differs')
  slot=i.address+i.size+operand.mem.disp
  if struct.unpack('<Q',pe.get_data(slot,8))[0]!=encoded:raise AssertionError('Native method reference differs')
 def call(rva,target):
  i=instruction(rva)
  if i.mnemonic!='call' or i.operands[0].type!=capstone.CS_OP_IMM or i.operands[0].imm!=target:raise AssertionError('Native callback subscription differs')
 # MethodDef encodings match addressed metadata tokens+zero-based index:
 # Units.OnUnitDied token0600146A; Fsm.UnitDeathFinished token06000F90.
 method_reference(0x1d7f02b,0x600028d3);call(0x1d7f046,0x1c3d020) # started!
 for reference,site in ((0x1ad8ffd,0x1ad9021),(0x1adcd9d,0x1adcdc1)):
  method_reference(reference,0x60001f1f);call(site,0x1c3cee0) # finished
 for rva,offset in ((0x1c3d020,0x20),(0x1c3cee0,0x18)):
  ins=list(cs.disasm(pe.get_data(rva,0x9c),rva))
  if not any(i.mnemonic=='lock cmpxchg' and any(o.type==capstone.CS_OP_MEM and o.mem.disp==offset for o in i.operands) for i in ins):raise AssertionError('Native event backing field differs')
 events=[];callbacks=[]
 def callback(fn,argc):
  value=c.WINFUNCTYPE(None,*([c.c_void_p]*argc))(fn);callbacks.append(value);return c.cast(value,c.c_void_p).value
 grouped=callback(lambda *a:events.append('grouped death-start subscriber'),3)
 finished=callback(lambda *a:events.append('death-finished subscriber'),3)
 def own_without_killer(owner,event,*rest):
  if (event or 0)&255!=19:raise AssertionError('Native own DEATH enum differs')
  events.append('own DEATH')
 def own_with_killer(owner,effect,killer,event,*rest):
  if (event or 0)&255!=19:raise AssertionError('Native directed DEATH enum differs')
  events.append('own DEATH')
 own={0x1c511f0:callback(own_without_killer,3),0x1c52fb0:callback(own_with_killer,4)}
 k=c.WinDLL('kernel32',use_last_error=True);k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 mem=k.VirtualAlloc(None,0x2000,0x3000,4)
 if not mem:raise OSError('Local dispatch allocation failed')
 try:
  # Preserve the source methods' original stack/nonvolatile-register setup.
  start=bytes.fromhex('534883ec20488bd9')+pe.get_data(0x1c50709,0x23)
  shim=bytes.fromhex('534883ec30488bd948897c2440');body=bytearray(pe.get_data(0x1c5042f,0x5a));hook_offsets={target:0x800+0x20*i for i,target in enumerate(own)}
  for i in cs.disasm(body,0x1c5042f):
   if i.mnemonic=='call' and i.operands[0].type==capstone.CS_OP_IMM:
    target=i.operands[0].imm
    if target not in hook_offsets:raise AssertionError('Unexpected own-death tail callee')
    at=0x100+len(shim)+i.address-0x1c5042f
    struct.pack_into('<i',body,i.address-0x1c5042f+i.imm_offset,hook_offsets[target]-at-i.size)
  finish=shim+body;c.memmove(mem,start,len(start));c.memmove(mem+0x100,bytes(finish),len(finish))
  for target,address in own.items():
   thunk=b'\x48\xb8'+struct.pack('<Q',address)+b'\xff\xe0';c.memmove(mem+hook_offsets[target],thunk,len(thunk))
  old=c.c_uint()
  if not k.VirtualProtect(mem,0x2000,0x20,c.byref(old)):raise OSError('Local dispatch protection failed')
  started_tail=c.WINFUNCTYPE(None,c.c_void_p)(mem);finished_tail=c.WINFUNCTYPE(None,c.c_void_p)(mem+0x100)
  unit=c.create_string_buffer(0x220);start_delegate=c.create_string_buffer(0x48);finish_delegate=c.create_string_buffer(0x48)
  struct.pack_into('<Q',start_delegate,0x18,grouped);struct.pack_into('<Q',finish_delegate,0x18,finished)
  cases=0
  for has_killer in (False,True):
   for has_start in (False,True):
    for has_finish in (False,True):
     c.memset(c.addressof(unit),0,len(unit));events.clear()
     struct.pack_into('<Q',unit,0xc8,c.addressof(unit) if has_killer else 0)
     struct.pack_into('<Q',unit,0x20,c.addressof(start_delegate) if has_start else 0)
     struct.pack_into('<Q',unit,0x18,c.addressof(finish_delegate) if has_finish else 0)
     started_tail(c.addressof(unit));finished_tail(c.addressof(unit))
     expected=(['grouped death-start subscriber'] if has_start else [])+['own DEATH']+(['death-finished subscriber'] if has_finish else [])
     if events!=expected:raise AssertionError('Native phase dispatch differs')
     cases+=1
  print(json.dumps(dict(callbackDispatchCases=cases,sourceBindingsVerified=3,mismatches=0,gameProcessAccess=False,scope='Original UnitDeathStarted event20 tail and UnitDeathFinished own-DEATH/event18 tail; controlled subscribers. No complete view/module, death scheduler, turn/stage or account quest validation')))
 finally:k.VirtualFree(mem,0,0x8000);pe.close()

if __name__=='__main__':main()
