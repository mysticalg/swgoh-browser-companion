"""Bind current native effect tags without replacing other combat catalogues."""
import argparse,gzip,hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import decode,first,text

def build(cache,metadata):
 version=json.loads(metadata.read_text(encoding='utf8'))['metadataVersion']
 prefix=version.replace(':','');effects={};sources={}
 for path in sorted(cache.glob(prefix+'*')):
  raw=path.read_bytes();rows=decode(raw).get(21,[])
  if not rows:continue
  sources[path.name]=hashlib.sha256(raw).hexdigest()
  for raw in rows:
   row=decode(raw);identity=text(row,1)
   tags=sorted({text(decode(t),1) for t in row.get(9,[]) if text(decode(t),1) and not first(decode(t),2)})
   if not identity:raise ValueError('Invalid native effect identity')
   if identity in effects and effects[identity]!=tags:raise ValueError('Conflicting native effect tag record')
   effects[identity]=tags
 if not effects:raise ValueError('No effects for the current native metadata version')
 return dict(version=version,effects=effects,sources=sources)

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('cache',type=Path);parser.add_argument('--metadata',required=True,type=Path);args=parser.parse_args()
 result=build(args.cache,args.metadata);out=Path(__file__).resolve().parents[1]/'helper'/'conquest-effect-tags.json.gz'
 out.write_bytes(gzip.compress(json.dumps(result,separators=(',',':')).encode(),mtime=0))
 print(json.dumps(dict(version=result['version'],effects=len(result['effects']),bytes=out.stat().st_size,sources=result['sources'])))
