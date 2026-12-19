"""Isolated original damage-context arithmetic; no running game access.

Relocates13DAC07..13DAC19 and13DA35F..13DA3C6 with controlled inputs. The max
health getter is a stub; source damage and context are explicit queried inputs.
Does not verify GetContextValue, GetStatValue, callbacks or whole damage flow.
"""
import argparse,ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
import pefile,capstone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_damage import contextual_source_damage,f32
from journey_persistent import numeric_amount

HASH='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6'
RVA=0x13DA35F
SIZE=0x13DA3C6-RVA

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--cases',type=int,default=20000);args=parser.parse_args()
 if sys.platform!='win32' or c.sizeof(c.c_void_p)!=8:raise SystemExit('Windows x64 required')
 if args.cases<100:raise SystemExit('At least100 comparisons required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!=HASH:raise SystemExit('Native build differs; nothing executed')
 pe=pefile.PE(str(source),fast_load=True);md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);md.detail=True
 body=bytearray(pe.get_data(RVA,SIZE));instructions=list(md.disasm(body,RVA))
 if sum(i.size for i in instructions)!=SIZE:raise AssertionError('Incomplete native instruction decode')
 # Win64 adapter preserves nonvolatile registers; the original body owns all
 # arithmetic. XMM0=source damage, XMM12=context, XMM11=1.0, RCX=definition.
 prefix=bytes.fromhex('53564883ec580f11742420440f115c2430440f116424404889cb488b7120f30f104108f3440f10610cb80000803f66440f6ed8488b4930488b4938')
 suffix=bytes.fromhex('0f28c60f10742420440f105c2430440f106424404883c4585e5bc3')
 start=len(prefix);hook=0x1000;trap=0x1100
 for ins in instructions:
  if any(op.type==capstone.CS_OP_MEM and op.mem.base==capstone.x86_const.X86_REG_RIP for op in ins.operands):raise AssertionError('Unexpected relative data in arithmetic span')
  if ins.mnemonic=='call' or ins.group(capstone.CS_GRP_JUMP):
   if len(ins.operands)!=1 or ins.operands[0].type!=capstone.CS_OP_IMM:raise AssertionError('Unexpected indirect control flow')
   target=ins.operands[0].imm
   if ins.mnemonic=='call':
    if target!=0x1C3EE20:raise AssertionError('Unexpected native callee')
    dest=hook
   elif RVA<=target<RVA+SIZE:dest=start+target-RVA
   else:
    if target not in (0x13DAAA4,0x13DAA9F,0x13DAA9A):raise AssertionError('Unexpected native null branch')
    dest=trap # Nonnull controlled objects never enter these failure branches.
   if ins.imm_size not in (1,4):raise AssertionError('Unexpected branch encoding')
   delta=dest-(start+ins.address-RVA+ins.size)
   struct.pack_into('<b' if ins.imm_size==1 else '<i',body,ins.address-RVA+ins.imm_offset,delta)
 k=c.WinDLL('kernel32',use_last_error=True)
 k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualProtect.restype=c.c_int
 k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint];k.VirtualFree.restype=c.c_int
 mem=k.VirtualAlloc(None,0x2000,0x3000,4)
 if not mem:raise OSError('Isolated allocation failed')
 try:
  blob=prefix+bytes(body)+suffix;c.memmove(mem,blob,len(blob))
  # Original queried-stat * multiplier + additive span, before separate mode
  # and squad modifiers. No stat-query/other-modifier parity is inferred.
  factor_body=pe.get_data(0x13DAC07,0x12)
  factor=prefix+bytes.fromhex('0f28f04889c8')+factor_body+suffix
  c.memmove(mem+0x800,factor,len(factor))
  # Controlled native GetStatValue stand-in returns maxHP and records calls.
  stub=bytes.fromhex('83411401f30f104110c3');c.memmove(mem+hook,stub,len(stub));c.memmove(mem+trap,b'\xcc',1)
  old=c.c_uint()
  if not k.VirtualProtect(mem,0x2000,0x20,c.byref(old)):raise OSError('Isolated code protection failed')
  fn=c.WINFUNCTYPE(c.c_float,c.c_void_p)(mem)
  factor_fn=c.WINFUNCTYPE(c.c_float,c.c_void_p)(mem+0x800)
  module=c.create_string_buffer(0x80);effect=c.create_string_buffer(0x80);definition=c.create_string_buffer(0x100);target=c.create_string_buffer(0x30)
  struct.pack_into('<Q',module,0x20,c.addressof(target));struct.pack_into('<Q',module,0x30,c.addressof(effect));struct.pack_into('<Q',effect,0x38,c.addressof(definition))
  rng=random.Random(RVA);counts={'ordinary':0,'percentage':0}
  for case in range(args.cases):
   percent=bool(case%2)
   damage=f32(rng.randrange(0,100000000)/100)
   maximum=f32(rng.randrange(1,1000000000)/100)
   multiplier=f32(rng.randrange(-10000,50001)/10000)
   context_multiplier=f32(rng.randrange(-50000,50001)/10000)
   context=f32(rng.randrange(-100000,100001)/1000)
   additive=f32(rng.randrange(-100000,100001)/100)
   if case%7==0:context_multiplier=0.
   if case%11==0:context=0.
   if case%13==0:maximum=1000.75
   struct.pack_into('<ff',module,8,damage,context);struct.pack_into('<ff',definition,0x24,multiplier,additive);struct.pack_into('<f',definition,0x2c,context_multiplier);struct.pack_into('<Q',definition,0xf0,4 if percent else 0)
   factor_value=factor_fn(module);expected_factor=numeric_amount(damage,additive,multiplier)
   if struct.pack('<f',factor_value)!=struct.pack('<f',expected_factor):raise AssertionError('Native source factor differs')
   struct.pack_into('<f',module,8,factor_value)
   struct.pack_into('<fI',target,0x10,maximum,0)
   actual=fn(module);expected=contextual_source_damage(expected_factor,maximum,multiplier,context_multiplier,context,percent)
   if struct.pack('<f',actual)!=struct.pack('<f',expected):raise AssertionError(f'Native damage-context mismatch in case{case}: {actual} != {expected}')
   if struct.unpack_from('<I',target,0x14)[0]!=int(percent):raise AssertionError('Native maximum-health query branch differs')
   counts['percentage' if percent else 'ordinary']+=1
  print(json.dumps(dict(cases=args.cases,sourceFactorComparisons=args.cases,branches=counts,mismatches=0,sourceSHA256=HASH,gameProcessAccess=False,scope='Original source-factor and damage-context arithmetic with explicit source/context and a controlled maximum-health getter; not whole damage or encounter parity.')))
 finally:k.VirtualFree(mem,0,0x8000);pe.close()

if __name__=='__main__':main()
