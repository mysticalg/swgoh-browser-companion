"""Pin bounded consumer code and index only this additive namespace."""
import sys,json,hashlib,re
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'work/python'))
import pefile,capstone
OUT=ROOT/'assets/cantina-modern-matcap-tint';WORK=ROOT/'work/cantina-modern-matcap-tint'
sha=lambda b:hashlib.sha256(b).hexdigest()
def dump(p,v):p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n',encoding='utf8',newline='\n')
def main():
 raw=Path('C:/Program Files/EA Games/SWGoH/GameAssembly.dll').read_bytes();assert sha(raw)=='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6';pe=pefile.PE(data=raw,fast_load=True);mem=pe.get_memory_mapped_image();cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);cs.skipdata=True
 code={}
 for label,start,end in [('keyword-copy',0xf9e6e3,0xf9e741),('green-float-copy',0xf9e79f,0xf9e7db),('keyword-enabled-wrapper',0x45291a0,0x45291a0+420),('keyword-disable-wrapper',0x4528ff0,0x4528ff0+420),('keyword-enable-wrapper',0x4528e40,0x4528e40+420)]:
  b=mem[start:end];instructions=list(cs.disasm_lite(b,start));text='\n'.join(f'{a:08x} {mem[a:a+n].hex():24} {op} {args}'.rstrip() for a,n,op,args in instructions)+'\n';(WORK/(label+'-game.asm')).write_text(text,encoding='utf8',newline='\n');strings=[]
  for a,n,op,args in instructions:
   m=re.search(r'\[rip ([+-]) (0x[0-9a-f]+)\]',args)
   if m:
    at=a+n+int(m[2],16)*(1 if m[1]=='+' else -1);s=mem[at:at+180].split(b'\0')[0]
    if s.startswith(b'UnityEngine.Material::'):strings.append(dict(rva=hex(at),value=s.decode()))
  code[label]=dict(startRva=hex(start),endRva=hex(end),sha256=sha(b),bytesHex=b.hex(),nativeApiStrings=strings)
 dump(OUT/'game-consumers.json',dict(**json.loads((WORK/'game-consumers.json').read_bytes()),boundedCode=code,conclusion='Compiled routine copies primary green keyword enabled state from one Material to another via IsKeywordEnabled/EnableKeyword/DisableKeyword, then copies _GreenChannel float separately. This proves an actual mutation consumer, not its invocation or source/target identity for renderer4481.'))
 files={str(p.relative_to(OUT)).replace('\\','/'):dict(sha256=sha(p.read_bytes()),bytes=p.stat().st_size) for p in sorted(OUT.rglob('*')) if p.is_file() and p.name!='manifest.json'}
 src=json.loads((OUT/'selection-source.json').read_bytes());dump(OUT/'manifest.json',dict(schema='cantina-modern-matcap-tint/1',base=src['base'],files=files,dependency=src['parent'],entry='selector.mjs',coverage=dict(renderer='4481',material='sharedassets2.assets:135',unconditionalCurrentDrawBindings=0,qualifiedSourceReconstruction=dict(vertex=34,fragment=458),parentContextGreenVariants=[458,490,522,554]),limits=['Runtime variant vector order is an input; changing order changes fallback ties.','Final material/global keyword set, strict matching override and unsupported cache are current runtime inputs, not captured here.','No old source program/shader/texture/geometry is duplicated or mutated.']))
 print(json.dumps(dict(files=len(files),sourceSha256=files['selection-source.json']['sha256'],qualified=[34,458],nativeComparisons=json.loads((OUT/'native-traces.json').read_bytes())['scoreComparisons'])))
if __name__=='__main__':main()
