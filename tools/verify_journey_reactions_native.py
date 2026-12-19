"""Isolated native counter-roll comparison, Windows x64 only.

Dummy memory in Python's process; never opens or modifies the game process.
Verifies float32 chance comparison, not RNG order, tactic pools or full phases.
"""
import ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
import pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_reactions import passed
from journey_damage import f32

def main():
 if sys.platform!='win32':raise SystemExit('Windows x64 is required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':raise SystemExit('Native build differs; fixed offsets were not executed')
 pe=pefile.PE(str(source),fast_load=True);mem=None;k=c.WinDLL('kernel32',use_last_error=True)
 k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 try:
  body=bytearray(pe.get_data(0x1c49917,11));finish=pe.get_data(0x1c49927,3)
  if body[:4]!=bytes.fromhex('f30f5905') or body[8:]!=bytes.fromhex('0f2fc6') or finish!=bytes.fromhex('0f97c0'):raise AssertionError('Native counter comparison changed')
  constant=pe.get_data(0x1c4991f+struct.unpack_from('<i',body,4)[0],4)
  if struct.unpack('<f',constant)[0]!=100:raise AssertionError('Native counter chance scale changed')
  # Preserve XMM6, convert the observed integer roll into it, then execute
  # original MULSS/COMISS/SETA. Relocate only the read-only chance scalar.
  prefix=bytes.fromhex('4883ec180f113424660f6ef20f5bf6');suffix=bytes.fromhex('0f1034244883c418c3')
  constant_offset=len(prefix)+len(body)+len(finish)+len(suffix)
  struct.pack_into('<i',body,4,constant_offset-(len(prefix)+8))
  wrapper=prefix+body+finish+suffix+constant
  mem=k.VirtualAlloc(None,len(wrapper),0x3000,4)
  if not mem:raise OSError('Local harness allocation failed')
  c.memmove(mem,bytes(wrapper),len(wrapper));old=c.c_uint()
  if not k.VirtualProtect(mem,len(wrapper),0x20,c.byref(old)):raise OSError('Local harness protection failed')
  predicate=c.WINFUNCTYPE(c.c_bool,c.c_float,c.c_int)(mem);rng=random.Random(741528)
  cases=[(f32(chance),roll) for chance in (-2,0,.01,.25,.5,.99,1,2) for roll in range(100)]
  cases.extend((f32(rng.randrange(-20000,30001)/10000),rng.randrange(100)) for _ in range(10000))
  for chance,roll in cases:
   if predicate(chance,roll)!=passed(chance,roll):raise AssertionError('Native counter-roll comparison mismatch')
  print(json.dumps(dict(cases=len(cases),mismatches=0,gameProcessAccess=False,scope='Float32 counter chance multiplication and strict integer-roll comparison only')))
 finally:
  if mem:k.VirtualFree(mem,0,0x8000)
  pe.close()

if __name__=='__main__':main()
