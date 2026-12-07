"""Source-checked speed cooldown/fill arithmetic against local dummy buffers.

Does not open a game process, produce battle rolls or submit account results.
This compares native arithmetic blocks, not a full turn-selection invocation.
"""
import ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
import pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_turns import speed_cooldown
from journey_damage import f32
from journey_clock import advance_fill

def main():
 if sys.platform!='win32':raise SystemExit('Windows x64 is required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':raise SystemExit('Native build differs; fixed blocks were not executed')
 pe=pefile.PE(str(source),fast_load=True);k=c.WinDLL('kernel32',use_last_error=True);allocated=[]
 k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 def executable(body):
  mem=k.VirtualAlloc(None,len(body),0x3000,4)
  if not mem:raise OSError('Local harness allocation failed')
  allocated.append(mem);c.memmove(mem,body,len(body));old=c.c_uint()
  if not k.VirtualProtect(mem,len(body),0x20,c.byref(old)):raise OSError('Local harness protection failed')
  return mem
 def original(rva,hex):
  expected=bytes.fromhex(hex);body=pe.get_data(rva,len(expected))
  if body!=expected:raise AssertionError('Native speed arithmetic changed')
  return body
 try:
  body=original(0x1d84178,'f30f58c8f30f59cff30f2cc18b53142bd0780c488b43380fbf48183bd17f088bca85d2410f48ce894b14')
  # RCX=context, XMM1=base rate, XMM2=modifier, XMM3=time. The original
  # block expects RBX=context, XMM0=modifier, XMM7=time and R14D=zero.
  # Preserve every touched nonvolatile register, including XMM7.
  shim=bytes.fromhex('5341564883ec180f113c24488bd94533f60f28c20f28fb')
  tail=bytes.fromhex('0f103c244883c418415e5bc3')
  cooldown=c.WINFUNCTYPE(None,c.c_void_p,c.c_float,c.c_float,c.c_float)(executable(shim+body+tail))
  body=original(0x1d84054,'f30f59c7f30f58c6')
  # Float arguments arrive in XMM0/1/2. Supply the original XMM0=speed,
  # XMM6=old fill, XMM7=time and preserve XMM6/XMM7 around the copied block.
  shim=bytes.fromhex('4883ec280f1134240f117c24100f28f00f28c10f28fa')
  tail=bytes.fromhex('0f1034240f107c24104883c428c3')
  fill=c.WINFUNCTYPE(c.c_float,c.c_float,c.c_float,c.c_float)(executable(shim+body+tail))
  context=c.create_string_buffer(0x40);ability=c.create_string_buffer(0x20);struct.pack_into('<Q',context,0x38,c.addressof(ability));rng=random.Random(184178)
  edge_values=(-2147483648,-1,0,1,999,1000,2147483647)
  rates=(-32768,-100,0,1,100,32767);times=(0,.00001,.3,1,2.75,100,65536,1e38)
  cases=[(value,1000,rate,time,modifier) for value in edge_values for rate in rates for time in times for modifier in (-123.5,0,17.25)]
  cases.extend((rng.randrange(-(1<<31),1<<31),rng.randrange(32768),rng.randrange(-32768,32768),rng.uniform(0,10000),rng.uniform(-100,100)) for _ in range(20000))
  cooldown_cases=fill_cases=0
  for value,maximum,rate,time,modifier in cases:
   struct.pack_into('<i',context,0x14,value);struct.pack_into('<h',ability,0x18,maximum);cooldown(context,rate,modifier,time)
   expected=speed_cooldown(value,maximum,rate,time,modifier)
   if struct.unpack_from('<i',context,0x14)[0]!=expected:raise AssertionError('Native speed cooldown arithmetic differs')
   cooldown_cases+=1
  class Unit:
   health=100;fled=False;speed_fill=0;speed_overflow=0;speed=0
   def stat(self,id):return self.speed
  u=Unit()
  for _ in range(20000):
   u.speed_fill=f32(rng.uniform(-1000,10000));u.speed_overflow=f32(rng.uniform(-1000,10000));u.speed=f32(rng.uniform(-100,10000));time=f32(rng.uniform(0,1000))
   actual=(fill(u.speed_fill,max(0,u.speed),time),fill(u.speed_overflow,max(0,u.speed),time));expected=advance_fill(u,time)
   if actual!=expected:raise AssertionError('Native fill arithmetic differs')
   fill_cases+=1
  print(json.dumps(dict(speedCooldownCases=cooldown_cases,fillCases=fill_cases,mismatches=0,gameProcessAccess=False,scope='Original float32 speed cooldown conversion/subtract/clamp and fill multiply/add blocks; no whole-turn, seeded RNG, callback scheduler or quest completion validation')))
 finally:
  for mem in allocated:k.VirtualFree(mem,0,0x8000)
  pe.close()

if __name__=='__main__':main()
