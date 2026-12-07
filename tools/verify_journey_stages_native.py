"""Original encounter override/final-stage routing leaves in isolated memory.

No game-process access or account operations. This does not execute the native
EndRound/cutscene/cleanup/load/record callbacks or prove complete transitions.
"""
import ctypes as c,hashlib,json,struct,sys
from pathlib import Path
import capstone,pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_stages as stages


def main():
 if sys.platform!='win32':raise SystemExit('Windows x64 is required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':raise SystemExit('Native build differs; original bytes were not executed')
 pe=pefile.PE(str(source),fast_load=True);cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);cs.detail=True
 target=struct.unpack('<I',pe.get_data(0x19aca10+(42-2)*4,4))[0]
 if target!=0x19ab050:raise AssertionError('Original stage42 handler differs')
 instructions=list(cs.disasm(pe.get_data(target,0x10),target))
 if instructions[0].mnemonic!='mov' or instructions[0].operands[1].imm!=44 or instructions[-1].operands[0].imm!=0x19a98b0:raise AssertionError('Stage42 does not request44 through SetBattleState')
 kernel=c.WinDLL('kernel32',use_last_error=True);kernel.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];kernel.VirtualAlloc.restype=c.c_void_p
 kernel.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];kernel.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 mem=kernel.VirtualAlloc(None,0x1000,0x3000,4)
 if not mem:raise OSError('Isolated stage-leaf allocation failed')
 try:
  flags=bytes.fromhex('5657488bf9')+pe.get_data(0x19b350b,0x19b355b-0x19b350b)+bytes.fromhex('0fb6c0d1e209d05f5ec3')
  route=bytes.fromhex('4154415756448be1448bfa31f6')+pe.get_data(0x19b397a,0x19b3984-0x19b397a)+bytes.fromhex('89d05e415f415cc3')
  c.memmove(mem,flags,len(flags));c.memmove(mem+0x200,route,len(route));old=c.c_uint()
  if not kernel.VirtualProtect(mem,0x1000,0x20,c.byref(old)):raise OSError('Isolated stage-leaf protection failed')
  native_flags=c.WINFUNCTYPE(c.c_int,c.c_void_p)(mem);native_route=c.WINFUNCTYPE(c.c_int,c.c_int,c.c_int)(mem+0x200)
  machine=c.create_string_buffer(0xa0);flag_cases=0;route_cases=0
  for current in range(6):
   for override in range(6):
    struct.pack_into('<i',machine,0x84,current);struct.pack_into('<i',machine,0x88,override)
    effective=stages.effective_status(current,override);expected=2 if effective==3 else 1 if effective==4 else 0
    if native_flags(c.addressof(machine))!=expected:raise AssertionError('Native terminal override flags differ')
    flag_cases+=1
  for count in range(1,101):
   for following in range(2,count+3):
    expected=51 if following<=count else 50
    if native_route(following,count)!=expected:raise AssertionError('Native encounter-count boundary differs')
    decision=stages.end_decision(2,0,str(following-1),count)
    if int(decision.state)!=expected:raise AssertionError('Stage helper final/continue route differs')
    route_cases+=1
  print(json.dumps(dict(stage42BindingVerified=True,overrideCases=flag_cases,continueFinalCases=route_cases,mismatches=0,gameProcessAccess=False,scope='Original EndEncounter override flags and next-index/count comparison leaves; callback, carryover, loading, record and server behavior excluded')))
 finally:kernel.VirtualFree(mem,0,0x8000);pe.close()


if __name__=='__main__':main()
