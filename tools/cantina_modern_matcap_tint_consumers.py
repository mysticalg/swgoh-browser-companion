"""Bounded read-only xrefs to the three actual GameAssembly green literals."""
import sys,re,json,struct,hashlib,bisect
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'work/python'))
import pefile,capstone
OUT=ROOT/'work/cantina-modern-matcap-tint';OUT.mkdir(parents=True,exist_ok=True)
def main():
 raw=Path('C:/Program Files/EA Games/SWGoH/GameAssembly.dll').read_bytes();h=hashlib.sha256(raw).hexdigest();assert h=='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6';pe=pefile.PE(data=raw,fast_load=True);pe.parse_data_directories(directories=[3]);mem=pe.get_memory_mapped_image();slots={}
 for index in [22946,22947,22961]:
  pattern=struct.pack('<Q',0xa0000001|(index<<1));slots[index]=[pe.get_rva_from_offset(m.start()) for m in re.finditer(re.escape(pattern),raw)]
 cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);cs.skipdata=True;refs=[];ranges=sorted((e.struct.BeginAddress,e.struct.EndAddress) for e in pe.DIRECTORY_ENTRY_EXCEPTION);starts=[a for a,b in ranges]
 def function(a):
  n=bisect.bisect_right(starts,a)-1;return ranges[n] if n>=0 else (a,a+200)
 for sec in pe.sections:
  if not sec.Characteristics&0x20000000:continue
  for a,size,op,args in cs.disasm_lite(sec.get_data(),sec.VirtualAddress):
   m=re.search(r'\[rip ([+-]) (0x[0-9a-f]+)\]',args)
   if not m:continue
   target=a+size+int(m[2],16)*(1 if m[1]=='+' else -1)
   for index,values in slots.items():
    if target in values:refs.append(dict(literal=index,slotRva=hex(target),rva=hex(a),instruction=op+' '+args,function=list(map(hex,function(a)))))
 for start,end in {tuple(int(v,16) for v in row['function']) for row in refs}:
  text='\n'.join(f'{a:08x} {mem[a:a+n].hex():24} {op} {args}'.rstrip() for a,n,op,args in cs.disasm_lite(mem[start:end],start))+'\n';(OUT/(hex(start)+'-game.asm')).write_text(text,encoding='utf8')
 result=dict(gameAssemblySha256=h,encodedLiteralSlots={str(k):list(map(hex,v)) for k,v in slots.items()},references=refs);(OUT/'game-consumers.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8');print(json.dumps(result))
if __name__=='__main__':main()
