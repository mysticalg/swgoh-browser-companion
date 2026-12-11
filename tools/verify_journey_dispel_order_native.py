"""Original same-type native stat comparator, isolated Windows x64 process."""
import ctypes as c
import hashlib,json,struct,sys
from pathlib import Path
import pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_dispel import stat_order


def main():
 if sys.platform!='win32':raise SystemExit('Windows x64 is required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':raise SystemExit('Original build differs')
 pe=pefile.PE(str(source),fast_load=True);k=c.WinDLL('kernel32',use_last_error=True)
 k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)]
 k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 # Original prologue and unmodified same-type comparison branch. The caller
 # supplies matching type bytes, avoiding metadata/boxing/type-order callees.
 prologue=pe.get_data(0x105c710,10)
 if prologue!=bytes.fromhex('48895c2408574883ec40'):raise AssertionError('Original comparator prologue changed')
 code=prologue+bytes.fromhex('4889d34889cf')+pe.get_data(0x105c773,0x4f)
 mem=k.VirtualAlloc(None,len(code),0x3000,4)
 if not mem:raise OSError('Local comparator allocation failed')
 try:
  c.memmove(mem,code,len(code));old=c.c_uint()
  if not k.VirtualProtect(mem,len(code),0x20,c.byref(old)):raise OSError('Local comparator protection failed')
  compare=c.WINFUNCTYPE(c.c_int,c.c_void_p,c.c_void_p)(mem)
  left=c.create_string_buffer(3);right=c.create_string_buffer(0x13)
  # The original branch reads unboxed self0/1 and boxed other10/11.
  left[0]=4;right[0x10]=4;count=0
  for a in range(256):
   for b in range(256):
    left[1]=a;right[0x11]=b
    actual=compare(left,right);expected=(stat_order(a)>stat_order(b))-(stat_order(a)<stat_order(b))
    if actual!=expected:raise AssertionError({'leftStat':a,'rightStat':b,'native':actual,'model':expected})
    count+=1
  print(json.dumps(dict(cases=count,mismatches=0,gameProcessAccess=False,scope='Unmodified original same-type stat-byte comparison branch only; not type ordering, full dispel or whole combat parity')))
 finally:k.VirtualFree(mem,0,0x8000);pe.close()


if __name__=='__main__':main()
