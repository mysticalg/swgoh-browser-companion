"""Original CheckTargetEvasion arithmetic/RNG/gates with controlled query hooks.

No game-process access. The full source method executes in isolated memory;
ally/category/stun/stat queries are fixture hooks, not a Unity runtime.
"""
import ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
import capstone,pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_evasion as evasion
from journey_rng import JavaRandom


def main():
 if sys.platform!='win32':raise SystemExit('Windows x64 is required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':raise SystemExit('Native build differs; original bytes were not executed')
 pe=pefile.PE(str(source),fast_load=True);cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);cs.detail=True
 hooks={0x83c0:'4c89c0c3',0x15a20:'0fb68200030000c3',0x1c3f9d0:'0fb68101030000c3',0x1aeac90:'0fb64120c3',0x1c3ee20:'0fb6c2f30f10848100040000c3',0x35cec0:'c3',0x360fd0:'c3',0x355a40:'cc',0x2c0d260:'cc'}
 kernel=c.WinDLL('kernel32',use_last_error=True)
 kernel.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];kernel.VirtualAlloc.restype=c.c_void_p
 kernel.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];kernel.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 size=0x8000;mem=kernel.VirtualAlloc(None,size,0x3000,4)
 if not mem:raise OSError('Isolated evasion verifier allocation failed')
 try:
  rva=0x18d3ec0;body=bytearray(pe.get_data(rva,0x4c3));slot=0x4000;hook_offsets={target:0x1000+index*0x40 for index,target in enumerate(hooks)}
  dummy=c.create_string_buffer(0x100);struct.pack_into('<i',dummy,0xe4,1)
  for ins in cs.disasm(body,rva):
   at=ins.address-rva
   if ins.mnemonic=='call' and ins.operands[0].type==capstone.CS_OP_IMM:
    target=ins.operands[0].imm
    if target not in hooks:raise AssertionError('Unexpected native evasion callee')
    struct.pack_into('<i',body,at+ins.imm_offset,hook_offsets[target]-at-ins.size)
   for operand in ins.operands:
    if operand.type!=capstone.CS_OP_MEM or operand.mem.base!=capstone.x86_const.X86_REG_RIP:continue
    original=ins.address+ins.size+operand.mem.disp
    if operand.size==1:data=b'\x01'
    elif operand.size==8:data=struct.pack('<Q',c.addressof(dummy))
    elif operand.size==4:data=pe.get_data(original,4)
    else:raise AssertionError('Unexpected native evasion RIP operand')
    c.memmove(mem+slot,data,len(data));struct.pack_into('<i',body,at+ins.disp_offset,slot-at-ins.size);slot+=8
  c.memmove(mem,bytes(body),len(body))
  for target,code in hooks.items():
   blob=bytes.fromhex(code);c.memmove(mem+hook_offsets[target],blob,len(blob))
  old=c.c_uint()
  if not kernel.VirtualProtect(mem,0x2000,0x20,c.byref(old)):raise OSError('Isolated evasion verifier protection failed')
  native=c.WINFUNCTYPE(c.c_bool,c.c_void_p,c.c_void_p,c.c_void_p,c.c_void_p,c.c_ubyte)(mem)
  controller=c.create_string_buffer(0x60);context=c.create_string_buffer(0x220);constants=c.create_string_buffer(0x2500);random_state=c.create_string_buffer(0x20)
  target=c.create_string_buffer(0x600);attacker=c.create_string_buffer(0x600);target_unit=c.create_string_buffer(0x20);attacker_unit=c.create_string_buffer(0x20);module=c.create_string_buffer(0x30);persistent=c.create_string_buffer(0x30)
  def pointer(buffer,offset,value):struct.pack_into('<Q',buffer,offset,c.addressof(value))
  pointer(controller,0x48,context);pointer(context,0x1f0,constants);pointer(context,0x160,random_state)
  pointer(attacker,0xe8,module);pointer(attacker,0x98,attacker_unit);pointer(target,0x98,target_unit);pointer(target,0x60,persistent)
  offsets={'physical':(0x2430,0x2424,0x2420,0x2428,0x23d4),'special':(0x2408,0x23fc,0x23f8,0x2400,0x23cc)}
  for family,locations in offsets.items():
   for name,offset in zip(('rating_mod','level_min','level_max','per_level','base_chance'),locations):struct.pack_into('<f',constants,offset,evasion.BUILD_0411[family][name])
  class Unit:
   def __init__(self,level,stats):self.level=level;self.stats=stats
   def stat(self,id):return self.stats[id]
  rng=random.Random(rva);cases=6000;skips=0
  for case in range(cases):
   apply_type=rng.randint(1,3);target_level=rng.randint(1,85);attacker_level=rng.randint(1,85)
   struct.pack_into('<i',target_unit,0x10,target_level);struct.pack_into('<i',attacker_unit,0x10,attacker_level)
   target_stats={12:rng.uniform(-50,500),13:rng.uniform(-50,500),19:rng.uniform(-.3,.4),20:rng.uniform(-.3,.4)}
   attacker_stats={37:rng.uniform(-50,500),38:rng.uniform(-50,500),33:rng.uniform(-.3,.4),34:rng.uniform(-.3,.4)}
   for internal,protocol in ((12,12),(13,13),(26,19),(27,20)):struct.pack_into('<f',target,0x400+internal*4,target_stats[protocol])
   for internal,protocol in ((20,37),(21,38),(38,33),(39,34)):struct.pack_into('<f',attacker,0x400+internal*4,attacker_stats[protocol])
   flags=dict(allied=rng.randrange(10)==0,bypass_category=rng.randrange(10)==0,alive=rng.randrange(10)!=0,stunned=rng.randrange(10)==0,fled=rng.randrange(10)==0)
   struct.pack_into('<B',target,0x300,flags['allied']);struct.pack_into('<B',target,0x301,flags['bypass_category']);struct.pack_into('<i',target,0xc0,100 if flags['alive'] else 0);struct.pack_into('<B',persistent,0x20,flags['stunned']);struct.pack_into('<B',target,0x1e8,flags['fled'])
   stream=JavaRandom(rng.randrange(1<<48));struct.pack_into('<Q',random_state,0x10,stream.seed)
   actual=native(c.addressof(controller),c.addressof(dummy),c.addressof(attacker),c.addressof(target),apply_type-1)
   expected=evasion.evasion_decision(Unit(attacker_level,attacker_stats),Unit(target_level,target_stats),apply_type,stream,constants=evasion.BUILD_0411,**flags)
   if actual!=expected or struct.unpack_from('<Q',random_state,0x10)[0]!=stream.seed:raise AssertionError(f'Native evasion/seed differs at case{case}')
   skips+=stream.calls==0
  print(json.dumps(dict(evasionCases=cases,noDrawCases=skips,mismatches=0,gameProcessAccess=False,scope='Complete original CheckTargetEvasion control flow/arithmetic/RNG with controlled ally/category/stun/stat hooks; excludes native targeting-result construction, prepass callbacks, full graph RNG alignment and account progress')))
 finally:kernel.VirtualFree(mem,0,0x8000);pe.close()


if __name__=='__main__':main()
