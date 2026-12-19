"""Isolated native condition-threshold math; never opens the game process.

Requires Windows x64 and pefile. Calls only verified leaf paths on local dummy
objects. This is not a native event-dispatch/priority or encounter comparison.
"""
import ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
import pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_conditions import Status

def main():
 if sys.platform!='win32':raise SystemExit('Windows x64 is required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':raise SystemExit('Native build differs; fixed offsets were not executed')
 p=pefile.PE(str(source),fast_load=True);k=c.WinDLL('kernel32',use_last_error=True);allocated=[]
 k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 def leaf(rva,size,result):
  code=p.get_data(rva,size);mem=k.VirtualAlloc(None,len(code),0x3000,4)
  if not mem:raise OSError('Local native harness allocation failed')
  allocated.append(mem);c.memmove(mem,code,len(code));old=c.c_uint()
  if not k.VirtualProtect(mem,len(code),0x20,c.byref(old)):raise OSError('Local harness protection failed')
  return c.WINFUNCTYPE(result,c.c_void_p)(mem)
 try:
  met=leaf(0x1848290,0x2f,c.c_bool);increment=leaf(0x1847b40,4,None)
  condition=c.create_string_buffer(32);status=c.create_string_buffer(48);struct.pack_into('<Q',status,0x10,c.addressof(condition))
  fuzz=random.Random(721663);checked=0
  cases=[(threshold,count) for threshold in (-2147483648,-1,0,1,2,100,2147483647) for count in (-2147483648,-1,0,1,2,99,100,2147483646,2147483647)]
  cases.extend((fuzz.randrange(-(1<<31),1<<31),fuzz.randrange(-(1<<31),1<<31)) for _ in range(10000))
  for threshold,count in cases:
   condition[0x10]=11;struct.pack_into('<i',status,0x1c,threshold);struct.pack_into('<i',status,0x20,count)
   py=Status(dict(conditionType=13,conditionValue=str(threshold)),count=count)
   if met(status)!=py.met():raise AssertionError('Native threshold mismatch')
   increment(status);actual=struct.unpack_from('<i',status,0x20)[0];expected=((count+1+(1<<31))%(1<<32))-(1<<31)
   if actual!=expected:raise AssertionError('Native count wrap mismatch')
   checked+=2
  condition[0x10]=4
  for flag in (False,True):
   status[0x19]=int(flag)
   if met(status)!=Status(dict(conditionType=5,conditionValue='50'),chance_met=flag).met():raise AssertionError('Native chance flag mismatch')
   checked+=1
  print(json.dumps(dict(cases=checked,mismatches=0,gameProcessAccess=False,scope='IsMet threshold/chance flag and count increment only')))
 finally:
  for mem in allocated:k.VirtualFree(mem,0,0x8000)
  p.close()

if __name__=='__main__':main()
