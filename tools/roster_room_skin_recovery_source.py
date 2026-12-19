"""Read-only, pinned source imports for the exact 35-case skin extension."""
import sys,os,json,hashlib,struct,math
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from roster_room_animated_idles_source import ACTOR,source,read,sha,tree_sha,IMPORT_PINS,np,glb,node_worlds,FullSourceCPU,scalar_sample,stream_channels,normalization_port,matrix_port
BASE='5a96f383914fbd2970eb9daa7c3cd7a3d1ef69ea';OUT=ROOT/'assets/roster-room-skin-recovery';WORK=ROOT/'work/roster-room-skin-recovery'
def dump(path,value):
 if not any(path.resolve().is_relative_to(p.resolve()) for p in [OUT,WORK]):raise ValueError('Outside owned skin recovery paths')
 path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((json.dumps(value,separators=(',',':'),allow_nan=False)+'\n').encode())
def finite(v):
 if isinstance(v,float) and not math.isfinite(v):return str(v)
 if isinstance(v,dict):return {k:finite(x) for k,x in v.items()}
 if isinstance(v,(list,tuple)):return [finite(x) for x in v]
 if isinstance(v,bytes):return dict(bytes=len(v),sha256=sha(v))
 return v
def tree_sha(value):
 """Same sorted JSON hash; serialized byte fields use explicit length/hash receipts."""
 def binary(v):
  if isinstance(v,bytes):return dict(serializedBytesSha256=sha(v),length=len(v))
  raise TypeError(type(v).__name__)
 return sha(json.dumps(value,sort_keys=True,default=binary).encode())
def scope():
 cat=read(ROOT/'assets/roster-room-animated-idles/catalogue.json');cases={}
 for key,record in cat['models'].items():
  p=ROOT/'assets/roster-room-animated-idles'/record['file'];r=read(p)
  if sha(p.read_bytes())!=record['sha256']:raise ValueError('Pinned idle receipt differs')
  if r.get('boundaryCategory')=='missing-original-gpu-weights':cases[key]=r
 if len(cases)!=35:raise ValueError('Exact 35-case scope differs')
 return cases
def own_source(key):
 basis=read(ACTOR/'assets/roster-room-source-evidence/catalogue.json')['models'][key];p=ACTOR/'assets/roster-room-pose-gaps/poses'/f'{key}.json'
 if not p.exists():p=ACTOR/'assets/roster-room-source-evidence/poses'/f'{key}.json'
 prior=read(p);prior.setdefault('clipPathId',None);prior.setdefault('clipTreeSha256',None)
 return source.source(dict(prior,modelKey=key,modelSha256=basis['modelSha256'],sourceBundleSha256=basis['sourceBundleSha256'])),basis,prior
