"""Compare isolated native leader/support predicates, Windows x64 only.

Uses dummy memory in a separate Python process, never the game process.
This verifies the role predicates, not pool construction or leader activation.
"""
import ctypes as c,hashlib,json,sys
from pathlib import Path
import pefile

def main():
 if sys.platform!='win32':raise SystemExit('Windows x64 is required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':raise SystemExit('Native build differs; fixed offsets were not executed')
 pe=pefile.PE(str(source),fast_load=True);k=c.WinDLL('kernel32',use_last_error=True);allocated=[]
 k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 try:
  count=0;dummy=c.create_string_buffer(0x180)
  for rva,role in ((0x1c34d92,0),(0x1c34dac,1)):
   code=pe.get_data(rva,10)
   if code!=bytes.fromhex('80bf48010000')+bytes([role])+bytes.fromhex('0f94c0'):raise AssertionError('Native role predicate changed')
   # Preserve RDI, put the dummy object there, execute the original predicate,
   # then restore RDI. No calls, runtime metadata or game objects are involved.
   wrapper=bytes.fromhex('574889cf')+code+bytes.fromhex('5fc3')
   mem=k.VirtualAlloc(None,len(wrapper),0x3000,4)
   if not mem:raise OSError('Local harness allocation failed')
   allocated.append(mem);c.memmove(mem,wrapper,len(wrapper));old=c.c_uint()
   if not k.VirtualProtect(mem,len(wrapper),0x20,c.byref(old)):raise OSError('Local harness protection failed')
   predicate=c.WINFUNCTYPE(c.c_bool,c.c_void_p)(mem)
   for value in range(256):
    dummy[0x148]=value
    if predicate(dummy)!=(value==role):raise AssertionError('Native role predicate mismatch')
    count+=1
  print(json.dumps(dict(cases=count,mismatches=0,gameProcessAccess=False,scope='Stored squad-role leader/support predicates only; protocol mapping comes from native enum metadata')))
 finally:
  for mem in allocated:k.VirtualFree(mem,0,0x8000)
  pe.close()

if __name__=='__main__':main()
