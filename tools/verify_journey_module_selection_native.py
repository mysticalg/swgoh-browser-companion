"""Isolated original module-selection body over local structs; no game process IO."""
import ctypes as c
import hashlib,json,random,struct,sys
from pathlib import Path
import pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_rng import JavaRandom


def main():
 if sys.platform!='win32' or c.sizeof(c.c_void_p)!=8:raise SystemExit('Windows x64 required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':raise SystemExit('Native build differs')
 pe=pefile.PE(str(source),fast_load=True)
 kernel=c.WinDLL('kernel32',use_last_error=True)
 kernel.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];kernel.VirtualAlloc.restype=c.c_void_p
 kernel.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)]
 kernel.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 mem=kernel.VirtualAlloc(None,4096,0x3000,4)
 if not mem:raise OSError('Local code allocation failed')
 module=c.create_string_buffer(0x50);context=c.create_string_buffer(0x190)
 streams=[c.create_string_buffer(0x18) for _ in range(5)]
 struct.pack_into('<Q',module,0x38,c.addressof(context))
 for offset,stream in zip((0x160,0x168,0x170,0x178,0x180),streams):struct.pack_into('<Q',context,offset,c.addressof(stream))
 try:
  # No hooks or edits: valid pointers avoid the original null-exception tail.
  code=pe.get_data(0x13df420,0x51);c.memmove(mem,code,len(code))
  # Getter1059E30 and its relative-image-base jump table are self-contained
  # when copied together: the image-base displacement and RVA entries cancel.
  limit_code=pe.get_data(0x1059e30,0x48);c.memmove(mem+0x100,limit_code,len(limit_code))
  c.memmove(mem+0x200,pe.get_data(0x1bcdbe0,0x13),0x13)
  c.memmove(mem+0x240,pe.get_data(0x1bcdc00,0x1c),0x1c);old=c.c_uint()
  if not kernel.VirtualProtect(mem,4096,0x20,c.byref(old)):raise OSError('Local code protection failed')
  native=c.WINFUNCTYPE(None,c.c_void_p)(mem);randoms=random.Random(319462)
  states=[0,1,JavaRandom.MASK,JavaRandom.MASK//2]+[randoms.randrange(JavaRandom.MASK+1) for _ in range(9996)]
  for state in states:
   for i,stream in enumerate(streams):struct.pack_into('<Q',stream,0x10,state if i==0 else 600+i)
   expected=JavaRandom(0);expected.seed=state;roll=expected.next(32)
   native(c.addressof(module))
   assert struct.unpack_from('<i',module,0x44)[0]==roll
   assert struct.unpack_from('<Q',streams[0],0x10)[0]==expected.seed
   assert [struct.unpack_from('<Q',stream,0x10)[0] for stream in streams[1:]]==[601,602,603,604]
  limit=c.WINFUNCTYPE(c.c_bool,c.c_void_p)(mem+0x100);definition=c.create_string_buffer(0x18)
  for selector in range(256):
   struct.pack_into('<B',definition,0x11,selector)
   assert limit(c.addressof(definition))==(selector in (3,5,6,7,8,10)),selector
  from journey_target_rules import force_alignment_from_protocol
  alignment=c.WINFUNCTYPE(c.c_ubyte,c.c_int)(mem+0x200)
  protocol_alignment=c.WINFUNCTYPE(c.c_int,c.c_ubyte)(mem+0x240)
  for value in (1,2,3):assert alignment(value)==force_alignment_from_protocol(value)
  for value in (0,1,2):assert protocol_alignment(value)==value+1
  print(json.dumps(dict(cases=len(states),targetLimitCases=256,alignmentTranslationCases=6,mismatches=0,gameProcessAccess=False,scope='Original module-selection13DF420, target-limit1059E30 and alignment translation1BCDBE0/1BCDC00 bodies; not complete combat or target-filter validation')))
 finally:kernel.VirtualFree(mem,0,0x8000);pe.close()


if __name__=='__main__':main()
