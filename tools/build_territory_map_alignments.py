"""Copy parent Territory Battle alignment restrictions from native GameData."""
import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import decode,text,first

def build(path):
 raw=path.read_bytes();rows={}
 for value in decode(raw).get(36,[]):
  row=decode(value);identity=text(row,1);alignment=first(row,26,1)
  if not identity or identity in rows or alignment not in (1,2,3):raise ValueError('Invalid native territory map alignment')
  rows[identity]=alignment
 if not rows:raise ValueError('No native territory definitions')
 return dict(schema=1,sourceSha256=hashlib.sha256(raw).hexdigest(),gameDataTag=36,maps=rows)

if __name__=='__main__':
 source=Path(sys.argv[1]);output=Path(sys.argv[2]);output.write_text(json.dumps(build(source),indent=2)+'\n',encoding='utf-8')
