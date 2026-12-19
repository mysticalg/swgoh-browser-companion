"""Read-only bounded UnityPlayer keyword-consumer inspection."""
import sys,re,json,hashlib
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from native_default_vertex_streams_pe import Image
OUT=ROOT/'work/cantina-modern-matcap-tint';OUT.mkdir(parents=True,exist_ok=True)
def main():
 i=Image();args=sys.argv[1:]
 if args[0]=='strings':
  db=json.loads((ROOT/'work/native-default-vertex-streams/pe-index.json').read_bytes());rows=[]
  for m in re.finditer(rb'[ -~]{6,}',i.mem):
   text=m[0].decode()
   if re.search(r'keyword|variant',text,re.I) and len(text)<280:
    refs=db['refs'].get(hex(m.start()),[])
    if refs:rows.append(dict(rva=hex(m.start()),text=text,refs=[hex(a) for a in refs],functions=[list(map(hex,i.function(a))) for a in refs]))
  (OUT/'keyword-strings.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8');print('\n'.join(str(r) for r in rows if any(s in r['text'].lower() for s in ['closest','variant','keywordspace','enablekeyword','globalkeyword'])))
 elif args[0]=='disasm':
  for arg in args[1:]:
   parts=arg.split(':');a=int(parts[0],16);text=i.disasm(a,int(parts[1],16) if len(parts)>1 else None);(OUT/(hex(a)+'.asm')).write_text(text,encoding='utf8');print(text)
 elif args[0]=='xref':
  db=json.loads((ROOT/'work/native-default-vertex-streams/pe-index.json').read_bytes())
  for arg in args[1:]:
   a=int(arg,16);print(arg,[(hex(r),list(map(hex,i.function(r)))) for r in db['calls'].get(hex(a),[])], 'rip',db['refs'].get(hex(a),[]))
if __name__=='__main__':main()
