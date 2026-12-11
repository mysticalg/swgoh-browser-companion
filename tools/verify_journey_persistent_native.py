"""Isolated native numeric amount/forced-classification comparison, Windows x64.

Only dummy objects in Python's process. Never accesses the game process.
It does not verify dictionary reduction, lifetimes, event sequencing or a
complete encounter. Classification coefficients are quantized to1e-4.
"""
import ctypes as c,hashlib,json,random,struct,sys
from pathlib import Path
import pefile,capstone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_persistent import numeric_amount,numeric_flags,fixed_persistent_is_buff
from journey_damage import f32

def main():
 if sys.platform!='win32':raise SystemExit('Windows x64 is required')
 source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
 if hashlib.sha256(source.read_bytes()).hexdigest()!='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':raise SystemExit('Native build differs; fixed offsets were not executed')
 pe=pefile.PE(str(source),fast_load=True);k=c.WinDLL('kernel32',use_last_error=True);allocated=[]
 k.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];k.VirtualAlloc.restype=c.c_void_p
 k.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)];k.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
 def leaf(rva,size,result,*args):
  code=pe.get_data(rva,size);mem=k.VirtualAlloc(None,len(code),0x3000,4)
  if not mem:raise OSError('Local harness allocation failed')
  allocated.append(mem);c.memmove(mem,code,len(code));old=c.c_uint()
  if not k.VirtualProtect(mem,len(code),0x20,c.byref(old)):raise OSError('Local harness protection failed')
  return c.WINFUNCTYPE(result,*args)(mem)
 def classifier():
  # Relocate the complete classifier and its original Approximately routine.
  # The latter's metadata-init flag is supplied as initialized, together with
  # a dummy Mathf class/static epsilon. Only domain coefficients0 or >=1e-4
  # are used, so subnormal/flush-to-zero epsilon choices cannot affect results.
  mem=k.VirtualAlloc(None,4096,0x3000,4)
  if not mem:raise OSError('Local classifier allocation failed')
  allocated.append(mem);blob=bytearray(4096);md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);md.detail=True
  for rva,offset,size in ((0x1057150,0,0x17a),(0xc78270,0x200,0x8c)):
   code=bytearray(pe.get_data(rva,size))
   for ins in md.disasm(code,rva):
    if ins.mnemonic=='call' and ins.operands[0].type==capstone.x86.X86_OP_IMM and ins.operands[0].imm==0xc78270:
     struct.pack_into('<i',code,ins.address-rva+ins.imm_offset,0x200-(offset+ins.address-rva+ins.size))
    for op in ins.operands:
     if op.type!=capstone.x86.X86_OP_MEM or op.mem.base!=capstone.x86.X86_REG_RIP:continue
     old=ins.address+ins.size+op.mem.disp
     dest={0xc78274:0x300,0xc7829e:0x300,0xc782a5:0x700,0xc782b0:0x710,0xc782d4:0x720,0xc782e0:0x730}.get(ins.address)
     if dest is None:
      if ins.address==0xc7828d:continue # unreachable metadata init branch
      raise AssertionError('Unexpected native classifier relocation')
     if ins.address in (0xc782a5,0xc782d4,0xc782e0):
      n=16 if ins.address==0xc782a5 else 4;blob[dest:dest+n]=pe.get_data(old,n)
     struct.pack_into('<i',code,ins.address-rva+ins.disp_offset,dest-(offset+ins.address-rva+ins.size))
   blob[offset:offset+size]=code
  blob[0x300]=1;struct.pack_into('<Q',blob,0x710,mem+0x400);struct.pack_into('<Q',blob,0x4b8,mem+0x600);struct.pack_into('<f',blob,0x600,2**-149)
  c.memmove(mem,bytes(blob),len(blob));old=c.c_uint()
  if not k.VirtualProtect(mem,len(blob),0x20,c.byref(old)):raise OSError('Local classifier protection failed')
  return c.WINFUNCTYPE(c.c_bool,c.c_void_p)(mem)
 try:
  amount=leaf(0x10566b0,0x37,c.c_float,c.c_void_p,c.c_float)
  buff=classifier()
  definition=c.create_string_buffer(0x100);effect=c.create_string_buffer(0x40)
  struct.pack_into('<Q',effect,0x38,c.addressof(definition));definition[0x20]=4
  rng=random.Random(382196);count=0
  for _ in range(10000):
   base=f32(rng.randrange(-10000000,10000001)/100);add=f32(rng.randrange(-1000000,1000001)/10000);mult=f32(rng.randrange(-100000,100001)/10000)
   struct.pack_into('<ff',definition,0x24,mult,add)
   if amount(effect,base)!=numeric_amount(base,add,mult):raise AssertionError('Native numeric amount mismatch')
   count+=1
   cm=f32(rng.randrange(-100000,100001)/10000)
   cases=((17,0x4000,{'FORCE_BUFF'},mult,cm,add),(17,0x8000,{'FORCE_DEBUFF'},mult,cm,add),(17,0xc000,{'FORCE_BUFF','FORCE_DEBUFF'},mult,cm,add),(59,0,set(),mult,cm,add),(17,0,set(),mult,cm,add),(49,0,set(),mult,cm,add),(49,0,set(),0,cm,add),(49,0,set(),0,0,add),(49,0,set(),0,0,0),(48,0,set(),mult,cm,add),(54,0,set(),mult,cm,add),(18,0,set(),mult,cm,add),(18,0,set(),0,0,-9999),(16,0,set(),mult,cm,add),(16,0,set(),0,0,.5),(16,0,set(),0,0,-.5),(53,0,set(),0,0,.25),(27,0,set(),mult,cm,add),(27,0,set(),0,0,.5),(27,0,set(),0,0,-.5),(52,0,set(),mult,cm,add),(52,0,set(),0,0,.15),(52,0,set(),0,0,-.15))
   for stat,flags,params,coef,ctx,plus in cases:
    definition[0x21]={59:62,17:18,18:19,49:54,48:53,54:60,16:16,53:59,27:24,52:58}[stat];struct.pack_into('<Q',definition,0xf0,flags);struct.pack_into('<fff',definition,0x24,coef,plus,ctx)
    if buff(definition)!=numeric_flags(stat,plus,coef,params,ctx)[0]:raise AssertionError('Native numeric classification mismatch')
    count+=1
  fixed=0
  for kind,native_kind in ((3,0),(4,1),(6,6),(9,2)):
   definition[0x20]=bytes([native_kind])
   for forced,params in ((0,set()),(0x4000,{'FORCE_BUFF'}),(0x8000,{'FORCE_DEBUFF'}),(0xc000,{'FORCE_BUFF','FORCE_DEBUFF'})):
    for _ in range(256):
     flags=(rng.getrandbits(64)&~0xc000)|forced;struct.pack_into('<Q',definition,0xf0,flags)
     if buff(definition)!=fixed_persistent_is_buff(kind,params):raise AssertionError('Native fixed persistent buff classification mismatch')
     count+=1;fixed+=1
  print(json.dumps(dict(cases=count,fixedPersistentBuffComparisons=fixed,mismatches=0,gameProcessAccess=False,scope='numeric amount, coefficient/forced/taunt and admitted fixed persistent buff classification only')))

 finally:
  for mem in allocated:k.VirtualFree(mem,0,0x8000)
  pe.close()

if __name__=='__main__':main()
