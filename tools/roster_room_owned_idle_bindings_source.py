"""Read-only exact two-case imports; every output belongs to the new namespace."""
import sys,os,json,hashlib,subprocess,copy
from pathlib import Path
sys.dont_write_bytecode=True
for n in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','UV_THREADPOOL_SIZE']:os.environ[n]='1'
ROOT=Path(__file__).resolve().parents[1];OTHER=ROOT.parent/'swgoh-quest-overlay';OUT=ROOT/'assets/roster-room-owned-idle-bindings';WORK=ROOT/'work/roster-room-owned-idle-bindings'
PINS={}
for commit,names in [('5ce9bff6fdeec32948d6c858eb5514ac12fda1f1',['roster_room_cycle_boundaries_source.py','roster_room_cycle_boundaries_export.py']),('6c01ab393c66a859ea7c108982014b199073c9f3',['roster_room_skin_recovery_source.py','roster_room_skin_recovery_export.py','roster_room_skin_recovery_native.py']),('5a96f383914fbd2970eb9daa7c3cd7a3d1ef69ea',['roster_room_animated_idles_source.py','roster_room_animated_idles_export.py'])]:
 for name in names:
  raw=(OTHER/'tools'/name).read_bytes();pinned=subprocess.check_output(['git','-C',str(OTHER),'show',commit+':tools/'+name])
  if raw.replace(b'\r\n',b'\n')!=pinned.replace(b'\r\n',b'\n'):raise ValueError('Immutable import changed '+name)
  PINS[name]=dict(commit=commit,textSha256=hashlib.sha256(raw.replace(b'\r\n',b'\n')).hexdigest())
rel='assets/roster-room-animated-idles/player.mjs';pin='5a96f383914fbd2970eb9daa7c3cd7a3d1ef69ea';raw=(OTHER/rel).read_bytes();original=subprocess.check_output(['git','-C',str(OTHER),'show',pin+':'+rel])
if raw.replace(b'\r\n',b'\n')!=original.replace(b'\r\n',b'\n'):raise ValueError('Pinned 5a source player differs')
PINS[rel]=dict(commit=pin,textSha256=hashlib.sha256(raw.replace(b'\r\n',b'\n')).hexdigest())
sys.path.insert(0,str(OTHER/'tools'))
from roster_room_cycle_boundaries_source import own_source,source,read,sha,tree_sha,np,glb,FullSourceCPU
import roster_room_skin_recovery_export as skin
import roster_room_animated_idles_export as old
def dump(path,value):
 if not any(path.resolve().is_relative_to(p.resolve()) for p in [OUT,WORK]):raise ValueError('Outside owned output')
 path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,indent=2,default=str,allow_nan=False)+'\n',encoding='utf8',newline='\n')
def probe():
 result={}
 for key in ['anakinknight','leia_princess']:
  s,b,prior=own_source(key);ptr,states=source.select_clip(s,prior);clip=ptr.read_typetree();_,doc,_=glb(ROOT/'assets/cantina/avatars'/f'{key}.glb');index,aids=source.resolution_index(s,set(),set());missing=[dict(slot=i,crc=c,path=dict(s['avatar']['m_TOS']).get(c),targets=list(index.get(c,{}))) for i,c in enumerate(s['avatar']['m_Avatar']['m_AvatarSkeleton']['data']['m_ID']) if len(index.get(c,{}))!=1]
  obj=[o for o in s['objects'] if o.path_id==5219189901674145982];r=dict(modelKey=key,modelSha256=b['modelSha256'],definitions=b['definitions'],bundleSha256=b['sourceBundleSha256'],avatarPathId=str(s['actor'].m_Avatar.m_PathID),avatarSha256=tree_sha(s['avatar']),controllerPathId=str(s['actor'].m_Controller.m_PathID),controllerSha256=tree_sha(s['actor'].m_Controller.read_typetree()),clipId=str(ptr.m_PathID),clipSha256=tree_sha(clip),clipName=clip['m_Name'],states=[{k:v for k,v in st.items() if k!='raw'} for st in states],missingAvatar=missing,hierarchy=list(s['ids'].values()),target=[dict(type=o.type.name,tree=o.read_typetree()) for o in obj],exportNodes=[dict(index=i,name=n['name'],extras=n.get('extras'),skin=n.get('skin'),mesh=n.get('mesh')) for i,n in enumerate(doc['nodes'])])
  try:old.mapping(s,b,doc);r['mapping']='passes'
  except Exception as e:r['mapping']=repr(e)
  result[key]=r;print(key,r['clipName'],'missingAvatar',missing,'mapping',r['mapping'],flush=True)
 dump(WORK/'inspection.json',result)
if __name__=='__main__':probe()
